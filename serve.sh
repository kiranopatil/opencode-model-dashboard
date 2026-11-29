#!/usr/bin/env bash
# Manage the live dashboard server: ./serve.sh {start|stop|restart|status}
set -e
cd "$(dirname "$0")" || exit 1

PIDFILE=/tmp/opencode/dashboard.pid
LOGFILE=/tmp/opencode/dashboard.log
mkdir -p /tmp/opencode

running() { [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; }

case "${1:-start}" in
  start)
    if running; then
      echo "Already running (pid $(cat "$PIDFILE"))"
    else
      setsid nohup python3 serve.py >"$LOGFILE" 2>&1 </dev/null &
      echo $! >"$PIDFILE"
      sleep 1
      echo "Started (pid $(cat "$PIDFILE"))"
      grep -o 'http://[^ ]*' "$LOGFILE" | tail -1 || true
    fi
    ;;
  stop)
    if running; then
      kill "$(cat "$PIDFILE")" && rm -f "$PIDFILE"
      echo "Stopped"
    else
      echo "Not running"
      rm -f "$PIDFILE"
    fi
    ;;
  restart)
    "$0" stop
    "$0" start
    ;;
  status)
    if running; then
      echo "Running (pid $(cat "$PIDFILE"))"
      python3 - <<'PY'
import json, urllib.request
try:
    print(json.load(urllib.request.urlopen('http://127.0.0.1:8765/health', timeout=3)))
except Exception as e:
    print('health check failed:', e)
PY
    else
      echo "Not running"
    fi
    ;;
  *) echo "Usage: $0 {start|stop|restart|status}"; exit 2 ;;
esac
