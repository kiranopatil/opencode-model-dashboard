#!/usr/bin/env bash
# Linux/macOS wrapper. Windows users: use serve.bat (or `python run.py ...`).
set -e
cd "$(dirname "$0")" || exit 1
if [ $# -eq 0 ]; then set -- start; fi
exec python3 run.py "$@"
