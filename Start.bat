@echo off
rem Double-click to start. Installs Python and the required packages on first run if needed.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\bootstrap.ps1" %*
if errorlevel 1 pause
