"""QNX source for targets WITHOUT Python: the host streams the C monitor's output files over one SSH session.

The verdicts are still produced by the C engine on the target (monitord). This class only transports them:
it runs a tiny shell loop on the target that cats /tmp/dw_state.json and the tail of /tmp/dw_events.ndjson,
and parses the lines. Scenario commands go back through short ssh calls that write to sensord's FIFO.
"""
import json
import re
import shlex
import subprocess
import threading
import time

from ..models import Snapshot
from .base import VehicleSource

STALE_S = 3.0
LOOP = ("while true; do cat /tmp/dw_state.json 2>/dev/null; tail -n 8 /tmp/dw_events.ndjson 2>/dev/null; "
        "sleep 0.2 2>/dev/null || sleep 1; done")
BIN = "/data/motiviq"


class QnxSshSource(VehicleSource):
    mode = "qnx"

    def __init__(self, target, ssh_opts="", autostart=True):
        self.target = target
        self.opts = shlex.split(ssh_opts, posix=False) if ssh_opts else []
        self.lock = threading.Lock()
        self._state, self._state_t = None, 0.0
        self._events, self._seen = [], set()
        self._last_seq = None
        self._proc, self._run, self._err = None, False, None
        if autostart:
            self.start()

    # -- parsing (pure, unit-tested) ---------------------------------------------------------
    def ingest(self, line, now=None):
        line = line.strip()
        if not line.startswith("{"):
            return
        try:
            j = json.loads(line)
        except ValueError:
            return
        with self.lock:
            if "sensors" in j:
                # The loop re-reads the same file even if monitord or sensord has died, so arrival time proves
                # nothing. Data counts as fresh only when the frame counter is seen to move.
                seq = j.get("seq")
                if self._last_seq is not None and seq != self._last_seq:
                    self._state_t = now if now is not None else time.time()
                self._state, self._last_seq, self._err = j, seq, None
            elif "id" in j and "code" in j:
                # monitord restarts its ids at 1, so key on (id, target time) and number events on the host.
                key = (j["id"], j.get("t_ms"))
                if key not in self._seen:
                    self._seen.add(key)
                    t = now if now is not None else time.time()
                    self._events.append({**j, "id": len(self._events) + 1, "t_ms": int(t * 1000),
                                         "target_t_ms": j.get("t_ms")})

    # -- transport ----------------------------------------------------------------------------
    def _ssh(self, command, timeout=8):
        return subprocess.run(["ssh", *self.opts, "-o", "BatchMode=yes", self.target, command],
                              capture_output=True, text=True, timeout=timeout)

    def start(self):
        self._run = True
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        while self._run:
            try:
                self._proc = subprocess.Popen(["ssh", *self.opts, "-o", "BatchMode=yes", "-o", "ServerAliveInterval=5", self.target, LOOP],
                                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for line in self._proc.stdout:
                    self.ingest(line)
                err = (self._proc.stderr.read() or "").strip()
                with self.lock:
                    self._err = err or "SSH session to the target ended"
            except Exception as ex:
                with self.lock:
                    self._err = "cannot start ssh (%s)" % ex
            time.sleep(1.0)                                  # reconnect

    def snapshot(self):
        with self.lock:
            st, age, err = self._state, time.time() - self._state_t, self._err
        if st is None or age > STALE_S:
            return Snapshot(mode="qnx", error="No fresh data from the QNX target%s" % (": " + err if err else ""))
        return Snapshot(mode="qnx", sensors=st["sensors"], warnings=st.get("warnings", []), overall_sev=st["overall_sev"],
                        action=st["action"], rt=st.get("rt"), seq=st.get("seq", 0), uptime_ms=st.get("uptime_ms", 0))

    def events(self, since=0):
        with self.lock:
            return sorted((e for e in self._events if e["id"] > since), key=lambda e: e["id"])

    def inject(self, scenario):
        if not re.fullmatch(r"[a-z]+", scenario or ""):
            return False
        try:
            return self._ssh("echo 'scenario %s' > /tmp/dw_ctl" % scenario).returncode == 0
        except Exception:
            return False

    def set_load(self, on, **kw):
        cmd = ("slay -Q loadgen; %s/loadgen 4 60 10 >/dev/null 2>&1 &" % BIN) if on else "slay -Q loadgen"
        try:
            return self._ssh(cmd).returncode == 0
        except Exception:
            return False

    def close(self):
        self._run = False
        if self._proc:
            self._proc.terminate()
