@echo off
REM Launches the Blighted Veil tool using this folder's .venv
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

start "ms-tool" /D "%ROOT%ms-tool" "%PY%" main.py
