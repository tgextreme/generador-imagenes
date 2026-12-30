@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Falta .venv. Ejecuta .\setup.cmd primero.
  exit /b 1
)
".venv\Scripts\python.exe" -u godot_qa.py %*
exit /b %ERRORLEVEL%
