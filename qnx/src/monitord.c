/* monitord.c - QNX adapter around the portable engine in core/ (rules, debounce, severity, action).
 * Everything QNX-specific lives here: message passing, priorities, timing, state/event files.
 * The decision logic itself is core/src/dw_engine.c, unit-tested off-target against spec/vectors.json.
 *
 * The safety decision ("may the driver go to a garage, or must they stop NOW?") is made here with
 * plain thresholds and debounce. No AI sits in this path: the explanation layer (host/) only
 * *describes* decisions made here, so a crashed or slow UI/AI can never change a safety outcome.
 *
 * QNX features used:
 *   - name_attach() + MsgReceive()/MsgReply()   native message passing server, found by name
 *   - SCHED_FIFO priority above the producer    (monitor judges a frame the moment it arrives)
 *   - PTHREAD_PRIO_INHERIT mutex                low-priority writer thread can never invert priority
 *   - ClockCycles()                             per-frame decision latency + inter-arrival jitter
 *   - separate low-priority thread for file I/O keeps disk/tmpfs work out of the real-time path
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <time.h>
#include <math.h>
#include <pthread.h>
#include <sched.h>
#include <sys/neutrino.h>
#include <sys/dispatch.h>
#include <sys/syspage.h>
#include "dw_proto.h"

#define WIN            1024          /* rolling window for latency/jitter percentiles */
#define DEADLINE_US    1000.0f       /* budget: detect+decide within 1 ms of the sample */
#define EVQ            64

static const char *ACT_NAME[] = { "NONE", "SCHEDULE", "DRIVE_TO_GARAGE", "STOP_SAFELY" };

typedef struct { uint32_t id; double t_ms; int code, sev, prev_sev, action; float value, latency_us; } event_t;

typedef struct {
    pthread_mutex_t mu;
    dw_engine_t eng;
    dw_sample_t last; uint32_t last_seq;
    int overall, action;
    float lat[WIN], jit[WIN];
    uint32_t frames, misses, widx;
    float lat_max, jit_max;
    event_t evq[EVQ];
    int ev_head, ev_tail;
    uint32_t ev_id;
} shared_t;

static shared_t S;
static double cycles_per_us;

