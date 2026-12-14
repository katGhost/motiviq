# MotivIQ: warning-light assistant, with a real-time core designed for QNX 8.0

A prototype that watches (simulated) vehicle sensors, decides deterministically how serious a condition is, explains
dashboard warnings in plain language, and, only when it is safe to move, helps the driver choose a garage. The driver
always approves external actions. **Informational guidance only: not a certified safety system, no vehicle control.**

> **Verification status (14 Dec 2026):** builds with `qcc` (SDP 8.0, `gcc_ntox86_64`) and `monitord` + `sensord` run on a
> QNX 8.0 x86_64 VMware target. See the ledger below. Capture files for `evidence/` are still to be added.

## Layout

```
spec/            single source of truth: thresholds, scenarios, conformance vectors (JSON)
core/            portable C monitoring engine, NO QNX headers; unit-tested on any OS
qnx/             thin QNX adapters only: sensord, monitord (call core/), loadgen, gateway.py, run scripts
host/drivewise/  portable Python: models, engine, providers/, education, assistance
host/server.py   stdlib HTTP server + dashboard (static/index.html). No Flask, no build step
host/tests/      unittest suite (engine, simulator, education, assistance, conformance)
tools/           gen_c.py (spec -> C headers), build_qnx.bat (Windows build)
evidence/        real output captured from the QNX target (empty until it exists)
```

Language separation: **C** where QNX real-time behaviour matters, **Python** for application logic, **JavaScript** for the UI.
No framework is used; there is nothing to install to run or test the host side.

```
                         spec/thresholds.json  (one definition of every rule)
                          |                    \
                 tools/gen_c.py                 read at runtime
                          |                       |
   core/dw_engine.c (C)  ==== same vectors ====  drivewise/engine.py (Python)
        |                                          |
   qnx/monitord (QNX adapter)               providers/simulator.py
        |  verdicts via gateway.py                 |
   providers/qnx.py  ---------- VehicleSource ----------  providers/simulator.py
                                   |
                      education / assistance (safety gate) / dashboard
```

`VehicleSource` is the seam: swap `DW_SOURCE=sim` for `DW_SOURCE=qnx` and nothing above it changes. Both engines must pass
`spec/vectors.json`, and a test fails if the generated C headers drift from the spec.

## Safety design

* Severity levels: normal, informational, warning, critical. Thresholds are **prototype values**, not manufacturer specs.
* Critical -> action `STOP_SAFELY`: the assistant gives roadside guidance and offers **no** garage routing.
* A missing or impossible reading is a *sensor fault*, never "healthy"; it never hides another warning.
* The assistance layer reads the verdict from the vehicle source (not the browser), re-checks it when the driver taps
  "navigate"/"book", and fails closed if the source is unreachable. Every authorised action is audit-logged.
* The AI/LLM is optional and only translates vetted text. It never decides severity or whether driving is safe.
* Simulated data is labelled in the UI; real-time figures are shown only when the QNX core produced them.

## Run it (no QNX needed)

```
# Windows / macOS / Linux, Python 3.10+, nothing to install
cd host
python server.py                 # http://127.0.0.1:5000   (DW_SOURCE=sim is the default)
python -m unittest discover -s tests -v

# C engine tests: any host gcc (WSL Ubuntu works):   make test-core      (make test = both)
# After editing spec/*.json:                          python tools/gen_c.py   (commit the result)
```

Optional environment: `ANTHROPIC_API_KEY` (translate explanations; paid API: leave unset unless you decide to use it),
`DW_LIVE_GARAGES=1` (OpenStreetMap lookup instead of demo fixtures). No secrets belong in the repo.

## Verification ledger

| Item | Local (dev machine) | On the QNX target |
|---|---|---|
| Rules, debounce, recovery, sensor-fault handling (shared vectors) | yes | overheat scenario only |
| Safety gate, authorise flow, fail-closed, audit log | yes | no |
| Dashboard | simulated data | `qnx-ssh` mode not yet run |
| `sensord` / `monitord` / `loadgen` compile | n/a | built without warnings (before the latest priority edit) |
| Message passing, `name_attach`, timer pulses | no | yes |
| Thread priorities | no | fix applied, **not yet re-checked** with `pidin` |
| Latency / jitter / deadline figures | no | not published until re-measured |

## Bring-up on QNX (when a target exists)

See `docs/QNX_INTEGRATION.md`. Short version: create a **VMware** target from the SDP with `mkqnximage --type=vmware`
(supported on Windows hosts, needs neither Ubuntu nor the Quick Start Target Image), build with `tools\build_qnx.bat`,
copy, run `run_demo.sh`, point the host at it with `DW_SOURCE=qnx QNX_URL=http://<target-ip>:8080`, or, if the target has no Python (the stock image does not), `DW_SOURCE=qnx-ssh DW_SSH_TARGET=qnx-dw`.
