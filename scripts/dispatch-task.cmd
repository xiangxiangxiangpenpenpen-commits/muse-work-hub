@echo off
REM muse-work-hub desktop dispatch wrapper (ASCII only)
REM Usage:
REM   scripts\dispatch-task.cmd submit "Task title" "C:\path\body.md"
REM   scripts\dispatch-task.cmd status
REM   scripts\dispatch-task.cmd health
REM Submit uses HTTP. Start tools\dispatch_server.py first, or use the CLI
REM submit --direct manually when no background service is desired.
REM This queues work for polling workers; it does not promise immediate execution.
setlocal

set "REPO_ROOT=%~dp0.."
set "DISPATCH_PY=%REPO_ROOT%\tools\dispatch.py"
set "LOG_DIR=%REPO_ROOT%\agent-hub\data\logs"
set "LOG_FILE=%LOG_DIR%\dispatch.log"

if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
if not exist "%DISPATCH_PY%" goto missing_dispatch
if not defined PYTHON_EXE for /f "delims=" %%I in ('where python 2^>nul') do if not defined PYTHON_EXE set "PYTHON_EXE=%%I"
if not defined PYTHON_EXE goto missing_python
if not exist "%PYTHON_EXE%" goto missing_python

if "%~1"=="" goto usage
if /i "%~1"=="submit" goto submit
if /i "%~1"=="status" goto status
if /i "%~1"=="health" goto health
goto usage

:submit
if "%~2"=="" goto usage
if "%~3"=="" goto usage
if not "%~4"=="" goto usage
if not exist "%~f3" goto missing_body
echo [%date% %time%] submit start >> "%LOG_FILE%"
"%PYTHON_EXE%" "%DISPATCH_PY%" submit --assignee doubao --title "%~2" --body-file "%~f3" >> "%LOG_FILE%" 2>&1
set "RC=%ERRORLEVEL%"
echo [%date% %time%] submit exit rc=%RC% >> "%LOG_FILE%"
echo dispatch submit finished rc=%RC%. See "%LOG_FILE%".
endlocal & exit /b %RC%

:status
if not "%~2"=="" goto usage
echo [%date% %time%] status start >> "%LOG_FILE%"
"%PYTHON_EXE%" "%DISPATCH_PY%" status >> "%LOG_FILE%" 2>&1
set "RC=%ERRORLEVEL%"
echo [%date% %time%] status exit rc=%RC% >> "%LOG_FILE%"
echo dispatch status finished rc=%RC%. See "%LOG_FILE%".
endlocal & exit /b %RC%

:health
if not "%~2"=="" goto usage
echo [%date% %time%] health start >> "%LOG_FILE%"
"%PYTHON_EXE%" "%DISPATCH_PY%" health >> "%LOG_FILE%" 2>&1
set "RC=%ERRORLEVEL%"
echo [%date% %time%] health exit rc=%RC% >> "%LOG_FILE%"
echo dispatch health finished rc=%RC%. See "%LOG_FILE%".
endlocal & exit /b %RC%

:missing_body
echo ERROR: body file does not exist: "%~f3"
exit /b 2

:missing_dispatch
echo ERROR: dispatch.py not found: "%DISPATCH_PY%"
exit /b 2

:missing_python
echo ERROR: Python not found. Set PYTHON_EXE to an absolute python.exe path.
exit /b 2

:usage
echo Usage:
echo   scripts\dispatch-task.cmd submit "Task title" "C:\path\body.md"
echo   scripts\dispatch-task.cmd status
echo   scripts\dispatch-task.cmd health
echo Notes: submit needs the HTTP service. Work is queued for polling workers.
exit /b 2
