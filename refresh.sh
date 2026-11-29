#!/usr/bin/env bash
# Regenerate the dashboard from the running OpenCode service.
cd "$(dirname "$0")" || exit 1
python3 build.py
