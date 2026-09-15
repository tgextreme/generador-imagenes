@echo off
setlocal
set SEED=%1
if "%SEED%"=="" set SEED=1307

echo Generando pack Sombras de Miravet (seed %SEED%)...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generate.ps1" --preset miravet-environment --seed %SEED%
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generate.ps1" --preset miravet-npc --seed %SEED%
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generate.ps1" --preset miravet-prop --seed %SEED%
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generate.ps1" --preset miravet-stealth-ui --seed %SEED%
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generate.ps1" --preset miravet-guard --seed %SEED%
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generate.ps1" --preset miravet-tortosa --seed %SEED%
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generate.ps1" --preset miravet-logo --seed %SEED%
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generate.ps1" --preset ui-icon --seed %SEED% --prefix gamedev/miravet/document --prompt "flat game UI icon of a sealed medieval parchment scroll with red wax seal, Templar archive document, bold readable silhouette, limited earth-tone palette, soft dark circle background, inventory icon, no text, no letters"
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0generate.ps1" --preset miravet
if errorlevel 1 exit /b 1

echo.
echo Pack generado en ComfyUI\output\gamedev\miravet\ y ComfyUI\output\miravet\
exit /b 0
