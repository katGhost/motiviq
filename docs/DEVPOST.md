# MotivIQ: warning lights a driver can understand
Category: Automotive & Mobility. Fill or delete every [ ] before submitting.

## Problem
A dashboard light tells a driver something is wrong, but often not how urgent it is or what to do next.

## What it does
Simulated vehicle sensors feed a monitoring engine on QNX. Fixed, testable rules assign severity; the app explains the
warning in plain language and suggests a next step. Critical means stop safely, with no garage routing. The driver
approves every external action. There is no vehicle control and AI never decides severity (an optional translation
call is off by default).

## How it uses QNX 8.0
| What | Where |
|---|---|
| Native message passing server found by name (`name_attach`, `MsgReceive`, `MsgReply`) | qnx/src/monitord.c |
| Client side (`name_open`, `MsgSend`), reconnects if the monitor restarts | qnx/src/sensord.c |
| 100 Hz timer delivering pulses with an explicit priority | qnx/src/sensord.c |
| FIFO real-time scheduling; monitor inherits the producer's priority through messages | sensord.c, monitord.c |
| Priority-inheritance mutex, low-priority (20) writer thread | qnx/src/monitord.c |
| `ClockCycles()` latency measurement | qnx/src/monitord.c |

## A lesson from the build
`pidin` showed our real-time threads at priority 10. The tick pulse used `SIGEV_PULSE_PRIO_INHERIT`, which returns the
receiving thread to its launch priority, and the monitor then inherited that from each message. An explicit pulse
priority fixed it. [KEEP ONLY IF pidin CONFIRMS 50f; add before/after screenshots.]

## Testing
41 host tests and 26 C conformance vectors, shared between the C and Python engines.

## Limitations
Sensor data is simulated. Thresholds are prototype values. It runs in a VM, so timings are not hardware figures.
Not a certified safety system. [Anything else still unverified.]

## Build and run
QNX SDP 8.0, target: VMware x86_64 image from `mkqnximage`, toolchain: `qcc -Vgcc_ntox86_64`. See README.

## Built during the submission period
[Confirm: newly created between 2 Nov and 15 Dec 2026.]

## Video (about 2:40)
0:00 the unknown light. 0:20 `uname -a`, start, `pidin`. 0:50 overheat to STOP_SAFELY. 1:30 dashboard in qnx mode,
tyre leak, driver approves. 2:10 kill `monitord`: dashboard refuses to advise; restart it. 2:30 limits and repo link.
No music or third-party logos without permission.
