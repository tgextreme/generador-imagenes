@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0register-cursor-mcp.ps1"
exit /b %ERRORLEVEL%
