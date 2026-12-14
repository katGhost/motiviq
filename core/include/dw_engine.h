/* dw_engine.h - portable monitoring engine. NO QNX headers: builds and is unit-tested on any OS,
 * then runs unchanged inside monitord on QNX. Rules come from spec/thresholds.json (generated header). */
#ifndef DW_ENGINE_H
#define DW_ENGINE_H

#include "dw_thresholds.h"

enum dw_severity { SEV_OK = 0, SEV_INFO = 1, SEV_WARN = 2, SEV_CRITICAL = 3 };
/* What the driver may do. Decided here deterministically, never by an AI component. */
enum dw_action { ACT_NONE = 0, ACT_SCHEDULE = 1, ACT_DRIVE_TO_GARAGE = 2, ACT_STOP_SAFELY = 3 };

typedef struct { float v[DW_NFIELDS]; } dw_sample_t;      /* one reading; NaN = sensor value missing */

typedef struct {
    int latched[W_COUNT];                                  /* current alert severity per code */
    int pend_sev[W_COUNT];
    int pend_n[W_COUNT];
} dw_engine_t;

typedef struct { int code, sev, prev_sev; float value; } dw_change_t;

void dw_engine_init(dw_engine_t *e);
/* Stateless: raw severity per code for one sample (no debounce). raw[] has W_COUNT entries. */
void dw_classify(const dw_sample_t *s, int raw[W_COUNT]);
/* Stateful: debounce + hysteresis. Fills out[] (W_COUNT entries) and returns the number of alert changes. */
int  dw_engine_step(dw_engine_t *e, const dw_sample_t *s, dw_change_t out[W_COUNT]);
int  dw_overall(const dw_engine_t *e);
int  dw_action_for(int sev);
float dw_value_for(const dw_sample_t *s, int code);        /* the reading that triggered a code */

#endif
