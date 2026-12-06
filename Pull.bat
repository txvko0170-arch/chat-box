@echo off
setlocal EnableExtensions EnableDelayedExpansion
title chat-box - update (git pull)
cd /d "%~dp0"

set "REPO_SLUG=txvko0170-arch/chat-box"
set "REPO_URL=https://github.com/txvko0170-arch/chat-box.git"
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

git rev-parse --is-inside-work-tree >nul 2>nul
if not errorlevel 1 goto :in_repo

set "FOUND="
call :try "%~dp0chat-box"
call :try "%USERPROFILE%\Desktop\chat-box"
call :try "%USERPROFILE%\OneDrive\Desktop\chat-box"
call :try "%USERPROFILE%\Documents\GitHub\chat-box"
call :try "%USERPROFILE%\source\repos\chat-box"

if defined FOUND (
    echo [INFO] Pull.bat is not inside a clone. Switching to:
    echo        "!FOUND!"
    echo.
    cd /d "!FOUND!"
    goto :in_repo
)

echo [ERROR] Pull.bat is not inside a git clone, and no chat-box clone was found.
echo         It is running from: "%~dp0"
echo.
echo         Clone first, then keep Pull.bat inside that folder:
echo             git clone %REPO_URL%
goto :fail

:in_repo
git rev-parse --is-inside-work-tree >nul 2>nul
if errorlevel 1 (
    echo [ERROR] "!CD!" is not a git working tree.
    goto :fail
)
echo [INFO] Repository: !CD!

set "CUR="
for /f "delims=" %%B in ('git rev-parse --abbrev-ref HEAD 2^>nul') do set "CUR=%%B"
if not defined CUR set "CUR=unknown"
echo [INFO] Branch    : !CUR!
if /i "!CUR!"=="HEAD" (
    echo [ERROR] This clone is on a detached HEAD, not on "%BRANCH%".
    echo         Switch to the branch first:  git checkout %BRANCH%
    echo         Nothing was changed.
    goto :fail
)
if /i not "!CUR!"=="%BRANCH%" (
    echo [ERROR] This clone is not on "%BRANCH%". Switch to it first:
    echo             git checkout %BRANCH%
    echo         Nothing was changed.
    goto :fail
)
echo.

set "ORIGIN="
for /f "usebackq delims=" %%R in (`git remote get-url origin 2^>nul`) do set "ORIGIN=%%R"

if not defined ORIGIN (
    echo [INFO] No "origin" remote yet. Adding %REPO_URL%
    git remote add origin "%REPO_URL%"
    if errorlevel 1 (
        echo [ERROR] Could not add origin. Check the .git folder permissions.
        goto :fail
    )
    set "ORIGIN=%REPO_URL%"
    echo.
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
    echo [FAIL] Could not fetch. Check network, credentials or VPN.
    echo        If this is an authenticated repo, run: git fetch origin %BRANCH%
    echo        in a terminal and paste the error to see the real cause.
    goto :fail
)

echo [2/3] Fast-forwarding to origin/%BRANCH% ...
git merge --ff-only origin/%BRANCH%
if errorlevel 1 (
    echo [FAIL] Cannot fast-forward ^(local commits, unrelated history or
    echo        conflicting changes^). Nothing was discarded.
    echo        Inspect with:  git log --oneline --graph --all
    echo        If this folder has no real history, re-clone the repo instead.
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

:try
if defined FOUND goto :eof
if exist "%~1\.git" set "FOUND=%~1"
goto :eof
