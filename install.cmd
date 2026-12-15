@echo off
rem One-click install for Overlook (Windows). Double-click this file.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\install.ps1" %*
pause
