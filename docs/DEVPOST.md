# MotivIQ: Warning Lights a Driver Can Understand

**Tagline:** Smarter Drivers. Safer Journeys.

**Category:** Automotive & Mobility

## Problem

Not every driver understands the warning lights that appear on their vehicle's dashboard.

A warning light tells a driver that something may be wrong, but it does not necessarily explain what the problem means, how serious it is, or what action should be taken.

This uncertainty can cause drivers to ignore warnings, delay maintenance, incur unnecessary expenses, or continue driving when a condition may require immediate attention.

MotivIQ aims to make vehicle information easier to understand and help drivers make more informed decisions.

## What it does

MotivIQ is an automotive monitoring and driver education assistant that translates vehicle telemetry into understandable, severity-aware guidance.

Simulated vehicle telemetry feeds a monitoring engine that evaluates vehicle conditions using deterministic, testable rules.

The application:

- Classifies conditions as normal, informational, warning, or critical.
- Explains detected conditions in plain language.
- Provides recommendations based on the detected severity.
- Highlights critical conditions and recommends stopping safely.
- Prevents garage-routing suggestions when a critical condition is detected.
- Treats missing or implausible readings as sensor faults rather than healthy readings.
- Requires driver authorisation before external actions.

The monitoring engine makes the severity decisions. Optional AI-assisted translation can help communicate vetted explanations, but AI does not determine severity or whether a vehicle is safe to drive.

MotivIQ does not control the vehicle or replace professional automotive diagnostics.

## How it uses QNX 8.0

MotivIQ uses **QNX Neutrino RTOS 8.0** to execute its core C monitoring components.

The implementation consists of two principal processes:

- `sensord`: Produces simulated vehicle telemetry at a configured frequency of 100 Hz.
- `monitord`: Receives telemetry, evaluates vehicle conditions, and generates severity-based monitoring results.

The QNX implementation includes:

| QNX capability | Implementation | Source |
|---|---|---|
| Native message-passing server | `name_attach`, `MsgReceive`, `MsgReply` | `qnx/src/monitord.c` |
| Client-side message passing | `name_open`, `MsgSend`, including reconnection handling | `qnx/src/sensord.c` |
| Periodic timer pulses | 100 Hz timer with explicitly configured pulse priority | `qnx/src/sensord.c` |
| FIFO real-time scheduling | Sensor and monitoring process scheduling | `qnx/src/sensord.c`, `qnx/src/monitord.c` |
| Priority inheritance through message passing | Monitoring thread receives the producer's priority | `qnx/src/sensord.c`, `qnx/src/monitord.c` |
| Priority-inheritance mutex | Synchronisation for shared monitoring data | `qnx/src/monitord.c` |
| Lower-priority writer thread | Writer thread configured at priority 20 | `qnx/src/monitord.c` |
| Timing instrumentation | `ClockCycles()` latency measurement | `qnx/src/monitord.c` |

The portable C monitoring engine is separated from the QNX-specific process and communication code.

The host application runs separately and communicates with the QNX target through SSH-based integration.

## A lesson from the build: correcting timer-pulse priority

During development, `pidin` revealed that the sensor and monitoring threads were running at priority `10f`, rather than the intended priority.

The issue was traced to the timer pulse configuration in `sensord.c`.

The timer used `SIGEV_PULSE_PRIO_INHERIT`, which resulted in the receiving thread running at the process's initial priority instead of the intended explicit priority.

I corrected the configuration by assigning an explicit pulse priority of 50.

After rebuilding and deploying the updated components, `pidin` verified:

| Process / thread | Verified priority |
|---|---:|
| `sensord` | `50f` |
| `monitord` | `50f` |
| Writer thread | `20r` |

This also demonstrated an important aspect of QNX message passing: the monitoring thread receives the producer's priority through message delivery.

The correction was verified on the QNX 8.0 VMware target. It establishes the observed scheduling priorities, not a guarantee of deterministic execution or hard real-time performance.

## Testing and verification

MotivIQ was tested at both the host-application level and on the QNX target.

### Host-side testing

- 41 Python unit tests passed.
- 26 C conformance vectors are shared between the C and Python monitoring engines.
- Monitoring rules, sensor-fault handling, severity classification, and assistance restrictions were tested.

### QNX target testing

The QNX components were compiled using QNX SDP 8.0 and deployed to an x86_64 VMware target.

The following were exercised or verified:

- Sensor and monitoring processes started successfully.
- QNX message passing and timer pulses were exercised.
- Sensor and monitoring thread priorities were verified using `pidin`.
- An overheating scenario generated a critical monitoring event and `STOP_SAFELY` output.
- SSH connectivity and host integration were exercised.
- The monitoring process was stopped and restarted while the sensor process remained running.
- The monitoring process reconnected after restart.

### Timing measurements

Latency and jitter were measured on the VMware target. Results varied between runs and are affected by virtualisation and host scheduling.

These measurements are experimental observations, not evidence of a hard real-time guarantee or certified automotive performance.

## Limitations

MotivIQ is a non-commercial hackathon prototype.

- Vehicle telemetry is simulated; no physical vehicle sensors or OBD-II integration are implemented.
- Monitoring thresholds are prototype values, not manufacturer specifications.
- The prototype has not undergone automotive safety certification.
- The QNX target runs in VMware rather than on physical automotive hardware.
- Timing measurements are environment-dependent and do not establish deterministic execution.
- The dashboard supports simulated telemetry separately from QNX-sourced monitoring data.
- The application does not control the vehicle or independently establish that it is safe to drive.

## Build and run

**Development platform:** QNX SDP 8.0 Stable, Build 141.

**Target:** QNX Neutrino RTOS 8.0, x86_64 VMware virtual machine.

**Toolchain:** QNX `qcc` compiler using the `gcc_ntox86_64` variant.

The QNX components are built using:

```bat
tools\build_qnx.bat
```

The resulting binaries are deployed to the QNX target over SSH/SCP.

The host application runs separately. To start it using the QNX SSH data source:

```bash
cd host
DW_SOURCE=qnx-ssh DW_SSH_TARGET=qnx-dw python server.py
```

For the simulated dashboard mode, run:

```bash
cd host
python server.py
```

The dashboard is available at:

```text
http://127.0.0.1:5000
```

See the repository's `README.md` and `docs/QNX_INTEGRATION.md` for additional setup and deployment information.

## Built during the submission period

MotivIQ was developed during the QNX Global Hackathon submission period, between **2 November and 15 December 2026**.

The project was built as a non-commercial prototype to explore how QNX Neutrino RTOS, C-based monitoring processes, and a driver-facing application could work together to make vehicle information easier to understand.

---

**MotivIQ — Smarter Drivers. Safer Journeys.**
