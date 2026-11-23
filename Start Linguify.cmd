@echo off
title Linguify - starting
rem Double-click to start the whole Linguify system (all services + website) and open it in the browser.
cd /d "%~dp0hosting"
powershell -NoProfile -ExecutionPolicy Bypass -File start_linguify.ps1 -LocalOnly
if errorlevel 1 (
  echo.
  echo Linguify could not start. See the messages above and the logs in "%~dp0hosting\logs".
  pause
  exit /b 1
)
start "" http://127.0.0.1:8080
echo.
echo Linguify is running at http://127.0.0.1:8080
echo You can close this window; Linguify keeps running until you use "Stop Linguify" or restart the PC.
ping -n 9 127.0.0.1 >nul
