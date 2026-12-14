#!/usr/bin/env python3
"""MotivIQ gateway - tiny HTTP bridge between the QNX real-time core and the dashboard.

Runs ON the QNX target (stdlib only, low priority). It never makes safety decisions: it only
reads what monitord wrote (/tmp/dw_state.json, /tmp/dw_events.ndjson) and forwards scenario
commands to sensord's FIFO.

The simulated vehicle used for laptop development lives in host/drivewise/providers/simulator.py,
not here: this file only ever fronts the real QNX core.
"""
import argparse, json, os, platform, subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

STATE_FILE, EVENTS_FILE, CTL_FIFO = "/tmp/dw_state.json", "/tmp/dw_events.ndjson", "/tmp/dw_ctl"
ARGS = None
LOAD_PROC = None


# ----------------------------------------------------------------------------- real (QNX) side
def read_state():
    try:
        with open(STATE_FILE) as f: s = json.load(f)
        s["mode"] = "qnx"
        return s
    except (OSError, ValueError):
        return {"error": "monitord not running (no /tmp/dw_state.json)", "mode": "qnx"}


def read_events(since):
    out = []
    try:
        with open(EVENTS_FILE) as f:
            for line in f:
                try: e = json.loads(line)
                except ValueError: continue
                if e["id"] > since: out.append(e)
    except OSError: pass
    return out


def send_scenario(name):
    try:
        fd = os.open(CTL_FIFO, os.O_WRONLY | os.O_NONBLOCK)
        os.write(fd, ("scenario %s\n" % name).encode()); os.close(fd); return True
    except OSError: return False


def set_load(on, threads=4, seconds=30, prio=10):
    global LOAD_PROC
    if LOAD_PROC and LOAD_PROC.poll() is None: LOAD_PROC.terminate()
    LOAD_PROC = None
    if on:
        LOAD_PROC = subprocess.Popen([os.path.join(ARGS.bin_dir, "loadgen"), str(threads), str(seconds), str(prio)])
    return True


# ----------------------------------------------------------------------------- http
class H(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204); self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type"); self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/state": self._json(read_state())
        elif u.path == "/api/events":
            since = int(parse_qs(u.query).get("since", ["0"])[0]); self._json({"events": read_events(since)})
        elif u.path == "/api/health":
            self._json({"mode": "qnx", "os": platform.system(), "uname": " ".join(os.uname())})
        else: self._json({"error": "not found"}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try: body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError: return self._json({"error": "bad json"}, 400)
        if self.path == "/api/inject":
            name = body.get("scenario", "")
            if not (name.isalpha() and name.islower()): return self._json({"error": "bad scenario name"}, 400)
            self._json({"ok": send_scenario(name), "scenario": name})
        elif self.path == "/api/load":
            self._json({"ok": set_load(bool(body.get("on")), int(body.get("threads", 4)), int(body.get("seconds", 30)))})
        else: self._json({"error": "not found"}, 404)

    def log_message(self, *a): pass


def main():
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--bin-dir", default=os.path.dirname(os.path.abspath(__file__)))
    ARGS = ap.parse_args()
    with open("/tmp/dw_gateway.pid", "w") as f: f.write(str(os.getpid()))
    srv = ThreadingHTTPServer(("0.0.0.0", ARGS.port), H)
    print("gateway on :%d" % ARGS.port, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
