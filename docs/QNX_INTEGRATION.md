# QNX Integration Guide

**Status:** QNX SDP 8.0 components built, deployed, and executed on an x86_64 VMware target. Sensor and monitoring process priorities verified. SSH-based host integration and monitoring-process restart tested.

This guide documents the QNX environment used for MotivIQ, its build and deployment workflow, and the verification performed during development.

## 1. Development environment

MotivIQ was developed and tested using:

| Component | Configuration |
|---|---|
| Operating system | QNX Neutrino RTOS 8.0 |
| SDP version | QNX SDP 8.0 Stable, Build 141 |
| Architecture | x86_64 |
| Target environment | VMware Workstation virtual machine |
| Development host | Windows |
| Compiler | QNX `qcc` |
| Deployment | SSH / SCP |
| Host application | Python and Flask |

The QNX development environment was installed using QNX Everywhere at:

```text
C:\Users\Me\qnx800
```

The QNX Quick Start Target Image package was not used because its download failed with missing-artifact errors. Ubuntu-based QEMU setup was also not required.

A VMware target was used instead.

### Creating a VMware target

The QNX SDP environment can be loaded from a Windows command prompt:

```bat
C:\Users\Me\qnx800\qnxsdp-env.bat
```

The SDP's `mkqnximage` utility provides a way to create a VMware target from the installed QNX development environment.

An example invocation is:

```bat
mkdir C:\vm\dw
cd C:\vm\dw

mkqnximage --type=vmware --arch=x86_64 --hostname=qnx-dw --run
```

To retrieve the target IP address:

```bat
mkqnximage --getip
```

If using VMware Workstation Player, open the generated VMware configuration file manually if the utility cannot launch the VM:

```text
local\vmware_files\vmware.vmx
```

The exact generated location depends on the working directory.

**Security:** Keep the development VM on a local development network. Do not expose its SSH service or root account to the public internet.

## 2. Build the QNX components

The project separates portable monitoring logic from QNX-specific operating-system integration.

- `core/` contains the portable C monitoring engine.
- `qnx/` contains QNX-specific processes and integration code.
- `tools/` contains the build and code-generation utilities.
- `spec/` contains the shared monitoring thresholds and conformance vectors.

The QNX build script is:

```text
tools\build_qnx.bat
```

Run it from the project root in a Windows command prompt with the QNX SDP environment loaded:

```bat
tools\build_qnx.bat
```

The resulting binaries are placed in:

```text
build\x86_64\
```

The core monitoring engine is incorporated into the monitoring process. The sensor process produces telemetry for the monitoring system.

The project uses QNX's `qcc` compiler and the x86_64 QNX toolchain.

## 3. Deploy to the QNX target

The QNX binaries are transferred to the target using SCP over SSH.

The host development environment uses the SSH alias:

```text
qnx-dw
```

The alias must be configured in the local SSH configuration and must resolve to the QNX target.

Test SSH access:

```bash
ssh -o BatchMode=yes qnx-dw "echo ok"
```

A successful connection should return:

```text
ok
```

The binaries and required scripts are transferred to the target before execution.

The project includes deployment and execution scripts under:

```text
qnx/scripts/
```

See the existing scripts for the deployment paths and startup sequence.

## 4. Start the QNX monitoring system

The QNX target runs two principal processes:

### `sensord`

The sensor process produces simulated vehicle telemetry at a configured frequency of 100 Hz.

It uses QNX timer pulses to drive its telemetry production loop.

### `monitord`

The monitoring process receives telemetry and evaluates vehicle conditions using the shared monitoring engine.

It generates severity-based monitoring results and recommendations.

The processes communicate using QNX message-passing mechanisms.

The monitoring logic distinguishes between:

- Normal conditions.
- Informational conditions.
- Warning conditions.
- Critical conditions.

A critical overheating scenario produces a `STOP_SAFELY` recommendation.

### Process verification

Use QNX process inspection tools to verify that the processes are running:

```sh
pidin
```

The development verification showed:

| Process / thread | Observed priority |
|---|---:|
| `sensord` | `50f` |
| `monitord` | `50f` |
| Writer thread | `20r` |

The sensor and monitoring processes were verified at priority `50f` after correcting the timer-pulse priority configuration.

These observations establish the configured process priorities on the tested QNX target. They do not establish a hard real-time guarantee.

## 5. Connect the host application

The host application runs separately from the QNX target.

The stock VMware target used for development does not include a Python runtime. Therefore, the host application does not execute on the QNX target.

MotivIQ uses SSH-based integration to communicate with the target.

From the project's `host/` directory, start the application with:

```bash
DW_SOURCE=qnx-ssh DW_SSH_TARGET=qnx-dw python server.py
```

