@echo off
REM update.bat — lives in the repo ROOT (same folder as .git)
REM Waits for the main app to exit, asks for confirmation, pulls latest, relaunches
REM Usage: update.bat <PID> <folder-to-relaunch> <script-to-run>

setlocal
set PID=%1
set RELAUNCH_DIR=%2
set RELAUNCH_SCRIPT=%3

echo Waiting for app (PID %PID%) to close...

:WAIT
tasklist /FI "PID eq %PID%" 2>NUL | find "%PID%" >NUL
if not errorlevel 1 (
    timeout /t 1 /nobreak >nul
    goto WAIT
)

echo.
echo App closed.
choice /M "Pull latest changes from git now"
if errorlevel 2 (
    echo Update cancelled. Relaunching without updating...
    goto RELAUNCH
)

REM %~dp0 = folder this .bat lives in = repo root
cd /d "%~dp0"

git pull

if errorlevel 1 (
    echo git pull failed - check your git install / network / local changes.
    pause
)

set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo Updating packages...
findstr /v /i "wizsprinter" "%~dp0..\ms-tool\requirements.txt" > "%TEMP%\lrt-requirements.txt"
if errorlevel 1 (
    echo Could not read the requirements file.
    del "%TEMP%\lrt-requirements.txt"
    pause
    goto RELAUNCH
)
"%PY%" -m pip install -r "%TEMP%\lrt-requirements.txt"
if errorlevel 1 (
    echo Package update failed. Check the errors above.
    del "%TEMP%\lrt-requirements.txt"
    pause
    goto RELAUNCH
)
del "%TEMP%\lrt-requirements.txt"

echo Updating wizwalker...
"%PY%" -m pip install --force-reinstall --no-deps "git+https://github.com/ChildishRetro/WizWalker@main"
if errorlevel 1 (
    echo wizwalker update failed. Check the errors above.
    pause
    goto RELAUNCH
)

echo wizwalker is up to date.

:RELAUNCH
set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
echo Relaunching...
cd /d "%~2"
start "" "%PY%" "%~3"

exit
