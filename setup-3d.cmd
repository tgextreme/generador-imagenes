@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup-3d.ps1"
exit /b %ERRORLEVEL%
