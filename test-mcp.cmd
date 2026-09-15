@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0test-mcp.ps1" %*
exit /b %ERRORLEVEL%
