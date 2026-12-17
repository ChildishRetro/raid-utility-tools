@echo off
REM Launches the Voracious Void tool using this folder's .venv
setlocal
set "ROOT=%~dp0"
set "PY=%ROOT%.venv\Scripts\python.exe"

if not exist "%PY%" (
    echo Could not find the venv Python at:
    echo   %PY%
    echo Run setup.bat first.
    pause
    exit /b 1
)

start "ds-tool" /D "%ROOT%ds-tool" "%PY%" main.py
