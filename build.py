#!/usr/bin/env python3
"""Build a self-contained HTML dashboard of OpenCode models and their token limits.

Data comes from the running OpenCode service: `opencode api get /api/model`.
Run `python3 build.py` (or `./refresh.sh`) to regenerate dashboard.html.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "models.raw.json"
RAW_SESSIONS = HERE / "sessions.raw.json"
OUT = HERE / "dashboard.html"
ENCODING = "utf-8"
BUILT_WITH = "DeepSeek V4.1 Flash Free"


def opencode_argv(*args):
    """Return an argv for the OpenCode CLI that also works for Windows shims."""
    exe = shutil.which("opencode") or "opencode"
    if os.name == "nt" and exe.lower().endswith((".cmd", ".bat")):
        return [os.environ.get("COMSPEC", "cmd.exe"), "/c", exe, *args]
    return [exe, *args]


def fetch_models():
    try:
        result = subprocess.run(
            opencode_argv("api", "get", "/api/model"),
            capture_output=True,
            text=True,
            encoding=ENCODING,
            check=True,
            timeout=30,
        )
        data = json.loads(result.stdout)
        RAW.write_text(json.dumps(data, indent=2) + "\n", encoding=ENCODING)
        return data
    except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
        print(f"Could not fetch live data ({exc}); using {RAW.name}", file=sys.stderr)
        if not RAW.exists():
            raise
        return json.loads(RAW.read_text(encoding=ENCODING))


def fetch_sessions():
    """Fetch every session; each carries the cumulative tokens used by its model."""
    try:
        result = subprocess.run(
            opencode_argv("api", "get", "/api/session"),
            capture_output=True,
            text=True,
            encoding=ENCODING,
            check=True,
            timeout=30,
        )
        data = json.loads(result.stdout)
        RAW_SESSIONS.write_text(json.dumps(data, indent=2) + "\n", encoding=ENCODING)
        return data
    except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
        print(f"Could not fetch sessions ({exc}); using {RAW_SESSIONS.name}", file=sys.stderr)
        if not RAW_SESSIONS.exists():
            return {"data": []}
        return json.loads(RAW_SESSIONS.read_text(encoding=ENCODING))


def usage_totals(sessions_payload):
    """Aggregate per-model token usage from the session list."""
    usage = {}
    for session in sessions_payload.get("data", []):
        model = session.get("model") or {}
        mid = f"{model.get('providerID', 'unknown')}/{model.get('id', 'unknown')}"
        tokens = session.get("tokens") or {}
        cache = tokens.get("cache") or {}
        entry = usage.setdefault(
            mid,
            {
                "input": 0,
                "output": 0,
                "reasoning": 0,
                "cacheRead": 0,
                "cacheWrite": 0,
                "cost": 0.0,
                "sessions": 0,
                "lastUsed": 0,
            },
        )
        entry["input"] += tokens.get("input", 0) or 0
        entry["output"] += tokens.get("output", 0) or 0
        entry["reasoning"] += tokens.get("reasoning", 0) or 0
        entry["cacheRead"] += cache.get("read", 0) or 0
        entry["cacheWrite"] += cache.get("write", 0) or 0
        entry["cost"] += session.get("cost", 0) or 0
        entry["sessions"] += 1
        entry["lastUsed"] = max(entry["lastUsed"], (session.get("time") or {}).get("updated", 0) or 0)
    for entry in usage.values():
        entry["total"] = entry["input"] + entry["output"] + entry["reasoning"]
        entry["cost"] = round(entry["cost"], 6)
    return usage


def empty_usage():
    return {
        "input": 0,
        "output": 0,
        "reasoning": 0,
        "cacheRead": 0,
        "cacheWrite": 0,
        "cost": 0.0,
        "sessions": 0,
        "lastUsed": 0,
        "total": 0,
    }


_version_cache = {"value": None, "at": 0.0}


def version(max_age=3600):
    """Return the OpenCode version, cached for an hour to avoid a subprocess per sync."""
    now = time.monotonic()
    cached = _version_cache["value"]
    if cached is not None and now - _version_cache["at"] < max_age:
        return cached
    try:
        value = subprocess.run(
            opencode_argv("--version"),
            capture_output=True,
            text=True,
            encoding=ENCODING,
            check=True,
            timeout=15,
        ).stdout.strip()
    except subprocess.SubprocessError:
        value = cached or "unknown"
    _version_cache.update(value=value, at=now)
    return value


def normalize(payload, sessions_payload=None):
    usage = usage_totals(sessions_payload or {})
    sessions = sessions_payload or {}
    models = []
    for m in payload.get("data", []):
        limit = m.get("limit") or {}
        cost = (m.get("cost") or [{}])[0]
        caps = m.get("capabilities") or {}
        mid = f"{m.get('providerID')}/{m.get('modelID')}"
        models.append(
            {
                "id": mid,
                "provider": m.get("providerID", "unknown"),
                "name": m.get("name") or m.get("modelID"),
                "context": limit.get("context") or 0,
                "output": limit.get("output") or 0,
                "status": m.get("status", "active"),
                "enabled": bool(m.get("enabled", True)),
                "available": True,
                "type": m.get("type", "chat"),
                "input": caps.get("input", []),
                "outputTypes": caps.get("output", []),
                "tools": bool(caps.get("tools", False)),
                "reasoning": bool(caps.get("reasoning", False)),
                "variants": [v.get("id") for v in (m.get("variants") or [])],
                "costIn": cost.get("input", 0) or 0,
                "costOut": cost.get("output", 0) or 0,
                "cacheRead": (cost.get("cache") or {}).get("read", 0) or 0,
                "released": (m.get("time") or {}).get("released", 0) or 0,
                "usage": usage.pop(mid, empty_usage()),
            }
        )

    # Models that were used in earlier sessions but are no longer offered.
    for mid, used in usage.items():
        provider, _, name = mid.partition("/")
        models.append(
            {
                "id": mid,
                "provider": provider or "unknown",
                "name": name or mid,
                "context": 0,
                "output": 0,
                "status": "unavailable",
                "enabled": False,
                "available": False,
                "type": "chat",
                "input": [],
                "outputTypes": [],
                "tools": False,
                "reasoning": False,
                "variants": [],
                "costIn": 0,
                "costOut": 0,
                "cacheRead": 0,
                "released": 0,
                "usage": used,
            }
        )

    models.sort(key=lambda x: (not x["available"], -x["context"], x["id"]))

    totals = empty_usage()
    for m in models:
        for key in ("input", "output", "reasoning", "cacheRead", "cacheWrite", "total"):
            totals[key] += m["usage"].get(key, 0)
        totals["cost"] += m["usage"].get("cost", 0)
        totals["sessions"] += m["usage"].get("sessions", 0)
        totals["lastUsed"] = max(totals["lastUsed"], m["usage"].get("lastUsed", 0) or 0)
    totals["cost"] = round(totals["cost"], 6)

    return {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "version": version(),
        "directory": payload.get("location", {}).get("directory", ""),
        "models": models,
        "usage": totals,
        "availableTokens": sum(m["context"] for m in models if m["available"]),
        "sessionCount": len(sessions.get("data", [])),
        "usedModels": sum(1 for m in models if m["usage"].get("total", 0) > 0),
        "syncSeconds": 300,
    }


HTML = (HERE / "template.html").read_text(encoding=ENCODING)


def content_signature(info):
    """Hash of the payload that ignores the volatile `generated` timestamp."""
    core = {k: v for k, v in info.items() if k != "generated"}
    payload = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def render_html(info):
    safe_json = (
        json.dumps(info, separators=(",", ":"), ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("<!--", "<\\!--")
    )
    return HTML.replace("__DATA__", safe_json).replace("__BUILT_WITH__", BUILT_WITH)


def main():
    payload = fetch_models()
    sessions = fetch_sessions()
    info = normalize(payload, sessions)
    OUT.write_text(render_html(info), encoding=ENCODING)
    print(
        f"Wrote {OUT} with {len(info['models'])} models from {info['version']} "
        f"and {info['usage']['total']:,} tokens of usage across {info['sessionCount']} sessions"
    )


if __name__ == "__main__":
    main()
