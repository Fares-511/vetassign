@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"

echo ================================================================
echo   VetAssign - First-Time Automatic Setup (Windows)
echo ================================================================
echo.

REM ---------------------------------------------------------------
REM 1. Locate Python 3.11+
REM ---------------------------------------------------------------
set "PY_BIN="
where python >nul 2>&1
if %errorlevel%==0 (
    for /f "delims=" %%i in ('where python') do (
        echo %%i | findstr /i "WindowsApps" >nul
        if errorlevel 1 (
            if not defined PY_BIN set "PY_BIN=%%i"
        )
    )
)
if not defined PY_BIN (
    for %%p in (
        "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
        "C:\Python312\python.exe"
        "C:\Python311\python.exe"
    ) do (
        if exist %%~p if not defined PY_BIN set "PY_BIN=%%~p"
    )
)

if not defined PY_BIN (
    echo [ERROR] Python 3.11 or newer was not found on this computer.
    echo.
    echo Please install Python from: https://www.python.org/downloads/
    echo IMPORTANT: Check "Add python.exe to PATH" during installation.
    echo Then run setup.bat again.
    echo.
    pause
    exit /b 1
)
echo [OK] Found Python: "!PY_BIN!"

REM ---------------------------------------------------------------
REM 2. Locate Node.js & npm.cmd
REM ---------------------------------------------------------------
set "NPM_BIN="
where npm.cmd >nul 2>&1
if %errorlevel%==0 (
    for /f "delims=" %%i in ('where npm.cmd') do (
        if not defined NPM_BIN set "NPM_BIN=%%i"
    )
)
if not defined NPM_BIN (
    if exist "C:\Program Files\nodejs\npm.cmd" (
        set "NPM_BIN=C:\Program Files\nodejs\npm.cmd"
        set "PATH=C:\Program Files\nodejs;!PATH!"
    )
)
if not defined NPM_BIN (
    if exist "D:\Node.js\npm.cmd" (
        set "NPM_BIN=D:\Node.js\npm.cmd"
        set "PATH=D:\Node.js;!PATH!"
    )
)
if not defined NPM_BIN (
    if exist "C:\Program Files (x86)\nodejs\npm.cmd" (
        set "NPM_BIN=C:\Program Files (x86)\nodejs\npm.cmd"
        set "PATH=C:\Program Files (x86)\nodejs;!PATH!"
    )
)

if not defined NPM_BIN goto :missing_node
echo [OK] Found npm   : "!NPM_BIN!"
echo.
goto :step_backend

:missing_node
echo [ERROR] Node.js (npm) was not found on this computer.
echo.
echo Please install Node.js LTS from: https://nodejs.org/
echo Then run setup.bat again.
echo.
pause
exit /b 1

:step_backend

REM ---------------------------------------------------------------
REM 3. Create Backend Virtual Environment & Install Python Packages
REM ---------------------------------------------------------------
echo [1/3] Setting up Backend Python environment...
if not exist "%~dp0backend\.venv\Scripts\python.exe" (
    "!PY_BIN!" -m venv "%~dp0backend\.venv"
    if errorlevel 1 (
        echo [ERROR] Failed to create Python virtual environment.
        pause
        exit /b 1
    )
) else (
    echo       Existing backend\.venv detected. Updating packages...
)

"%~dp0backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 (
    echo [WARN] pip upgrade skipped; continuing package install...
)

"%~dp0backend\.venv\Scripts\python.exe" -m pip install -r "%~dp0backend\requirements.txt"
if errorlevel 1 (
    echo [ERROR] Failed to install backend Python requirements.
    pause
    exit /b 1
)
echo [OK] Backend dependencies installed.
echo.

REM ---------------------------------------------------------------
REM 4. Install Frontend Node Packages
REM ---------------------------------------------------------------
echo [2/3] Installing Frontend packages (React + Vite + Three.js)...
pushd "%~dp0frontend"
call "!NPM_BIN!" install
set "NPM_RC=%errorlevel%"
popd
if not "%NPM_RC%"=="0" (
    echo [ERROR] Failed to install frontend npm packages.
    pause
    exit /b 1
)
echo [OK] Frontend dependencies installed.
echo.

REM ---------------------------------------------------------------
REM 5. Prepare backend\.env Configuration File
REM ---------------------------------------------------------------
echo [3/3] Checking backend\.env configuration...
if exist "%~dp0backend\.env" goto :env_exists
copy /Y "%~dp0backend\.env.example" "%~dp0backend\.env" >nul
echo [OK] Created backend\.env from backend\.env.example.
echo.
echo IMPORTANT: Add at least one free API key in backend\.env:
echo   - Groq Key  : https://console.groq.com/keys  (GROQ_API_KEY=...)
echo   - Gemini Key: https://aistudio.google.com/apikey (GEMINI_API_KEY=...)
echo.
set /p "OPEN_ENV=Open backend\.env in Notepad now? (Y/N): "
if /i "!OPEN_ENV!"=="Y" start "" notepad "%~dp0backend\.env"
goto :setup_done

:env_exists
echo [OK] Existing backend\.env found (preserved).

:setup_done

echo.
echo ================================================================
echo   Setup Complete!
echo   To start VetAssign anytime, double-click: run_app.bat
echo ================================================================
echo.
pause
exit /b 0
