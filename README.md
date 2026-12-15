# MotivIQ: Automotive Monitoring & Driver Education Assistant

**Smarter Drivers. Safer Journeys.**

MotivIQ is a prototype automotive monitoring and driver education assistant that uses vehicle telemetry to identify potential issues, communicate their severity, and provide drivers with understandable guidance.

It is designed to help drivers understand what may be happening with their vehicles, recognise when a condition requires attention, and make more informed decisions about seeking professional or roadside assistance.

The prototype uses simulated vehicle telemetry rather than physical vehicle sensors. Its core monitoring components run on **QNX Neutrino RTOS 8.0**.

**Safety notice:** MotivIQ provides informational guidance only. It is not a certified automotive safety system, does not control the vehicle, and cannot establish that a vehicle is safe to drive. Prototype thresholds are not manufacturer specifications.

> **Verification status (15 December 2026):** The C monitoring components were compiled using QNX SDP 8.0 and executed on an x86_64 QNX VMware target. The sensor and monitoring processes were verified at priority `50f` using `pidin`. The host application was integrated with the QNX target through SSH. The Python test suite passed 41 tests.

---

## Inspiration

Many drivers encounter warning lights on their dashboards without understanding what they mean, how serious they are, or what action they should take.

A warning light can cause uncertainty: Should the driver continue driving? Is the vehicle experiencing a minor issue, or is it something that requires immediate attention?

This uncertainty can lead to ignored warnings, delayed maintenance, unnecessary expenses, and potentially dangerous situations.

MotivIQ aims to make vehicle information more accessible and understandable, helping drivers become more informed about their vehicles without requiring them to be mechanics.

## What it does

MotivIQ translates vehicle telemetry and detected conditions into understandable, severity-aware guidance.

Its prototype capabilities include:

- **Vehicle monitoring:** Processes simulated vehicle telemetry and evaluates vehicle conditions.
- **Severity classification:** Distinguishes between normal, informational, warning, and critical conditions.
- **Driver education:** Explains detected conditions in plain language.
- **Safety-aware recommendations:** Provides guidance based on the severity of a detected condition.
- **Assistance restrictions:** Critical conditions trigger a `STOP_SAFELY` recommendation and prevent garage-routing suggestions.
- **Driver authorisation:** External actions require driver approval.
- **Sensor fault handling:** Missing or implausible readings are treated as sensor faults rather than healthy readings.

The monitoring engine makes severity decisions deterministically. Optional AI-assisted translation can help communicate vetted explanations, but AI does not determine severity or whether driving is safe.

## How it works

MotivIQ separates vehicle monitoring, application logic, and the dashboard.

### QNX monitoring core

Two C processes run on QNX Neutrino RTOS 8.0:

- **`sensord`:** Produces simulated vehicle telemetry at a configured frequency of 100 Hz.
- **`monitord`:** Receives telemetry, evaluates vehicle conditions, and generates severity-based monitoring results.

The processes communicate using QNX message-passing mechanisms, including channels, connections, and timer pulses.

The monitoring components use the shared C engine and monitoring specification.

### Host application

The Python host application provides the application logic and communicates with the QNX monitoring system through an SSH-based integration.

The host application also supports simulated telemetry for demonstration and development when a QNX target is not connected.

### Dashboard

The JavaScript, HTML, and CSS dashboard presents vehicle information, telemetry, warnings, and recommendations in a driver-friendly interface.

The dashboard distinguishes simulated data from QNX-sourced monitoring information.

### Architecture overview

```text
                    QNX Neutrino RTOS 8.0
                    ┌──────────────────────┐
                    │                      │
                    │       sensord        │
                    │   Simulated telemetry│
                    │        100 Hz        │
                    │          │           │
                    │          ▼           │
                    │       monitord       │
                    │  Monitoring engine   │
                    │          │           │
                    └──────────┼───────────┘
                               │
                         SSH integration
                               │
                               ▼
                    ┌──────────────────────┐
                    │   Python Host App    │
                    │                      │
                    │  Vehicle data source │
                    │  Education logic     │
                    │  Assistance logic    │
                    │  Safety restrictions│
                    └──────────┬───────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │   Web Dashboard      │
                    │                      │
                    │  HTML / CSS          │
                    │  JavaScript          │
                    └──────────────────────┘
```

The host application can also use a simulated telemetry source independently of the QNX target.

## Technology stack

| Technology | Purpose |
|---|---|
| C | Core monitoring engine and QNX processes |
| QNX Neutrino RTOS 8.0 | Real-time operating system for the monitoring components |
| QNX SDP 8.0 | Development toolchain and build environment |
| Python | Host application and application logic |
| Flask | Host web application |
| JavaScript | Dashboard interactions and presentation |
| HTML | Dashboard structure |
| CSS | Dashboard styling |
| SSH / SCP | Communication and deployment between the host and QNX target |

## Safety design

Safety considerations are built into the prototype's monitoring and assistance logic.

