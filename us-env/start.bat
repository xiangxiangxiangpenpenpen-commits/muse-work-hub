@echo off
rem ============================================================
rem us-env GUI launcher.
rem Picks a Python that ships tkinter, then starts the GUI.
rem Run from an Administrator terminal for full functionality
rem (TUN / DNS / timezone changes need admin rights).
rem ============================================================
setlocal
set "HERE=%~dp0"
set "PYEXE="

rem 1) Miniconda / Anaconda (usually ships tkinter)
if exist "%USERPROFILE%\miniconda3\python.exe" set "PYEXE=%USERPROFILE%\miniconda3\python.exe"
if not defined PYEXE if exist "%USERPROFILE%\anaconda3\python.exe" set "PYEXE=%USERPROFILE%\anaconda3\python.exe"

rem 2) py launcher, 3) plain python on PATH - probe for tkinter
if not defined PYEXE (
  py -3 -c "import tkinter" >nul 2>&1 && set "PYEXE=py -3"
)
if not defined PYEXE (
  python -c "import tkinter" >nul 2>&1 && set "PYEXE=python"
)

if not defined PYEXE (
  echo [us-env] No Python with tkinter found.
  echo [us-env] Fix: install Python 3.10+ from python.org with tcl/tk checked,
  echo [us-env] or install Miniconda, then run this launcher again.
  pause
  exit /b 2
)

echo [us-env] Using Python: %PYEXE%
net session >nul 2>&1
if errorlevel 1 (
  echo [us-env] NOTE: NOT running as Administrator. TUN/DNS/timezone changes
  echo [us-env] will fail. Close this window, right-click terminal, run as admin.
)
cd /d "%HERE%"
%PYEXE% -m us_env.main --gui %*
endlocal
