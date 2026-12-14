"""Assistance layer: garage suggestions behind a safety gate, plus user-authorised external actions.

Rules enforced here (and tested):
  * The gate comes from the vehicle source (the QNX monitor in QNX mode), never from the browser.
  * STOP_SAFELY, or any source error, means no routing to a garage at all: roadside help only (fail closed).
  * Navigation / booking are never performed silently: they need an explicit authorize() call, which re-checks
    the gate at that moment and is written to an audit log.
"""
import json
import math
import time
import urllib.parse
import urllib.request

from .config import LIVE_GARAGES, load_data

_DATA = load_data("garages.json")
DEFAULT_LOCATION = _DATA["default_location"]
EMERGENCY_NOTE = "If you are in danger or on a highway, call 112."


def _slug(name):
    return "".join(c.lower() if c.isalnum() else "-" for c in name).strip("-")


def haversine_km(a, b, c, d):
    p = math.pi / 180
    h = 0.5 - math.cos((c - a) * p) / 2 + math.cos(a * p) * math.cos(c * p) * (1 - math.cos((d - b) * p)) / 2
    return 12742 * math.asin(math.sqrt(h))


def gate_for(snapshot):
    if snapshot.error:
        return "stop"                                   # cannot verify the car: fail closed
    return {"STOP_SAFELY": "stop", "DRIVE_TO_GARAGE": "go", "SCHEDULE": "schedule"}.get(snapshot.action, "clear")


def _overpass(lat, lon, radius=8000):
    q = '[out:json][timeout:6];node["shop"="car_repair"](around:%d,%f,%f);out 12;' % (radius, lat, lon)
    req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=urllib.parse.urlencode({"data": q}).encode())
    with urllib.request.urlopen(req, timeout=7) as r:
        els = json.load(r).get("elements", [])
    return [{"name": e.get("tags", {}).get("name", "Car repair"), "lat": e["lat"], "lon": e["lon"], "services": ["car repair"],
             "open_until": e.get("tags", {}).get("opening_hours", "check hours"), "tow": False} for e in els]


class Assistance:
    def __init__(self):
        self.audit = []

    def _pool(self, lat, lon):
        pool = _DATA["garages"]
        if LIVE_GARAGES:
            try:
                pool = _overpass(lat, lon) or pool
            except Exception:
                pass
        return [{**g, "id": _slug(g["name"])} for g in pool]

    def _ranked(self, lat, lon):
        out = [{**g, "km": round(haversine_km(lat, lon, g["lat"], g["lon"]), 1)} for g in self._pool(lat, lon)]
        for g in out:
            g["eta_min"] = round(g["km"] / 35 * 60 + 2)
        return sorted(out, key=lambda g: g["km"])

    def options(self, snapshot, lat=None, lon=None):
        lat = DEFAULT_LOCATION["lat"] if lat is None else lat
        lon = DEFAULT_LOCATION["lon"] if lon is None else lon
        gate = gate_for(snapshot)
        ranked = self._ranked(lat, lon)
        if gate == "stop":
            return {"gate": "stop", "options": [],
                    "roadside": {"message": "Stop safely and call roadside assistance or a tow. " + EMERGENCY_NOTE,
                                 "tow_garages": [g for g in ranked if g.get("tow")][:3]}}
        return {"gate": gate, "options": ranked[:3] if gate != "clear" else []}

    def authorize(self, kind, garage_id, snapshot, lat=None, lon=None, when=None):
        """The driver tapped a button. Re-check the gate now; only then release the external action."""
        gate = gate_for(snapshot)
        allowed = {"navigate": ("go",), "book": ("go", "schedule")}.get(kind)
        if allowed is None:
            return {"ok": False, "reason": "unknown action"}
        if gate not in allowed:
            self._log(kind, garage_id, False, gate)
            return {"ok": False, "reason": "blocked_by_safety_gate", "gate": gate}
        g = next((g for g in self._ranked(DEFAULT_LOCATION["lat"] if lat is None else lat,
                                          DEFAULT_LOCATION["lon"] if lon is None else lon) if g["id"] == garage_id), None)
        if not g:
            return {"ok": False, "reason": "unknown garage"}
        self._log(kind, garage_id, True, gate)
        res = {"ok": True, "kind": kind, "garage": g["name"]}
        if kind == "navigate":
            res["nav_url"] = "https://www.google.com/maps/dir/?api=1&destination=%f,%f" % (g["lat"], g["lon"])
        else:
            res["note"] = "Booking request drafted for %s (demo: nothing is sent)." % g["name"]
        return res

    def _log(self, kind, garage_id, ok, gate):
        self.audit.append({"t": int(time.time()), "action": kind, "garage": garage_id, "allowed": ok, "gate": gate})
