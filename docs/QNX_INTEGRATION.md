# QNX integration guide

Status: built and started on a QNX 8.0 VMware target (see the README ledger). The dashboard link and load tests are still to be verified.

## 1. Get a target without Ubuntu or the QSTI package

The QSTI/Quick Start Target Image package failed to download (artifact not found) and Ubuntu VMs are unstable, so do not depend on either.
The official SDP 8.0 quickstart creates a VMware VM target with `mkqnximage`, which builds its image from the installed SDP.
Supported host/VM combinations listed for `mkqnximage`: VMware on Windows (x86-64), VirtualBox on Windows (x86-64), QEMU on Ubuntu.

```
C:\Users\Me\qnx800\qnxsdp-env.bat
mkdir C:\vm\dw && cd C:\vm\dw
mkqnximage --type=vmware --arch=x86_64 --hostname=qnx-dw --run
mkqnximage --getip
```

* VMware Workstation Player: `mkqnximage` cannot start/stop it; open `local\vmware_files\vmware.vmx` yourself.
* VirtualBox: create a host-only network with DHCP first, otherwise the VM fails to boot with a vague error.
* If `--ssh-ident` is supported on Windows use it; otherwise the default root login is fine for a local-only VM. Never expose the VM.
* Time-box: if no VM answers `uname -a` within a couple of hours, report the exact `mkqnximage` error output, not a paraphrase.

## 2. Build and deploy

`tools\build_qnx.bat` (Windows) or `make ARCH=x86_64` (Linux/WSL with the Linux SDP). The core engine is compiled into `monitord`; `sensord` only needs the generated header.

## 3. Verify, in this order (record each result in `evidence/`)

1. `uname -a`, `pidin`: proves the target is QNX 8.0.
2. `monitord` starts, `/dev/name/local/dw_monitor` exists.
3. `sensord` starts and `/tmp/dw_state.json` updates (frame counter increases).
4. `echo "scenario overheat" > /tmp/dw_ctl` produces a CRITICAL event in `/tmp/dw_events.ndjson`.
5. Same outcome for every scenario in `spec/thresholds.json`; compare with the simulated run.
6. `gateway.py` reachable from the host; dashboard in `DW_SOURCE=qnx` mode shows "decided live by the QNX 8.0 core".
7. Only now: latency/jitter under `loadgen`, and kill/restart of `monitord`.

## 4. To verify (known unknowns)

| Question | If it turns out differently |
|---|---|
| `qcc -V` variant names (`gcc_ntox86_64`) | adjust `Makefile` / `tools\build_qnx.bat` |
| `on -p 10 <cmd>` syntax | use `nice`/`on -p10`; see `on -h` |
| Python available on the target image | **Confirmed absent** on the VMware image: use `DW_SOURCE=qnx-ssh` (host streams the state files over SSH) |
| `/tmp` is writable RAM filesystem; `mkfifo` works | use `/data/motiviq` |
| `tracelogger` works on the stock kernel | skip it; `ClockCycles` metrics already exist |
| Real QNX headers differ from the stubs used for syntax checking | fix compile errors; the logic lives in `core/` and is already tested |

## 5. Dependency notes for portability

* `core/` uses only `math.h`, `string.h`. Safe anywhere.
* `qnx/` uses QNX-only APIs on purpose; keep it that way and keep decisions out of it.
* `host/` is Python stdlib only. Nothing from it runs on the target except `qnx/gateway/gateway.py` (also stdlib).
