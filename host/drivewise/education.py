"""Driver education: vetted plain-language explanations. An LLM may translate this text (optional) but never
decides severity, actions or whether the car is safe to drive: those come from the engine."""
import json
import os
import urllib.request

from .config import load_data
from .models import SEVERITY_NAMES

KB = {k: v for k, v in load_data("warnings.json").items() if not k.startswith("_")}
_cache = {}


def level_for(entry, sev):
    """Highest defined level not above sev (e.g. fuel has no critical level), else the lowest one."""
    levels = sorted(int(k) for k in entry["by_sev"])
    pick = [l for l in levels if l <= sev]
    return entry["by_sev"][str(pick[-1] if pick else levels[0])]


def explain(code, sev, lang="en"):
    e = KB.get(code)
    if not e:
        return {"error": "unknown code"}
    lvl = level_for(e, sev)
    out = {"code": code, "sev": sev, "severity": SEVERITY_NAMES.get(sev, "normal"), "lamp": e["lamp"], "part": e["part"],
           "headline": lvl["headline"], "urgency": lvl["urgency"], "may_drive": lvl["may_drive"],
           "meaning": e["meaning"], "causes": e["causes"], "consequences": e["consequences"], "do": lvl["do"],
           "lang": "en", "source": "knowledge-base"}
    if lang != "en" and os.environ.get("ANTHROPIC_API_KEY"):
        key = (code, sev, lang)
        if key not in _cache:
            try:
                _cache[key] = _translate(out, lang)
            except Exception:
                _cache[key] = None
        if _cache[key]:
            out.update(_cache[key]); out["lang"] = lang; out["source"] = "llm-translation"
    return out


def _translate(e, lang):
    keys = ("headline", "urgency", "meaning", "causes", "consequences", "do")
    body = json.dumps({"model": os.environ.get("DW_MODEL", "claude-sonnet-5-5"), "max_tokens": 900,
                       "system": "Translate the JSON values into the requested language in short, plain words for a non-expert driver. "
                                 "Keep the meaning and every safety instruction exactly. Return only JSON with the same keys.",
                       "messages": [{"role": "user", "content": "Language: %s\n%s" % (lang, json.dumps({k: e[k] for k in keys}))}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "content-type": "application/json", "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"})
    with urllib.request.urlopen(req, timeout=15) as r:
        text = json.load(r)["content"][0]["text"].strip().strip("`").removeprefix("json").strip()
    got = json.loads(text)
    return {k: got[k] for k in keys if k in got}
