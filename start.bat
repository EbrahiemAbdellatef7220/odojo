@echo off
rem Odojo launcher for Windows. Double-click this file.
title Odojo
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 pause
