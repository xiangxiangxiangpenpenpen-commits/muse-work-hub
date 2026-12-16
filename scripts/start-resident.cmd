@echo off
REM ============================================================
REM muse-work-hub resident runner starter (Windows)
REM
REM Purpose:
REM   1. Launch "python -m agenthub.main --poll" minimized in the
REM      background (relaunches itself in a minimized window).
REM   2. Auto-restart the gateway if it crashes (exit code != 0)
REM      with a fixed backoff. A clean exit (code 0, e.g. Ctrl+C)
REM      stops the loop instead of restarting.
REM   3. Append stdout/stderr to agent-hub\data\logs\resident.log
REM      (data/ is gitignored, logs never enter git).
REM
REM Usage:
REM   Double-click this file, or run from cmd:  scripts\start-resident.cmd
REM   Auto-start on boot: use Windows Task Scheduler (steps are
REM   documented in agent-hub\README.md, section "Resident Runner").
REM
REM Stop:
REM   Bring up the minimized "agenthub-resident" window and press
REM   Ctrl+C in it -> gateway exits with code 0 -> script stops too.
REM ============================================================
setlocal

if "%~1"=="hidden" goto :run
start "agenthub-resident" /min cmd /c ""%~f0" hidden"
exit /b 0

:run
set "HUB_DIR=%~dp0..\agent-hub"
set "LOG_DIR=%~dp0..\agent-hub\data\logs"
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
cd /d "%HUB_DIR%"

:loop
echo [%date% %time%] === starting agenthub resident (poll mode) === >> "%LOG_DIR%\resident.log"
python -m agenthub.main --poll >> "%LOG_DIR%\resident.log" 2>&1
set "RC=%ERRORLEVEL%"
if "%RC%"=="0" (
    echo [%date% %time%] clean exit rc=0, stop restart loop >> "%LOG_DIR%\resident.log"
    goto :eof
)
echo [%date% %time%] crashed rc=%RC%, restart in 30s >> "%LOG_DIR%\resident.log"
timeout /t 30 /nobreak >nul
goto :loop