static double now_ms(void) {
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

static void push_event(const dw_change_t *c, float lat_us) {
    event_t *e = &S.evq[S.ev_head % EVQ];
    e->id = ++S.ev_id; e->t_ms = now_ms(); e->code = c->code; e->sev = c->sev; e->prev_sev = c->prev_sev;
    e->action = dw_action_for(c->sev); e->value = c->value; e->latency_us = lat_us;
    S.ev_head++;
    if (S.ev_head - S.ev_tail > EVQ) S.ev_tail = S.ev_head - EVQ;
}

/* JSON has no NaN: a missing reading is written as null */
static void jnum(FILE *fp, float v, const char *fmt) { if (v != v) fputs("null", fp); else fprintf(fp, fmt, v); }

/* ---- low-priority writer thread: JSON snapshot + event log. Never touches the RT path. ---- */
static int cmp_f(const void *a, const void *b) { float x = *(const float *)a, y = *(const float *)b; return (x > y) - (x < y); }
static float p99(float *v, int n) { qsort(v, n, sizeof *v, cmp_f); return v[(int)(0.99f * (n - 1))]; }

static void *writer(void *arg) {
    (void)arg;
    static float lat[WIN], jit[WIN];
    for (;;) {
        usleep(100 * 1000);
        pthread_mutex_lock(&S.mu);
        dw_sample_t smp = S.last; uint32_t seq = S.last_seq;
        int latched[W_COUNT]; memcpy(latched, S.eng.latched, sizeof latched);
        int overall = S.overall, action = S.action;
        int n = S.frames < WIN ? (int)S.frames : WIN;
        memcpy(lat, S.lat, sizeof lat); memcpy(jit, S.jit, sizeof jit);
        uint32_t frames = S.frames, misses = S.misses; float lmax = S.lat_max, jmax = S.jit_max;
        event_t evs[EVQ]; int ne = 0;
        for (int i = S.ev_tail; i < S.ev_head; i++) evs[ne++] = S.evq[i % EVQ];
        S.ev_tail = S.ev_head;
        pthread_mutex_unlock(&S.mu);

        if (n > 0) {
            float lp = p99(lat, n), jp = p99(jit, n);
            FILE *fp = fopen(DW_STATE_FILE ".tmp", "w");
            if (fp) {
                fprintf(fp, "{\"seq\":%u,\"uptime_ms\":%.0f,\"sensors\":{", seq, now_ms());
                for (int k = 0; k < DW_NFIELDS; k++) {
                    fprintf(fp, "%s\"%s\":", k ? "," : "", DW_FIELD_NAMES[k]);
                    jnum(fp, smp.v[k], "%.2f");
                }
                fprintf(fp, "},\"warnings\":[");
                int first = 1;
                for (int c = 1; c < W_COUNT; c++) if (latched[c]) {
                    fprintf(fp, "%s{\"code\":\"%s\",\"sev\":%d}", first ? "" : ",", DW_CODE_NAMES[c], latched[c]); first = 0;
                }
                fprintf(fp, "],\"overall_sev\":%d,\"action\":\"%s\",\"rt\":{\"hz\":%d,\"frames\":%u,"
                            "\"latency_us_p99\":%.0f,\"latency_us_max\":%.0f,\"jitter_us_p99\":%.0f,\"jitter_us_max\":%.0f,"
                            "\"deadline_us\":%.0f,\"deadline_misses\":%u}}\n",
                        overall, ACT_NAME[action], DW_TICK_HZ, frames, lp, lmax, jp, jmax, DEADLINE_US, misses);
                fclose(fp);
                rename(DW_STATE_FILE ".tmp", DW_STATE_FILE);
            }
        }
        if (ne) {
            FILE *fp = fopen(DW_EVENTS_FILE, "a");
            if (fp) {
                for (int i = 0; i < ne; i++)
                    fprintf(fp, "{\"id\":%u,\"t_ms\":%.0f,\"code\":\"%s\",\"sev\":%d,\"prev_sev\":%d,"
                                "\"action\":\"%s\",\"value\":%.2f,\"detect_latency_us\":%.0f}\n",
                            evs[i].id, evs[i].t_ms, DW_CODE_NAMES[evs[i].code], evs[i].sev, evs[i].prev_sev,
                            ACT_NAME[evs[i].action], evs[i].value, evs[i].latency_us);
                fclose(fp);
            }
        }
    }
    return NULL;
}

typedef union { uint16_t type; struct _pulse pulse; dw_frame_t frame; } recv_t;

int main(void) {
    /* RT priority for the safety path. */
    struct sched_param sp = { .sched_priority = DW_PRIO_MONITORD };
    if (pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp) != 0)
        perror("monitord: pthread_setschedparam (run as root for RT priority)");

    cycles_per_us = SYSPAGE_ENTRY(qtime)->cycles_per_sec / 1e6;

    pthread_mutexattr_t ma; pthread_mutexattr_init(&ma);
    pthread_mutexattr_setprotocol(&ma, PTHREAD_PRIO_INHERIT);   /* no priority inversion with the writer */
    pthread_mutex_init(&S.mu, &ma);

    unlink(DW_EVENTS_FILE);
    pthread_attr_t at; pthread_attr_init(&at);
    pthread_attr_setinheritsched(&at, PTHREAD_EXPLICIT_SCHED);
    struct sched_param wsp = { .sched_priority = 20 };
    pthread_attr_setschedpolicy(&at, SCHED_RR);
    pthread_attr_setschedparam(&at, &wsp);
    pthread_t wt;
    if (pthread_create(&wt, &at, writer, NULL) != 0) pthread_create(&wt, NULL, writer, NULL);

    name_attach_t *att = name_attach(NULL, DW_MONITOR_NAME, 0);
    if (!att) { perror("monitord: name_attach"); return 1; }
    fprintf(stderr, "monitord: up as '%s', prio %d, deadline %.0f us\n", DW_MONITOR_NAME, DW_PRIO_MONITORD, DEADLINE_US);

    dw_engine_init(&S.eng);
    uint64_t prev_cycles = 0;
    recv_t msg;

    for (;;) {
        int rcvid = MsgReceive(att->chid, &msg, sizeof msg, NULL);
        if (rcvid == -1) continue;

        if (rcvid == 0) {                                    /* pulses from the kernel */
            if (msg.pulse.code == _PULSE_CODE_DISCONNECT) ConnectDetach(msg.pulse.scoid);
            continue;
        }
        if (msg.type == _IO_CONNECT) { MsgReply(rcvid, EOK, NULL, 0); continue; }   /* name_open() handshake */
        if (msg.type != DW_MSG_FRAME) { MsgError(rcvid, ENOSYS); continue; }

        dw_frame_t f = msg.frame;
        uint64_t t_in = ClockCycles();
        dw_reply_t rep = { f.seq, 0 };
        MsgReply(rcvid, EOK, &rep, sizeof rep);              /* release the producer first */

        pthread_mutex_lock(&S.mu);
        dw_change_t ch[W_COUNT];
        int nch = dw_engine_step(&S.eng, &f.s, ch);          /* portable core: rules + debounce + hysteresis */
        if (nch) {
            float lat = (float)((ClockCycles() - f.t_cycles) / cycles_per_us);
            for (int i = 0; i < nch; i++) push_event(&ch[i], lat);
        }
        S.overall = dw_overall(&S.eng);
        S.action = dw_action_for(S.overall);

        float lat_us = (float)((t_in - f.t_cycles) / cycles_per_us);      /* sample -> monitor receives */
        float jit_us = 0.0f;
        if (prev_cycles) jit_us = fabsf((float)((f.t_cycles - prev_cycles) / cycles_per_us) - 1e6f / DW_TICK_HZ);
        prev_cycles = f.t_cycles;
        S.lat[S.widx % WIN] = lat_us; S.jit[S.widx % WIN] = jit_us; S.widx++;
        S.frames++;
        if (lat_us > S.lat_max) S.lat_max = lat_us;
        if (jit_us > S.jit_max) S.jit_max = jit_us;
        if (lat_us > DEADLINE_US) S.misses++;
        S.last = f.s; S.last_seq = f.seq;
        pthread_mutex_unlock(&S.mu);
    }
    return 0;
}
