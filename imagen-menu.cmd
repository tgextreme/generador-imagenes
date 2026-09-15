@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0imagen-menu.ps1" %*
exit /b %ERRORLEVEL%
