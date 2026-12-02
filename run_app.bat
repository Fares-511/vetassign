@echo off
setlocal
cd /d "%~dp0"

if exist "%~dp0backend\.venv\Scripts\python.exe" (
    set "PY_BIN=%~dp0backend\.venv\Scripts\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
    set "PY_BIN=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
) else (
    set "PY_BIN=python"
)

"%PY_BIN%" "%~dp0run_app.py"
pause
