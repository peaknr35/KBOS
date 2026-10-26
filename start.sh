#!/usr/bin/env sh
# Run KBOS (macOS/Linux): sets up anything missing, stops an old KBOS if running, opens the dashboard.
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  echo "First run: creating the Python environment..."
  python3 -m venv .venv && .venv/bin/python -m pip install -q -e .
fi
exec .venv/bin/python -m kbos up --restart
