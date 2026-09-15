@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-comfy.ps1" %*
exit /b %ERRORLEVEL%

