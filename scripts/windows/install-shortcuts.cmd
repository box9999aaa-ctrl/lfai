@echo off
rem Double-click: creates the LFAI shortcuts on the desktop.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-shortcuts.ps1"
echo.
pause
