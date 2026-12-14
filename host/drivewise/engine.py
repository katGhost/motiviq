"""Monitoring engine (portable Python reference implementation).

Same rules, same debounce, same hysteresis as core/src/dw_engine.c: both read spec/thresholds.json and are
held to spec/vectors.json by their tests. On QNX the C engine is authoritative; this one drives simulated mode
and lets the whole stack be developed and tested without a QNX target.
"""
import math
from dataclasses import dataclass

from .config import load_spec
from .models import action_for


@dataclass
class Change:
    code: str
    sev: int
    prev_sev: int
    value: float


class Engine:
    def __init__(self, spec=None):
        self.spec = spec or load_spec()
        self.rules = self.spec["rules"]
        self.codes = list(self.rules) + self.spec["extra_codes"]
        self.range = {f: tuple(r) for f, r in self.spec["valid_range"].items()}
        self.debounce = self.spec["debounce_frames"]
        self.clear = self.spec["clear_frames"]
        self.latched = {c: 0 for c in self.codes}
        self._pend = {c: [0, 0] for c in self.codes}          # [severity, consecutive frames]

    # -- helpers -------------------------------------------------------------------------------
    def valid(self, field, v):
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return False
        lo, hi = self.range[field]
        return lo <= v <= hi

    def classify(self, sample):
        """Stateless: raw severity per code for one sample (no debounce)."""
        raw = {c: 0 for c in self.codes}
        for f in self.spec["fields"]:
            if not self.valid(f, sample.get(f)):
                raw["SENSOR_FAULT"] = 1                      # unknown is not "healthy"
        for code, r in self.rules.items():
            v = sample.get(r["field"])
            if not self.valid(r["field"], v):
                continue                                     # cannot judge a missing reading
            w = r.get("when")
            if w:
                wv = sample.get(w["field"])
                if self.valid(w["field"], wv) and not wv > w["gt"]:
                    continue                                 # condition false -> rule off. Unknown -> stay cautious
            high = r["dir"] == "high"
            crit = r["crit"] if r["crit"] is not None else (math.inf if high else -math.inf)
            if high:
                sev = 3 if v >= crit else 2 if v >= r["warn"] else 1 if v >= r["info"] else 0
            else:
                sev = 3 if v < crit else 2 if v < r["warn"] else 1 if v < r["info"] else 0
            raw[code] = sev
        return raw

    # -- stateful ------------------------------------------------------------------------------
    def step(self, sample):
        """Debounce + hysteresis. Returns the alert changes this frame (empty while steady: no duplicate alerts)."""
        raw = self.classify(sample)
        out = []
        for code in self.codes:
            pend = self._pend[code]
            if raw[code] == pend[0]:
                pend[1] += 1
            else:
                pend[0], pend[1] = raw[code], 1
            cur = self.latched[code]
            need = self.debounce if raw[code] > cur else self.clear if raw[code] < cur else 0
            if need and pend[1] >= need:
                r = self.rules.get(code)
                out.append(Change(code, raw[code], cur, sample.get(r["field"]) if r else None))
                self.latched[code] = raw[code]
        return out

    def warnings(self):
        return [{"code": c, "sev": s} for c, s in self.latched.items() if s]

    def overall(self):
        return max(self.latched.values(), default=0)

    def action(self):
        return action_for(self.overall())
