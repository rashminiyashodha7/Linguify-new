@echo off
title Linguify - stopping
rem Double-click to stop every Linguify service.
cd /d "%~dp0hosting"
powershell -NoProfile -ExecutionPolicy Bypass -File stop_linguify.ps1
echo Linguify has stopped.
ping -n 5 127.0.0.1 >nul