Then open:

```text
http://127.0.0.1:5000
```

The SSH target alias must be configured and accessible from the host machine.

The application also supports a simulated telemetry source for development and demonstration when the QNX target is unavailable.

**Important:** Simulated host telemetry and QNX-sourced monitoring data are separate sources. A simulated dashboard scenario must not be represented as a physical vehicle reading or as telemetry generated by the QNX target.

## 6. Verification performed

The following checks were performed during development.

| Verification | Result |
|---|---|
| QNX 8.0 VMware target | Booted and used |
| QNX C components | Built and deployed |
| `sensord` | Started successfully |
| `monitord` | Started successfully |
| Message passing | Exercised |
| `name_attach` | Exercised |
| Timer pulses | Exercised |
| Sensor process priority | Verified at `50f` |
| Monitoring process priority | Verified at `50f` |
| Overheating scenario | Critical event and `STOP_SAFELY` output observed |
| SSH connection | Verified |
| Host SSH integration | Exercised |
| Monitor restart | Tested |
| Sensor survival after monitor restart | Verified |

### Monitoring-process restart

The monitoring process was deliberately stopped and restarted during testing.

The sensor process remained running, retaining its process identity and configured priority. The monitoring process restarted and reconnected to the sensor process.

Monitoring counters were reset when the new monitoring process started. This is expected because the counters belong to the restarted process.

This test demonstrated that the sensor process could survive a monitoring-process restart in the tested environment.

### Load testing

A lower-priority workload was run below the monitoring process priority.

The monitoring system continued operating during this test. The measurements did not establish a hard real-time performance guarantee.

A separate higher-priority workload caused the two-vCPU VMware target to become unresponsive. SSH connectivity was lost and the VM required recovery.

This test was inconclusive as a resilience test. It must not be presented as proof that MotivIQ withstands arbitrary CPU starvation or priority inversion.

## 7. Timing measurements and limitations

Timing measurements were collected on the VMware QNX target.

The monitoring system records sensor-to-monitor delivery latency, timer jitter, and deadline-related statistics.

Observed results varied between runs.

These measurements are influenced by the virtualised environment, Windows host scheduling, and VMware execution conditions.

The following distinctions are important:

- Sensor-to-monitor delivery latency is not the same as complete decision-processing latency.
- Timer jitter is not equivalent to delivery latency.
- The configured 1,000-microsecond deadline is a project-defined budget, not an industry certification threshold.
- Measurements collected in VMware cannot establish deterministic behaviour on physical automotive hardware.

MotivIQ therefore makes no hard real-time, automotive safety certification, or production-performance claims based on these measurements.

## 8. Troubleshooting notes

| Issue | Explanation / approach |
|---|---|
| QNX Quick Start Target Image download fails | Use the VMware target workflow rather than depending on the unavailable package. |
| Ubuntu or QEMU setup is unstable | Ubuntu is not required for the tested Windows-host VMware workflow. |
| SSH connection fails | Verify the target IP, SSH service, network configuration, and SSH alias. |
| Dashboard reports no QNX data | Check that both QNX processes are running and that the host can access the configured SSH target. |
| Target does not have Python | Run the Python host application on Windows and use `DW_SOURCE=qnx-ssh`. |
| Monitoring process restarts | Verify that `sensord` remains running and that `monitord` reconnects. |
| Dashboard displays simulated readings | Confirm the selected telemetry source before interpreting the displayed data as QNX-sourced. |
| VM becomes unresponsive under load | Recover the VM and avoid repeating the aggressive higher-priority workload used during the inconclusive test. |

## 9. Portability and separation of concerns

The project intentionally separates operating-system-specific code from the portable monitoring engine.

- `core/` contains portable C logic and does not depend on QNX-specific headers.
- `qnx/` contains QNX-specific process and communication code.
- `host/` contains the Python application, dashboard, and host-side integration.
- `spec/` provides shared monitoring definitions and conformance vectors.

This structure allows the monitoring logic to be tested independently of the QNX environment while retaining a QNX-specific execution layer.

## 10. Current limitations

MotivIQ is a non-commercial hackathon prototype.

- Vehicle telemetry is simulated.
- No physical OBD-II or vehicle sensor integration is implemented.
- Monitoring thresholds are prototype values, not manufacturer specifications.
- The system has not undergone automotive safety certification.
- VMware execution is not equivalent to deployment on physical automotive hardware.
- Timing measurements do not establish deterministic or certified real-time behaviour.
- The dashboard's simulated mode must be distinguished from QNX-sourced monitoring data.

---

**MotivIQ — Smarter Drivers. Safer Journeys.**