- **Severity levels:** Normal, informational, warning, and critical.
- **Prototype thresholds:** Monitoring thresholds are configurable prototype values, not manufacturer specifications.
- **Critical conditions:** A critical condition generates the `STOP_SAFELY` action and suppresses garage-routing suggestions.
- **Sensor faults:** Missing or implausible readings are treated as sensor faults and do not silently become healthy readings.
- **Independent safety gate:** The assistance layer evaluates the vehicle-source verdict rather than trusting browser-side state.
- **Fail-closed behaviour:** If the vehicle source is unavailable, the assistance layer does not assume that the vehicle is safe.
- **Driver authorisation:** External actions require explicit driver approval.
- **Audit logging:** Authorised actions are recorded.
- **AI limitations:** Optional AI-assisted translation only communicates vetted information. It does not make monitoring or safety decisions.

MotivIQ does not control the vehicle, replace a qualified mechanic, or provide certified automotive diagnostics.

## Project structure

```text
spec/
    thresholds.json       Shared monitoring thresholds
    vectors.json          Shared conformance test vectors
    scenarios/            Monitoring scenarios

core/
    dw_engine.c           Portable C monitoring engine

qnx/
    src/                  QNX-specific C processes
    scripts/              QNX deployment and execution scripts

host/
    drivewise/            Python application logic
    tests/                Python unit tests
    server.py             Flask application entry point

tools/
    gen_c.py              Generates C definitions from the shared specification
    build_qnx.bat         QNX build script

docs/
    QNX_INTEGRATION.md    QNX integration and deployment documentation

evidence/
    Captured QNX verification output and supporting evidence
```

The exact files included in the repository may evolve as development continues.

## Running the project

### Host application

The host application supports simulated telemetry, so a QNX target is not required to run the dashboard.

Requirements:

- Python 3.10 or later.
- A supported Windows, macOS, or Linux environment.

From the project root:

```bash
cd host
python server.py
```

Open the dashboard:

```text
http://127.0.0.1:5000
```

The default development source is simulated telemetry.

### Running the tests

From the `host` directory:

```bash
python -m unittest discover -s tests -v
```

The test suite covers application logic, monitoring behaviour, simulation, education, assistance, and conformance.

**Verification:** 41 Python tests passed.

### QNX build and deployment

MotivIQ was developed and tested using:

- QNX SDP 8.0 Stable, Build 141.
- QNX `qcc` compiler.
- QNX x86_64 target.
- VMware Workstation virtual machine.
- SSH and SCP for deployment and communication.

The QNX components are built using the provided Windows build script:

```bat
tools\build_qnx.bat
```

The resulting binaries are transferred to the QNX target and executed using the QNX deployment scripts.

See `docs/QNX_INTEGRATION.md` for the detailed build, deployment, and execution instructions.

### Connecting the host application to QNX

The host application can communicate with the QNX target using the SSH integration.

From the `host` directory:

```bash
DW_SOURCE=qnx-ssh DW_SSH_TARGET=qnx-dw python server.py
```

The SSH target alias must be configured on the development machine and must allow key-based SSH access to the QNX target.

The QNX target does not require a Python runtime for this integration.

## Verification and testing

The following checks were performed during development.

| Verification | Result |
|---|---|
| Python application test suite | 41 tests passed |
| QNX C components | Compiled and deployed |
| QNX sensor process | Executed on QNX 8.0 |
| QNX monitoring process | Executed on QNX 8.0 |
| Message passing and timer pulses | Verified on QNX target |
| Sensor and monitoring process priorities | Both verified at `50f` using `pidin` |
| Sensor process after monitoring process restart | Sensor survived; monitoring process restarted and reconnected |
| Overheating scenario | Critical monitoring event and `STOP_SAFELY` output observed |
| SSH integration | Connection and host integration exercised |
| Dashboard simulated scenarios | Demonstrated using simulated telemetry |

### Timing measurements

Timing measurements were collected on the QNX VMware target.

The observed sensor-to-monitor delivery latency and timer jitter varied between runs. The measurements are affected by the virtualised environment and host-system scheduling.

These measurements are experimental observations, not evidence of a hard real-time guarantee, deterministic timing, or certified automotive performance.

## Limitations

MotivIQ is a non-commercial prototype developed for the QNX Global Hackathon.

Current limitations include:

- Vehicle telemetry is simulated; no physical vehicle or OBD-II integration is implemented.
- Monitoring thresholds are prototype values and require validation against manufacturer specifications before any real-world application.
- The prototype has not undergone automotive safety certification.
- VMware testing does not establish performance on physical automotive hardware.
- Garage and assistance functionality is subject to the available data source and connectivity.
- AI-assisted explanations, when enabled, do not make independent safety decisions.

## What's next

Future development could include:

- Integration with physical vehicle telemetry and supported OBD-II interfaces.
- Validation of monitoring thresholds against manufacturer specifications.
- Expanded diagnostic and driver education coverage.
- More extensive testing on physical QNX-supported hardware.
- Improved assistance integrations and location-aware services.
- Further evaluation of monitoring performance under controlled workloads.

The long-term goal is to make vehicle information easier to understand and help drivers make better-informed decisions.

---

**MotivIQ — Smarter Drivers. Safer Journeys.**

## Author

Andries N Mogashoa | Backend & AI Engineer
