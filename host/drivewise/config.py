import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # repo root
SPEC_DIR = os.path.join(ROOT, "spec")
DATA_DIR = os.path.join(ROOT, "host", "data")


def load_spec(name="thresholds.json"):
    with open(os.path.join(SPEC_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def load_data(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as f:
        return json.load(f)


# Environment (no secrets in source control: keys come from the environment only)
SOURCE = os.environ.get("DW_SOURCE", "sim")                    # "sim" or "qnx"
QNX_URL = os.environ.get("QNX_URL", "http://127.0.0.1:8080").rstrip("/")
PORT = int(os.environ.get("PORT", "5000"))
LIVE_GARAGES = os.environ.get("DW_LIVE_GARAGES") == "1"
