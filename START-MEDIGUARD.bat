@echo off
rem Starts MediGuard on this computer without Docker. Double-click this file.
rem The first start installs everything. It stores its data in %USERPROFILE%\.mediguard\local
title MediGuard
cd /d "%~dp0"

where node >nul 2>nul || (
  echo Node.js 22 or newer is missing. Install it from https://nodejs.org and start this file again.
  goto failed
)
rem Windows has a "python" that only opens the Store, so this also tests that it runs.
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul || (
  echo Python 3.11 or newer is missing. Install it from https://www.python.org/downloads/
  echo Tick "Add python.exe to PATH" during the installation, then start this file again.
  goto failed
)

call npm run --silent start:local
if not errorlevel 1 exit /b 0

:failed
echo.
pause
exit /b 1
