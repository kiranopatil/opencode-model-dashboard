#!/usr/bin/env python3
"""Cross-platform manager for the OpenCode model dashboard.

Works on Linux, macOS, and Windows with only the Python standard library.

Usage:
    python run.py start [--port 8765] [--interval 300]
    python run.py stop
    python run.py restart
    python run.py status
    python run.py refresh          # one-shot rebuild of dashboard.html
    python run.py serve            # run the server in the foreground
    python run.py demo             # serve sample data without OpenCode (foreground)
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNTIME = Path(tempfile.gettempdir()) / "opencode-dashboard"
PIDFILE = RUNTIME / "dashboard.pid"
LOGFILE = RUNTIME / "dashboard.log"
DEFAULT_PORT = 8765
DEMO_PORT = 8766
DEFAULT_INTERVAL = 300
HEALTH_SPAN = 20


def read_pid():
    try:
        return int(PIDFILE.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def alive(pid):
    if pid is None:
        return False
    if os.name == "nt":
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return str(pid) in out.stdout
        except (OSError, subprocess.SubprocessError):
            return False
    try:
        os.kill(pid, 0)  # signal 0 only checks existence on POSIX
        return True
    except OSError:
        return False


def start(port, interval, host, foreground=False, demo=False):
    pid = read_pid()
    if not foreground and alive(pid):
        print(f"Already running (pid {pid})")
        return 0

    RUNTIME.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        str(HERE / "serve.py"),
        "--host", host,
        "--port", str(port),
        "--interval", str(interval),
    ]
    if demo:
        cmd.append("--demo")

    if foreground:
        os.execv(sys.executable, cmd)

    log = open(LOGFILE, "ab")
    kwargs = dict(
        stdout=log,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        cwd=str(HERE),
        close_fds=(os.name != "nt"),
    )
    if os.name == "nt":
        kwargs["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        )
    else:
        kwargs["start_new_session"] = True

    proc = subprocess.Popen(cmd, **kwargs)
    log.close()
    PIDFILE.write_text(str(proc.pid), encoding="utf-8")
    time.sleep(1.2)

    if not alive(proc.pid):
        print(f"Failed to start; see {LOGFILE}")
        return 1

    print(f"Started (pid {proc.pid})")
    print(f"Dashboard: http://127.0.0.1:{port}/")
    print(f"Log: {LOGFILE}")
    return 0


def stop():
    pid = read_pid()
    if not alive(pid):
        print("Not running")
        PIDFILE.unlink(missing_ok=True)
        return 0

    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            text=True,
        )
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass

    for _ in range(50):
        if not alive(pid):
            break
        time.sleep(0.1)

    PIDFILE.unlink(missing_ok=True)
    print("Stopped")
    return 0


def status(port):
    pid = read_pid()
    if not alive(pid):
        print("Not running")
        return 1
    print(f"Running (pid {pid})")
    for candidate in range(port, port + HEALTH_SPAN):
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{candidate}/health", timeout=2
            ) as response:
                print(json.dumps(json.load(response), indent=2))
                return 0
        except Exception:
            continue
    print("Health check failed (the server may still be starting)")
    return 0


def refresh():
    return subprocess.call([sys.executable, str(HERE / "build.py")], cwd=str(HERE))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "action",
        nargs="?",
        default="start",
        choices=["start", "stop", "restart", "status", "refresh", "serve", "demo"],
    )
    ap.add_argument("--host", default="0.0.0.0", help="bind address (default: all interfaces)")
    ap.add_argument(
        "--port",
        type=int,
        default=None,
        help=f"port (default: {DEFAULT_PORT}; demo: {DEMO_PORT})",
    )
    ap.add_argument("--interval", type=int, default=DEFAULT_INTERVAL, help="sync seconds (default 300)")
    args = ap.parse_args()

    port = args.port if args.port is not None else (
        DEMO_PORT if args.action == "demo" else DEFAULT_PORT
    )

    if args.action == "start":
        return start(port, args.interval, args.host)
    if args.action == "serve":
        return start(port, args.interval, args.host, foreground=True)
    if args.action == "demo":
        return start(port, args.interval, args.host, foreground=True, demo=True)
    if args.action == "stop":
        return stop()
    if args.action == "restart":
        stop()
        return start(port, args.interval, args.host)
    if args.action == "status":
        return status(port)
    return refresh()


if __name__ == "__main__":
    raise SystemExit(main())
