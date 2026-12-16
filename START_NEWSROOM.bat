@echo off
title REDACTED newsroom
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% --version >nul 2>nul || (echo Python is not installed. Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH". & pause & exit /b 1)
if not exist .env copy .env.example .env >nul
if not exist .venv\Scripts\python.exe (echo Setting up, this takes a few minutes the first time... & %PY% -m venv .venv || (pause & exit /b 1))
.venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt || (echo Setup could not finish. Check the internet connection and the free space on this drive. & pause & exit /b 1)
:again
.venv\Scripts\python.exe -m newsroom.start
echo.
echo The newsroom stopped. Starting it again in 15 seconds. Close this window to stop it for good.
timeout /t 15
goto again
