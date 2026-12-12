@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 goto fail
echo Setup complete. Run start.bat to open CampusStay.
exit /b 0
:fail
echo Setup failed. Check that Python 3.11 or newer and an internet connection are available.
pause
exit /b 1
