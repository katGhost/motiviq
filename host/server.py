#!/usr/bin/env python3
"""MotivIQ host app. Stdlib only (no install): serves the dashboard and a small JSON API.

  DW_SOURCE=sim  (default)  simulated vehicle, Python engine. The UI labels everything SIMULATED.
  DW_SOURCE=qnx             verdicts come from the C engine on the QNX target, via qnx/gateway/gateway.py (QNX_URL).
  DW_SOURCE=qnx-ssh         same, for a target without Python: streamed over SSH (DW_SSH_TARGET, DW_SSH_OPTS).

Everything below the data source (education, assistance, dashboard) is identical in both modes.
"""
import json
import mimetypes
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motiviq import config, education
from motiviq.assistance import Assistance
from motiviq.providers import make_source

ROOT = os.path.dirname(os.path.abspath(__file__))
SOURCE = make_source(config.SOURCE, config.QNX_URL)
ASSIST = Assistance()


def qs(q, key, default):
    return q.get(key, [default])[0]


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)

    def _loc(self, q):
        lat, lon = qs(q, "lat", None), qs(q, "lon", None)
        return (float(lat), float(lon)) if lat and lon else (None, None)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            with open(os.path.join(ROOT, "static", "index.html"), "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if u.path.startswith("/static/"):
            static_root = os.path.realpath(os.path.join(ROOT, "static"))
            asset_path = os.path.realpath(os.path.join(ROOT, u.path.lstrip("/")))
            if not asset_path.startswith(static_root + os.sep) or not os.path.isfile(asset_path):
                return self._send(404, {"error": "not found"})
            content_type = mimetypes.guess_type(asset_path)[0] or "application/octet-stream"
            with open(asset_path, "rb") as f:
                return self._send(200, f.read(), content_type)
        if u.path == "/api/state":
            snap = SOURCE.snapshot().to_dict()
            if snap.get("error"):
                snap["sensors"] = snap.get("sensors") or None
            return self._send(200, snap)
        if u.path == "/api/events":
            return self._send(200, {"events": SOURCE.events(int(qs(q, "since", "0")))})
        if u.path == "/api/health":
            return self._send(200, {"mode": SOURCE.mode})
        if u.path == "/api/explain":
            return self._send(200, education.explain(qs(q, "code", ""), int(qs(q, "sev", "2")), qs(q, "lang", "en")))
        if u.path == "/api/garages":
            lat, lon = self._loc(q)
            return self._send(200, ASSIST.options(SOURCE.snapshot(), lat, lon))
        if u.path == "/api/audit":
            return self._send(200, {"audit": ASSIST.audit})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        if self.path == "/api/inject":
            ok = SOURCE.inject(str(body.get("scenario", "")))
            return self._send(200 if ok else 400, {"ok": ok})
        if self.path == "/api/load":
            return self._send(200, {"ok": SOURCE.set_load(bool(body.get("on")), threads=4, seconds=60)})
        if self.path == "/api/authorize":
            res = ASSIST.authorize(str(body.get("kind", "")), str(body.get("garage_id", "")), SOURCE.snapshot(),
                                   body.get("lat"), body.get("lon"))
            return self._send(200 if res["ok"] else 403, res)
        self._send(404, {"error": "not found"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("MotivIQ dashboard: http://127.0.0.1:%d   source=%s%s" % (
        config.PORT, config.SOURCE, "  (SIMULATED data)" if not config.SOURCE.startswith("qnx") else "  (QNX target)"))
    ThreadingHTTPServer(("127.0.0.1", config.PORT), H).serve_forever()
