# Plan: QNX Global Hackathon (deadline Tue 15 Dec 2026, 21:00 GMT+2)

Rule of the plan: **real QNX evidence first, polish second.** Judges score “does it genuinely run on QNX 8.0” before anything else.
The UI, explainer and decision logic are already built and tested against a simulator, so all QNX time goes to bring-up and proof.

## Schedule: 2 days left (today Sun 13 Dec; deadline Tue 15 Dec 21:00 GMT+2)

The portable stack is built and tested. **The only critical path is a running QNX 8.0 target.** No new features.

| When | Goal | Done when |
|---|---|---|
| Sun 13 Dec, now to ~18:00 | `mkqnximage --type=vmware` target (see `docs/QNX_INTEGRATION.md`). Public repo + MIT licence created and pushed in parallel. Read the official Rules tab | `uname -a` from QNX 8.0 saved to `evidence/` |
| Sun evening | **Gate 1**: build, deploy, `monitord` + `sensord` running, state file updating. Then **Gate 2**: gateway + dashboard in `DW_SOURCE=qnx` mode | All scenarios give the same verdicts as the simulator |
| Mon 14 Dec, morning | Evidence: `pidin`, state/events, `loadgen` at low priority (flat) and above the monitor (misses). Kill/restart `monitord` | Evidence files + two screenshots |
| Mon 14 Dec, afternoon | Record the video on the target (script below). Write the Devpost text from the README | Public video link works logged out |
| Tue 15 Dec, by 12:00 | **Submit.** Re-open the page logged out and click every link | Confirmation. Afternoon is buffer only |

**Hard rule:** if there is no running QNX target by Sun 13 Dec ~22:00, say so plainly in the submission: describe the QNX adapters as written but untested, and do not claim they ran on QNX. An honest partial submission beats a false one.

## Cut lines (drop in this order if behind)
1. Extra languages and voice → keep English only.
2. Live garage lookup → keep the fixtures (they are labelled as demo data).
3. Pi 5 → QEMU only.
4. Gateway in Python on target → add an SSH-polling provider (`host/drivewise/providers/`): the seam already exists (`VehicleSource`).
5. Never cut: C core on QNX, safety gate, latency/jitter panel, stress demo, evidence folder.

## Demo video (under 3:00, shown on the QNX target)
| Time | Shot | Line |
|---|---|---|
| 0:00 | Dashboard, one lamp lights | “Most drivers don’t know what this light means.” |
| 0:15 | Terminal: `uname -a`, `pidin` showing priorities 50 / 50 / 20 | “This runs on QNX 8.0. The safety path outranks everything else.” |
| 0:35 | Inject overheat → explanation card → **no garage option, roadside help** | “Critical means stop. MotivIQ will not send you to drive on.” |
| 1:05 | Reset → slow tyre leak → garages → tap *Take me there now* | “For a safe fault the driver chooses.” |
| 1:35 | Stress button; latency stays flat | “Four CPU hogs, same timing.” |
| 2:00 | Run `loadgen` above the monitor’s priority: deadline misses climb | “Get priorities wrong and you miss deadlines. That is why a real-time OS.” |
| 2:25 | Kill gateway and dashboard server; `monitord` log keeps deciding | “The AI and UI can fail. The verdict can’t.” |
| 2:45 | Title card with repo URL | One line on impact |

Video rules: shows the project on the device it was built for; public on YouTube; **no third-party trademarks or copyrighted music** (no car-brand logos on screen, use no music or royalty-free).

## Devpost description: lead with these
- The problem and who it is for (every driver, especially those without mechanical knowledge).
- Mixed criticality: the AI never sits in the safety loop.
- Measured, not claimed: p99 decision latency, jitter, deadline misses, under load.
- A table pointing reviewers at the QNX-specific files and the `evidence/` folder.
- Honest scope: sensors are simulated; the architecture maps to a real CAN/LIN gateway.

## Submission checklist
- [ ] Repo is new, public, MIT `LICENSE` visible in the About box, created in the submission period
- [ ] README has QNX version (8.0), target (QEMU x86_64 or Pi 5), toolchain (`qcc` from SDP 8.0)
- [ ] `evidence/` contains real target output (uname, pidin, state, events, load test images)
- [ ] Category selected: Automotive & Mobility
- [ ] Video < 3:00, public, shows the target
- [ ] Description names the exact files/functions that prove the QNX connection
- [ ] If entering the codelab bonus: codelab URL in the designated field
- [ ] Submitted by Tue 15 Dec 12:00; verified logged-out

## Stretch (only after Gate 2), each has its own prize angle
- **Best Codelab / Tutorial ($3,500):** `docs/codelab.md`, “Build a mixed-criticality warning monitor on QNX in 45 minutes”, using this repo’s steps and the load-test experiment. Cheap because the material already exists.
- **Best use of QNX-specific technologies ($3,500):** add one more native feature: a resource manager exposing `/dev/vehicle/sensors`, or adaptive partitioning to guarantee the monitor a CPU share, or a trace capture analysed in the dashboard.
- **Design:** native QNX Screen HMI instead of the browser. Only if the graphics path works in your target on day 1; the browser path is the safe default.

## Risks
| Risk | Mitigation |
|---|---|
| QEMU/QSTI route blocked (Ubuntu host required, package download failed) | Use `mkqnximage --type=vmware` on Windows. Headless target + browser dashboard needs no graphics. Pi 5 is the other option |
| `qcc -V` variant or `on -p` syntax differs | Day 1: run `qcc -V`, fix `Makefile`; `on -h` for syntax |
| No Python on the image | Poll state over SSH from the host (cut line 4) |
| `tracelogger` unavailable on stock kernel | Skip trace, keep own `ClockCycles` metrics, which are already in the dashboard |
| Similar projects (agentic dashboards, telemetry, tracing already submitted) | Win on proof: native C, measured latency under load, safety-gated AI, human-centred product |
| Eligibility surprise | Read the official Rules tab on day 1 (country list, individual entry) |
