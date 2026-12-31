@echo off
rem Headless test: installs and verifies Odoo versions, then writes devkit-report.txt here.
rem Optional argument: versions joined with +, for example  test-windows.bat 18.0+19.0
title Odojo test
cd /d "%~dp0"
set VERSIONS=%1
if "%VERSIONS%"=="" set VERSIONS=17.0+18.0+19.0+20.0
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" --install %VERSIONS% --exercise --report-dir "%~dp0."
echo.
echo Finished. The result is in devkit-report.txt in this folder.
pause
