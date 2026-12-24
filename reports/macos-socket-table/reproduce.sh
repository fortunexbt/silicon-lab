#!/bin/sh
# Rebuilds every number from scratch on a Mac: about 10 minutes, no root.
# Start it from Terminal, not from tmux or a Homebrew shell; it stops if an ancestor is ad-hoc signed.
set -eu
cd "$(dirname "$0")"
PY=/usr/bin/python3
"$PY" run.py "${1:-20}"
"$PY" analyze.py
"$PY" bundle.py "${1:-20}"
"$PY" tools.py 10
