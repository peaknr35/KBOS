@echo off
REM Re-import every folder listed under [[knowledge.sync]] in factory\config\settings.toml (new/changed files only; no model cost).
REM Runs nightly via the Windows scheduled task "KBOS nightly sync"; double-click to run it now. Log: data\logs\sync.log
cd /d "%~dp0"
if not exist "data\logs" mkdir "data\logs"
echo ===== %date% %time% >> "data\logs\sync.log"
".venv\Scripts\python.exe" -m kbos sync >> "data\logs\sync.log" 2>&1
