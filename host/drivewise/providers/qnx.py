"""Reads verdicts from the gateway on the QNX target. The C engine (core/ via monitord) is authoritative;
nothing here re-decides severity or action."""
import json
import urllib.request

from ..models import Snapshot
from .base import VehicleSource


class QnxGatewaySource(VehicleSource):
    mode = "qnx"

    def __init__(self, base_url, timeout=2.0):
        self.base = base_url.rstrip("/")
        self.timeout = timeout

    def _call(self, method, path, body=None):
        req = urllib.request.Request(self.base + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.load(r)

    def snapshot(self):
        try:
            j = self._call("GET", "/api/state")
            if "sensors" not in j:
                return Snapshot(mode="qnx", error=j.get("error", "no data from the QNX monitor"))
            return Snapshot(mode="qnx", sensors=j["sensors"], warnings=j.get("warnings", []), overall_sev=j["overall_sev"],
                            action=j["action"], rt=j.get("rt"), seq=j.get("seq", 0), uptime_ms=j.get("uptime_ms", 0))
        except Exception as ex:                              # unreachable target: consumers must fail closed
            return Snapshot(mode="qnx", error="QNX gateway unreachable (%s)" % ex)

    def events(self, since=0):
        try:
            return self._call("GET", "/api/events?since=%d" % since).get("events", [])
        except Exception:
            return []

    def inject(self, scenario):
        try:
            return bool(self._call("POST", "/api/inject", {"scenario": scenario}).get("ok"))
        except Exception:
            return False

    def set_load(self, on, **kw):
        try:
            return bool(self._call("POST", "/api/load", {"on": on, **kw}).get("ok"))
        except Exception:
            return False
