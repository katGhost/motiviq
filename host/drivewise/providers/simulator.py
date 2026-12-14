import math
import random
import threading
import time

from ..config import load_spec
from ..engine import Engine
from ..models import Snapshot, action_for
from .base import VehicleSource

DT = 0.01        # one frame = 10 ms, matching DW_TICK_HZ=100 in the C core


class Simulator:
    """Controllable, repeatable telemetry. Pure logic: no threads, no clock. Same model as qnx/src/sensord.c.
    Readings are SIMULATED and must always be presented as such."""

    def __init__(self, seed=1, spec=None):
        self.spec = spec or load_spec()
        self.rng = random.Random(seed)
        self.fields = self.spec["fields"]
        self.cur = dict(self.spec["nominal"])
        self.scenario = None

    def scenarios(self):
        return ["normal"] + list(self.spec["scenarios"])

    def set_scenario(self, name):
        if name in ("normal", "reset"):
            self.scenario = None
            self.cur = dict(self.spec["nominal"])         # reset snaps back to healthy
            return True
        if name in self.spec["scenarios"]:
            self.scenario = name
            return True
        return False

    def step(self, dt=DT):
        tgt = dict(self.spec["nominal"])
        rate = dict(self.spec["recovery_rate"])
        if self.scenario:
            for f, t, r in self.spec["scenarios"][self.scenario]:
                tgt[f], rate[f] = t, r
        for f in self.fields:
            if tgt[f] is None:
                self.cur[f] = None                        # sensor stops reporting
            elif self.cur[f] is None:
                self.cur[f] = tgt[f]                      # sensor came back
            else:
                d, step = tgt[f] - self.cur[f], rate[f] * dt
                self.cur[f] = tgt[f] if abs(d) <= step else self.cur[f] + math.copysign(step, d)
        out = {}
        for f in self.fields:
            v = self.cur[f]
            amp = self.spec["noise"][f]
            out[f] = None if v is None else (v + self.rng.uniform(-amp, amp) if amp else v)
        if out["misfire_pct"] is not None:
            out["misfire_pct"] = max(0.0, out["misfire_pct"])
        return out


class SimulatedSource(VehicleSource):
    mode = "simulated"

    def __init__(self, seed=1, autostart=True):
        self.sim = Simulator(seed)
        self.engine = Engine(self.sim.spec)
        self.lock = threading.Lock()
        self._events, self._seq, self._last = [], 0, dict(self.sim.cur)
        self._t0 = time.time()
        self._run = False
        if autostart:
            self.start()

    def advance(self, frames=1):
        """Step the simulated vehicle (the background thread calls this; tests call it directly)."""
        with self.lock:
            for _ in range(frames):
                sample = self.sim.step()
                self._seq += 1
                self._last = sample
                for ch in self.engine.step(sample):
                    self._events.append({"id": len(self._events) + 1, "t_ms": int(time.time() * 1000), "code": ch.code,
                                         "sev": ch.sev, "prev_sev": ch.prev_sev, "action": action_for(ch.sev),
                                         "value": None if ch.value is None else round(ch.value, 2), "detect_latency_us": None})

    def start(self):
        self._run = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while self._run:
            self.advance(1)
            time.sleep(DT)

    def snapshot(self):
        with self.lock:
            sensors = {k: (None if v is None else round(v, 2)) for k, v in self._last.items()}
            return Snapshot(mode="simulated", sensors=sensors, warnings=self.engine.warnings(),
                            overall_sev=self.engine.overall(), action=self.engine.action(), rt=None,
                            seq=self._seq, uptime_ms=int((time.time() - self._t0) * 1000))

    def events(self, since=0):
        with self.lock:
            return [e for e in self._events if e["id"] > since]

    def inject(self, scenario):
        with self.lock:
            return self.sim.set_scenario(scenario)

    def close(self):
        self._run = False
