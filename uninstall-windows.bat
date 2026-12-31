@echo off
rem Removes everything Odojo installed. Asks before deleting anything.
title Odojo uninstall
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" --uninstall
echo.
pause
