@echo off
rem Start Quidnunc and open it in the browser. Close this window to stop.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\start.ps1" %*
