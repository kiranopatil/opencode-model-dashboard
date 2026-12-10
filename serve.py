#!/usr/bin/env python3
"""Serve the OpenCode model/usage dashboard and refresh its data every 5 minutes.

Run with --demo to serve the checked-in sample snapshot when OpenCode is not
installed. Demo mode never calls the OpenCode CLI and never writes files.

Endpoints:
  /            dashboard HTML with the latest embedded snapshot
  /api/models  normalized snapshot JSON (the page polls this every 5 minutes)
  /health      {ok, generated, models, usage, availableTokens}
"""

import argparse
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import build

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / "snapshot.json"
DEMO_SNAPSHOT = HERE / "demo" / "snapshot.json"
SYNC_SECONDS = 300

_lock = threading.Lock()
_state = {"html": None, "snapshot": None, "signature": None, "etag": None}


def refresh():
    """Fetch from OpenCode, regenerate HTML, and atomically swap the served state."""
    info = build.normalize(build.fetch_models(), build.fetch_sessions())
    signature = build.content_signature(info)
    etag = '"%s"' % signature[:16]
    html = build.render_html(info)
    with _lock:
        changed = signature != _state["signature"]
    if changed:
        SNAPSHOT.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    with _lock:
        _state["html"] = html
        _state["snapshot"] = info
        _state["signature"] = signature
        _state["etag"] = etag
    print(f"[{info['generated']}] synced {len(info['models'])} models, "
          f"{info['usage']['total']:,} tokens used"
          + ("" if changed else " (unchanged)"), flush=True)
    return info


def load_or_refresh():
    try:
        return refresh()
    except Exception as exc:
        print(f"Startup refresh failed ({exc}); trying cached data", flush=True)
        if not SNAPSHOT.exists():
            raise
        info = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        signature = build.content_signature(info)
        with _lock:
            _state["html"] = build.render_html(info)
            _state["snapshot"] = info
            _state["signature"] = signature
            _state["etag"] = '"%s"' % signature[:16]
        return info


def load_demo():
    """Serve a checked-in sample snapshot without calling the OpenCode CLI."""
    if not DEMO_SNAPSHOT.exists():
        raise SystemExit(f"Demo snapshot not found: {DEMO_SNAPSHOT}")
    info = json.loads(DEMO_SNAPSHOT.read_text(encoding="utf-8"))
    signature = build.content_signature(info)
    with _lock:
        _state["html"] = build.render_html(info)
        _state["snapshot"] = info
        _state["signature"] = signature
        _state["etag"] = '"%s"' % signature[:16]
    print(
        f"[demo] serving {len(info['models'])} sample models from {DEMO_SNAPSHOT.name}",
        flush=True,
    )
    return info


class Handler(BaseHTTPRequestHandler):
    server_version = "OpenCodeDashboard/1.0"

    def _send(self, status, body, content_type, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        if path in ("/", "/index.html"):
            with _lock:
                body = _state["html"].encode("utf-8")
            self._send(200, body, "text/html; charset=utf-8")
        elif path == "/api/models":
            with _lock:
                body = json.dumps(_state["snapshot"], separators=(",", ":")).encode("utf-8")
                etag = _state["etag"]
            if self.headers.get("If-None-Match") == etag:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            self._send(200, body, "application/json; charset=utf-8", {"ETag": etag})
        elif path == "/health":
            with _lock:
                info = _state["snapshot"]
                etag = _state["etag"]
            body = json.dumps(
                {
                    "ok": True,
                    "generated": info["generated"],
                    "models": len(info["models"]),
                    "availableTokens": info.get("availableTokens", 0),
                    "usage": info.get("usage", {}),
                    "etag": etag,
                }
            ).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        else:
            self._send(404, b"Not found", "text/plain; charset=utf-8")

    def log_message(self, fmt, *args):
        print("[http] " + (fmt % args), flush=True)


def sync_loop(stop, interval):
    while not stop.wait(interval):
        try:
            refresh()
        except Exception as exc:
            print(f"[warn] sync failed ({exc}); keeping last good snapshot", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="0.0.0.0", help="bind address (default: all interfaces, for LAN access)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--interval", type=int, default=SYNC_SECONDS, help="sync seconds (default 300)")
    ap.add_argument(
        "--demo",
        action="store_true",
        help="serve demo/snapshot.json only; never calls the OpenCode CLI",
    )
    args = ap.parse_args()

    if args.demo:
        load_demo()
    else:
        load_or_refresh()

    server = None
    for port in range(args.port, args.port + 20):
        try:
            server = ThreadingHTTPServer((args.host, port), Handler)
            args.port = port
            break
        except OSError:
            continue
    if server is None:
        raise SystemExit(f"No free port from {args.port}")

    stop = threading.Event()
    if not args.demo:
        worker = threading.Thread(target=sync_loop, args=(stop, args.interval), daemon=True)
        worker.start()
    urls = [f"http://127.0.0.1:{args.port}/"]
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))  # no packets sent; discovers the LAN interface
            urls.append(f"http://{s.getsockname()[0]}:{args.port}/")
    except OSError:
        pass
    mode = "demo data, no sync" if args.demo else f"sync every {args.interval}s"
    print(f"Dashboard running at {' and '.join(urls)} ({mode})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
