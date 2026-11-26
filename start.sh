#!/usr/bin/env sh
# Run KBOS (macOS/Linux): sets up anything missing, stops an old KBOS if running, opens the dashboard.
# The first run asks a few setup questions (kbos install) before the server starts.
cd "$(dirname "$0")" || exit 1
# .venv/bin/kbos is the last thing pip writes: a failed install leaves it out, so the next run installs again.
if [ ! -x .venv/bin/kbos ]; then
  echo "First run: creating the Python environment..."
  if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    echo "Python 3.11 or newer is required (check: python3 --version): https://www.python.org/downloads/"
    exit 1
  fi
  if [ ! -x .venv/bin/python ] && ! python3 -m venv .venv; then
    echo "Could not create .venv (on Debian/Ubuntu: install the python3-venv package)."
    exit 1
  fi
  if ! .venv/bin/python -m pip install -q -e . || [ ! -x .venv/bin/kbos ]; then
    echo "Installing KBOS failed; the error is above. Fix it, then run ./start.sh again: it retries the install."
    exit 1
  fi
fi
exec .venv/bin/python -m kbos up --restart
