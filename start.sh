#!/usr/bin/env bash
# Turns CraftMind on: Ollama (if needed) and the command page, then opens it. Ctrl+C turns it all off.
# Options: --no-browser, --port N. See scripts/launch.py.
cd "$(dirname "$0")" || exit 1
PY=.venv/bin/python
[[ -x "$PY" ]] || { echo "No .venv here: create it first (see README.md, Setup)"; exit 1; }
exec "$PY" scripts/launch.py "$@"
