/* dw_proto.h - wire protocol between sensord (producer) and monitord (safety monitor). QNX only. */
#ifndef DW_PROTO_H
#define DW_PROTO_H

#include <stdint.h>
#include <sys/iomsg.h>          /* _IO_MAX: user message types must be above it */
#include "dw_engine.h"          /* portable core: sample type, severities, rules */

#define DW_MONITOR_NAME   "dw_monitor"      /* name_attach() name -> /dev/name/local/dw_monitor */
#define DW_CTL_FIFO       "/tmp/dw_ctl"     /* gateway/CLI -> sensord scenario commands */
#define DW_STATE_FILE     "/tmp/dw_state.json"
#define DW_EVENTS_FILE    "/tmp/dw_events.ndjson"

#define DW_TICK_HZ        100               /* sensor frame rate */
#define DW_MSG_FRAME      (_IO_MAX + 1)

/* Scheduling priorities (QNX: 1..255, higher wins). Safety path > UI path. */
#define DW_PRIO_SENSORD   50
#define DW_PRIO_MONITORD  55                /* startup priority; while serving frames it inherits sensord's (QNX message priority inheritance) */
#define DW_PRIO_GATEWAY   10                /* non-critical, set by run_demo.sh */

typedef struct {
    uint16_t type;          /* DW_MSG_FRAME */
    uint16_t spare;
    uint32_t seq;
    uint64_t t_cycles;      /* ClockCycles() when sensord sampled - used for end-to-end latency */
    dw_sample_t s;          /* SIMULATED readings. Replace sensord with a real data provider later. */
} dw_frame_t;

typedef struct {
    uint32_t seq;
    uint32_t status;        /* 0 = ok */
} dw_reply_t;

#endif
