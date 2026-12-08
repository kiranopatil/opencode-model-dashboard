#!/usr/bin/env bash
# One-shot rebuild. Windows users: use refresh.bat (or `python build.py`).
cd "$(dirname "$0")" || exit 1
exec python3 run.py refresh
