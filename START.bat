@echo off
REM Double-click to run KBOS. Sets up anything missing, stops an old KBOS if one is running, opens the dashboard.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First run: creating the Python environment...
  python -m venv .venv || (echo Python 3.11+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
  ".venv\Scripts\python.exe" -m pip install -q -e .
)
".venv\Scripts\python.exe" -m kbos up --restart
pause
