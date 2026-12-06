@echo off
setlocal EnableExtensions EnableDelayedExpansion
title chat-box - update (git pull)
cd /d "%~dp0"

set "REPO_SLUG=txvko0170-arch/chat-box"
set "BRANCH=main"

echo ==================================================
echo   chat-box - pull %BRANCH% from %REPO_SLUG%
echo ==================================================
echo.

where git >nul 2>nul
if errorlevel 1 (
    echo [ERROR] git was not found in PATH.
    echo         Install Git for Windows: https://git-scm.com/download/win
    goto :fail
)

if not exist ".git" (
    echo [ERROR] This folder is not a git clone.
    echo         Keep Pull.bat inside the chat-box folder you cloned.
    goto :fail
)

set "ORIGIN="
for /f "usebackq delims=" %%R in (`git remote get-url origin 2^>nul`) do set "ORIGIN=%%R"

if not defined ORIGIN (
    echo [ERROR] This clone has no "origin" remote.
    echo         Expected: %REPO_SLUG%
    goto :fail
)

echo !ORIGIN! | findstr /i /c:"%REPO_SLUG%" >nul
if errorlevel 1 (
    echo [ERROR] origin points somewhere else:
    echo         !ORIGIN!
    echo         Expected it to contain: %REPO_SLUG%
    echo         Nothing was changed.
    goto :fail
)

set "DIRTY=0"
for /f "delims=" %%S in ('git status --porcelain') do set "DIRTY=1"
if "!DIRTY!"=="1" (
    echo [WARN] Tracked files have local changes:
    echo.
    git status --short
    echo.
    echo        Continuing, but git will refuse any update that would overwrite them.
    echo        .env and data\bot.db are git-ignored and are never touched.
    echo.
)

echo [1/3] Fetching from GitHub ...
git fetch origin %BRANCH%
if errorlevel 1 (
    echo [FAIL] Could not reach GitHub. Check network, credentials or VPN.
    goto :fail
)

echo [2/3] Fast-forwarding to origin/%BRANCH% ...
git merge --ff-only origin/%BRANCH%
if errorlevel 1 (
    echo [FAIL] Cannot fast-forward ^(local commits or conflicting changes^).
    echo        Nothing was discarded. Inspect with:
    echo            git log --oneline --graph --all
    goto :fail
)

echo [3/3] Refreshing Python dependencies ...
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
    if errorlevel 1 echo [WARN] pip install failed. The bot may still run if nothing changed.
) else (
    echo [INFO] No .venv in this folder, skipping. Run.bat creates it on first start.
)

echo.
echo Current commit:
git log --oneline -1
echo.
echo [OK] Update finished.
pause
exit /b 0

:fail
echo.
echo [STOP] Update did not complete.
pause
exit /b 1
