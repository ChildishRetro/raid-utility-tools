@echo off
REM One-time setup: creates .venv in this folder and installs the tools' requirements
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"

where git >nul 2>nul
if errorlevel 1 (
    echo Git is not installed. Install it from git-scm.com and run setup.bat again.
    pause
    exit /b 1
)

if exist "%PY%" (
    echo .venv already exists. Updating packages...
) else (
    echo Creating .venv...
    for %%P in ("py -3.12" "py -3.13" "python3.12" "python3.13") do if not exist "%PY%" %%~P -m venv .venv
    if not exist "%PY%" (
        echo Could not create the venv. Install Python 3.12 or 3.13 from python.org and try again.
        pause
        exit /b 1
    )
)

"%PY%" -m pip install --upgrade pip

REM wizsprinter pins Deimos' wizwalker, which conflicts with ours, so it is installed with --no-deps
findstr /v /i "wizsprinter" "ms-tool\requirements.txt" > "%TEMP%\lrt-requirements.txt"
"%PY%" -m pip install -r "%TEMP%\lrt-requirements.txt"
if errorlevel 1 goto FAILED

"%PY%" -m pip install --force-reinstall --no-deps "git+https://github.com/ChildishRetro/WizWalker@main"
if errorlevel 1 goto FAILED

for /f "usebackq delims=" %%L in (`findstr /i "wizsprinter" "ms-tool\requirements.txt"`) do (
    "%PY%" -m pip install --no-deps "%%L"
    if errorlevel 1 goto FAILED
)

echo.
echo Setup complete. Start a tool with one of the run-*.bat files.
pause
exit /b 0

:FAILED
echo Installing requirements failed. Check the errors above.
pause
exit /b 1
