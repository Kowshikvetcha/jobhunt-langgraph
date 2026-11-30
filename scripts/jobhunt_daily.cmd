@echo off
rem The daily run for Windows Task Scheduler (M9, ADR-039).
rem `uv run jobhunt schedule` shows the one command that installs it.
rem The project's own Python (.venv), UTF-8 output, one log per day in state\logs;
rem the task's "Last Result" is 1 when the run had problems (see state\run_status.json).
setlocal
set PYTHONUTF8=1
cd /d "%~dp0.."
if not exist "state\logs" mkdir "state\logs"
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set D=%%d
".venv\Scripts\jobhunt.exe" run >> "state\logs\run_%D%.log" 2>&1
exit /b %ERRORLEVEL%
