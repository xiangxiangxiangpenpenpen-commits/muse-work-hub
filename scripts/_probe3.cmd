@echo off
setlocal
if "%~1"=="hidden" goto :run
exit /b 0
:run
set "HUB_DIR=%~dp0..\agent-hub"
set "LOG_DIR=%~dp0..\agent-hub\data\logs"
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
cd /d "%HUB_DIR%"
echo P3 CD=[%CD%] >> "%LOG_DIR%\p3.log"
python -m agenthub.main --status >> "%LOG_DIR%\p3.log" 2>&1
echo P3 RC=%ERRORLEVEL% >> "%LOG_DIR%\p3.log"
