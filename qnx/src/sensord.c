/* sensord.c - simulated vehicle sensor bus. Runs on QNX OS 8.0.
 *
 * QNX features used (point reviewers here for the "evidence of QNX use" requirement):
 *   - SCHED_FIFO real-time priority            (pthread_setschedparam)
 *   - periodic timer delivering a pulse        (timer_create + SIGEV_PULSE_INIT, MsgReceivePulse)
 *   - native synchronous message passing       (name_open + MsgSend to monitord)
 *   - ClockCycles() timestamps for latency
 *
 * Scenario commands arrive on the FIFO /tmp/dw_ctl, e.g.:  echo "scenario overheat" > /tmp/dw_ctl
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <time.h>
#include <signal.h>
#include <pthread.h>
#include <sched.h>
#include <sys/stat.h>
#include <sys/neutrino.h>
#include <sys/dispatch.h>
#include <math.h>
#include "dw_proto.h"

#define PULSE_TICK (_PULSE_CODE_MINAVAIL + 1)

static unsigned lcg = 12345u;
static float noise(float amp) {               /* deterministic +/- amp, keeps demos repeatable */
    lcg = lcg * 1664525u + 1013904223u;
    return ((float)((lcg >> 8) & 0xFFFF) / 32768.0f - 1.0f) * amp;
}

static float slew(float cur, float target, float rate, float dt) {
    float d = target - cur, step = rate * dt;
    if (d > step) return cur + step;
    if (d < -step) return cur - step;
    return target;
}

/* Scenarios, nominal values, noise and rates all come from spec/thresholds.json (dw_thresholds.h). */
static void model_step(float cur[DW_NFIELDS], const dw_scenario_t *sc, float dt) {
    float tgt[DW_NFIELDS], rate[DW_NFIELDS];
    for (int f = 0; f < DW_NFIELDS; f++) { tgt[f] = DW_NOMINAL[f]; rate[f] = DW_RECOVERY[f]; }
    if (sc) for (int i = 0; i < sc->n; i++) { tgt[sc->item[i].field] = sc->item[i].target; rate[sc->item[i].field] = sc->item[i].rate; }
    for (int f = 0; f < DW_NFIELDS; f++) {
        if (tgt[f] != tgt[f]) { cur[f] = NAN; continue; }          /* scenario: this sensor stops reporting */
        if (cur[f] != cur[f]) { cur[f] = tgt[f]; continue; }       /* sensor came back */
        cur[f] = slew(cur[f], tgt[f], rate[f], dt);
    }
}

static const dw_scenario_t *parse_cmd(char *line, const dw_scenario_t *cur, int *reset) {
    char *arg = strchr(line, ' ');
    arg = arg ? arg + 1 : line;                   /* accept "scenario X" or just "X" */
    arg[strcspn(arg, "\r\n ")] = '\0';
    if (strcmp(arg, "reset") == 0 || strcmp(arg, "normal") == 0) { *reset = 1; fprintf(stderr, "sensord: scenario -> normal\n"); return NULL; }
    for (int i = 0; i < DW_NSCENARIOS; i++)
        if (strcmp(arg, DW_SCENARIOS[i].name) == 0) { fprintf(stderr, "sensord: scenario -> %s\n", arg); return &DW_SCENARIOS[i]; }
    return cur;
}

static void poll_ctl(int fd, const dw_scenario_t **sc, float cur[DW_NFIELDS]) {
    static char buf[128];
    ssize_t n = read(fd, buf, sizeof buf - 1);
    if (n <= 0) return;
    buf[n] = '\0';
    for (char *line = strtok(buf, "\n"); line; line = strtok(NULL, "\n")) {
        int reset = 0;
        *sc = parse_cmd(line, *sc, &reset);
        if (reset) memcpy(cur, DW_NOMINAL, sizeof(float) * DW_NFIELDS);   /* "reset" snaps back to healthy */
    }
}

int main(void) {
    /* 1. Real-time priority for the producer. */
    struct sched_param sp = { .sched_priority = DW_PRIO_SENSORD };
    if (pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp) != 0)
        perror("sensord: pthread_setschedparam (run as root for RT priority)");

    /* 2. Control FIFO (non-blocking; keep a writer open so reads return EAGAIN, not EOF). */
    mkfifo(DW_CTL_FIFO, 0666);
    int ctl = open(DW_CTL_FIFO, O_RDONLY | O_NONBLOCK);
    int ctl_w = open(DW_CTL_FIFO, O_WRONLY | O_NONBLOCK);
    (void)ctl_w;

    /* 3. Find the monitor by name (QNX name service) - retry until it is up. */
    int mon;
    while ((mon = name_open(DW_MONITOR_NAME, 0)) == -1) {
        fprintf(stderr, "sensord: waiting for %s ...\n", DW_MONITOR_NAME);
        sleep(1);
    }

    /* 4. Periodic tick: kernel timer -> pulse on our own channel. */
    int chid = ChannelCreate(0);
    int self = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    struct sigevent ev;
    /* Explicit pulse priority: a pulse sets the receiver's priority, and SIGEV_PULSE_PRIO_INHERIT would
     * drop this thread back to the priority the process was launched at (10 from a shell). */
    SIGEV_PULSE_INIT(&ev, self, DW_PRIO_SENSORD, PULSE_TICK, 0);
    timer_t tid;
    if (timer_create(CLOCK_MONOTONIC, &ev, &tid) == -1) { perror("timer_create"); return 1; }
    long period_ns = 1000000000L / DW_TICK_HZ;
    struct itimerspec its = { .it_value = { 0, period_ns }, .it_interval = { 0, period_ns } };
    timer_settime(tid, 0, &its, NULL);

    float m[DW_NFIELDS];
    memcpy(m, DW_NOMINAL, sizeof m);
    const dw_scenario_t *sc = NULL;
    dw_frame_t f; memset(&f, 0, sizeof f);
    dw_reply_t rep;
    struct _pulse pulse;
    uint32_t seq = 0;

    fprintf(stderr, "sensord: running at %d Hz, prio %d\n", DW_TICK_HZ, DW_PRIO_SENSORD);
    for (;;) {
        if (MsgReceivePulse(chid, &pulse, sizeof pulse, NULL) == -1) continue;
        if (pulse.code != PULSE_TICK) continue;

        poll_ctl(ctl, &sc, m);
        model_step(m, sc, 1.0f / DW_TICK_HZ);

        f.type = DW_MSG_FRAME;
        f.seq = ++seq;
        f.t_cycles = ClockCycles();
        for (int k = 0; k < DW_NFIELDS; k++) f.s.v[k] = m[k] + (DW_NOISE[k] > 0.0f ? noise(DW_NOISE[k]) : 0.0f);
        if (f.s.v[F_MISFIRE_PCT] < 0.0f) f.s.v[F_MISFIRE_PCT] = 0.0f;

        if (MsgSend(mon, &f, sizeof f, &rep, sizeof rep) == -1) {
            /* monitor died: re-find it (a restarted monitord re-registers the same name) */
            name_close(mon);
            while ((mon = name_open(DW_MONITOR_NAME, 0)) == -1) sleep(1);
        }
    }
    return 0;
}
