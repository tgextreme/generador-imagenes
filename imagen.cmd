@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0imagen.ps1" %*
exit /b %ERRORLEVEL%
