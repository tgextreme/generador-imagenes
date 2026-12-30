@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generar-3d.ps1" %*
exit /b %ERRORLEVEL%
