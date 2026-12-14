@echo off
rem Turns CraftMind on: Ollama (if needed) and the command page, then opens it. Ctrl+C turns it all off.
rem Options: --no-browser, --port N. See scripts\launch.py.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo No .venv here: create it first ^(see README.md, Setup^)
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\launch.py %*
pause
