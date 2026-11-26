@echo off
REM Double-click to run KBOS. Sets up anything missing, stops an old KBOS if one is running, opens the dashboard.
REM The first run asks a few setup questions (kbos install) before the server starts.
cd /d "%~dp0"
REM kbos.exe is the last thing pip writes: a failed install leaves it out, so the next run installs again.
if exist ".venv\Scripts\kbos.exe" goto run
echo First run: creating the Python environment...
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" 2>nul
if errorlevel 1 goto nopython
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto nopython
".venv\Scripts\python.exe" -m pip install -q -e .
if errorlevel 1 goto pipfailed
if not exist ".venv\Scripts\kbos.exe" goto pipfailed
:run
".venv\Scripts\python.exe" -m kbos up --restart
pause
exit /b
:nopython
echo Python 3.11 or newer is required and must be on PATH: https://www.python.org/downloads/
echo Check what you have with: python --version
pause
exit /b 1
:pipfailed
echo Installing KBOS failed; the error is above. Fix it, then run START.bat again: it retries the install.
pause
exit /b 1
