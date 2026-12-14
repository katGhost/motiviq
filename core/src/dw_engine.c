#include <string.h>
#include "dw_engine.h"

static int invalid(float v, int field) {
    return v != v || v < DW_RANGE[field][0] || v > DW_RANGE[field][1];       /* NaN or physically impossible */
}

void dw_engine_init(dw_engine_t *e) { memset(e, 0, sizeof *e); }

void dw_classify(const dw_sample_t *s, int raw[W_COUNT]) {
    memset(raw, 0, sizeof(int) * W_COUNT);
    for (int f = 0; f < DW_NFIELDS; f++)
        if (invalid(s->v[f], f)) raw[W_SENSOR_FAULT] = SEV_INFO;           /* unknown is not "healthy" */
    for (int i = 0; i < DW_NRULES; i++) {
        const dw_rule_t *r = &DW_RULES[i];
        float v = s->v[r->field];
        if (invalid(v, r->field)) continue;                                 /* cannot judge a missing reading */
        if (r->has_when) {
            float w = s->v[r->when_field];
            if (!invalid(w, r->when_field) && !(w > r->when_gt)) continue;  /* condition false -> rule off. Unknown -> stay cautious: rule stays on */
        }
        int sev;
        if (r->high) sev = v >= r->crit ? SEV_CRITICAL : v >= r->warn ? SEV_WARN : v >= r->info ? SEV_INFO : SEV_OK;
        else         sev = v <  r->crit ? SEV_CRITICAL : v <  r->warn ? SEV_WARN : v <  r->info ? SEV_INFO : SEV_OK;
        raw[r->code] = sev;
    }
}

int dw_engine_step(dw_engine_t *e, const dw_sample_t *s, dw_change_t out[W_COUNT]) {
    int raw[W_COUNT], n = 0;
    dw_classify(s, raw);
    for (int c = 1; c < W_COUNT; c++) {
        /* a changed severity must persist before it latches; clearing needs a long healthy run */
        if (raw[c] == e->pend_sev[c]) e->pend_n[c]++; else { e->pend_sev[c] = raw[c]; e->pend_n[c] = 1; }
        int need = raw[c] > e->latched[c] ? DW_DEBOUNCE : raw[c] < e->latched[c] ? DW_CLEAR_FRAMES : 0;
        if (need && e->pend_n[c] >= need) {
            out[n].code = c; out[n].sev = raw[c]; out[n].prev_sev = e->latched[c]; out[n].value = dw_value_for(s, c);
            n++;
            e->latched[c] = raw[c];
        }
    }
    return n;
}

int dw_overall(const dw_engine_t *e) {
    int m = 0;
    for (int c = 1; c < W_COUNT; c++) if (e->latched[c] > m) m = e->latched[c];
    return m;
}

int dw_action_for(int sev) {
    return sev >= SEV_CRITICAL ? ACT_STOP_SAFELY : sev == SEV_WARN ? ACT_DRIVE_TO_GARAGE : sev == SEV_INFO ? ACT_SCHEDULE : ACT_NONE;
}

float dw_value_for(const dw_sample_t *s, int code) {
    for (int i = 0; i < DW_NRULES; i++) if (DW_RULES[i].code == code) return s->v[DW_RULES[i].field];
    return 0.0f;
}
