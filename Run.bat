@echo off
setlocal EnableExtensions EnableDelayedExpansion
title chat-box - run bot
cd /d "%~dp0"

echo ==================================================
echo   chat-box - start bot
echo ==================================================
echo.

set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

if not defined PY (
    echo [1/4] First run: creating virtual environment .venv ...
    py -3 -m venv .venv >nul 2>nul
    if not exist ".venv\Scripts\python.exe" python -m venv .venv >nul 2>nul
    if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
)

if not defined PY (
    echo [ERROR] Python 3 was not found.
    echo         Install it from https://www.python.org/downloads/windows/
    echo         and enable "Add python.exe to PATH" during setup.
    goto :fail
)

if not exist ".env" (
    if exist ".env.example" (
        copy /y ".env.example" ".env" >nul
        echo [SETUP] Created .env from .env.example.
    )
    echo [ACTION] Fill BOT_TOKEN in .env ^(token from @BotFather^), then run Run.bat again.
    echo.
    start "" notepad ".env"
    goto :fail
)

"!PY!" -c "import re,sys;d=open('.env',encoding='utf-8-sig').read();m=re.search(r'(?m)^BOT_TOKEN=(.*)$',d);sys.exit(0 if m and m.group(1).strip() else 1)" >nul 2>nul
if errorlevel 1 (
    echo [ACTION] BOT_TOKEN in .env is empty.
    echo          Put your token from @BotFather after BOT_TOKEN= , then run again.
    echo.
    start "" notepad ".env"
    goto :fail
)

echo [2/4] Checking Python dependencies ...
"!PY!" -c "import aiogram, dotenv, aiosqlite, aiohttp_socks" >nul 2>nul
if errorlevel 1 (
    echo [3/4] Installing requirements ^(needs internet, first run only^) ...
    "!PY!" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] pip install failed. See the output above.
        goto :fail
    )
) else (
    echo [3/4] Dependencies OK.
)

echo [4/4] Starting bot ... ^(press Ctrl+C to stop^)
echo.
"!PY!" bot.py
set "RC=!errorlevel!"
echo.
echo Bot exited with code !RC!.
if not "!RC!"=="0" (
    echo A non-zero code usually means an invalid BOT_TOKEN, no internet access,
    echo or Telegram being filtered ^(set PROXY_URL in .env in that case^).
)
pause
exit /b !RC!

:fail
echo.
echo [STOP] Bot was not started.
pause
exit /b 1
