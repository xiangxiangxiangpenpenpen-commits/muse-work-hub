@echo off
rem ============================================================
rem us-env admin launcher.
rem One-click USA env changes DNS / TUN / timezone / firewall,
rem so it MUST run as Administrator. This launcher self-elevates
rem via a UAC prompt, then starts the normal GUI launcher.
rem ============================================================
setlocal

net session >nul 2>&1
if not errorlevel 1 goto :ADMIN_OK

echo [us-env] Not an administrator. Requesting elevation via UAC...
echo [us-env] Please click "Yes" on the Windows prompt.
set "SELFPATH=%~f0"
powershell -NoProfile -WindowStyle Hidden -Command "Start-Process -FilePath '%SELFPATH%' -Verb RunAs -WindowStyle Hidden"
if errorlevel 1 (
  echo [us-env] Elevation failed or was cancelled.
  pause
)
exit /b 0

:ADMIN_OK
echo [us-env] Administrator: OK. Starting GUI...
cd /d "%~dp0"
if exist "%USERPROFILE%\miniconda3\pythonw.exe" (
  start "" "%USERPROFILE%\miniconda3\pythonw.exe" -m us_env.main --gui %*
  exit /b 0
)
call "%~dp0start.bat"
endlocal
