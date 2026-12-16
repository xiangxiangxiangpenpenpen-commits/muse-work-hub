@echo off
setlocal
echo P2 dp0=[%~dp0]
set "HUB_DIR=%~dp0..\agent-hub"
set "LOG_DIR=%~dp0..\agent-hub\data\logs"
echo P2 HUB_DIR=[%HUB_DIR%]
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
echo P2 mkdir_rc=%ERRORLEVEL%
cd /d "%HUB_DIR%"
echo P2 cd_rc=%ERRORLEVEL%
echo P2 CD=[%CD%]
python -c "import sys; print('P2 path0=' + str(sys.path[0]))"
python -c "import agenthub; print('P2 import OK')"
echo P2 import_rc=%ERRORLEVEL%
