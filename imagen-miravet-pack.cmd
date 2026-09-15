@echo off
setlocal EnableDelayedExpansion
set SEED=%1
if "%SEED%"=="" set SEED=1307

set PS=powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0imagen.ps1"
set ERR=0

echo === Pack Miravet via imagen.cmd (seed %SEED%) ===

call :run "-s ""Arnau de Rocafort, young Catalan squire"" -e retrato -f retrato -a miravet --animo ""cauteloso y disciplinado"" --semilla %SEED%"
call :run "-s ""templar guard with white mantle and red cross"" -e retrato -f retrato -a miravet --semilla %SEED%"
call :run "-s ""Miravet castle above the Ebro at golden hour"" -e cinematico -f 16:9 -a miravet --semilla %SEED%"
call :run "-s ""medieval oak castle door with iron studs"" -e prop -a miravet --semilla %SEED%"
call :run "-s ""iron banded chest with sealed documents"" -e prop -a miravet --semilla %SEED%"
call :run "-s ""half-closed eye suspicion meter"" -e icono-ui -a miravet --prefijo gamedev/miravet/stealth-ui --semilla %SEED%"
call :run "-s ""sealed parchment with red wax seal"" -e icono-ui -a miravet --prefijo gamedev/miravet/document --semilla %SEED%"
call :run "-s ""templar red cross with castle silhouette on hill"" -e logo -a miravet --semilla %SEED%"
call :run "-s ""river port at dawn with wooden boats"" -e cinematico -f 16:9 -a tortosa --semilla %SEED%"
call :run "-s ""scriptorium with monks copying manuscripts"" -e acuarela -f panoramico -a monasterio --semilla %SEED%"
call :run "-s ""Arnau hiding in castle corridor"" -e miravet -f 16:9 -a miravet --escena sigilo --semilla %SEED%"
call :run "-s ""templar knight blocking with shield in courtyard"" -e cinematico -f 16:9 -a miravet --escena combate --semilla %SEED%"
call :run "-s ""goblin archer side view"" -e pixel-art -f cuadrado -a miravet --semilla %SEED%"

if %ERR% NEQ 0 (
    echo.
    echo Pack completado con errores.
    exit /b 1
)

echo.
echo Pack completado. Salida en ComfyUI\output\gamedev\miravet\
exit /b 0

:run
echo.
echo --- imagen %~1 ---
%PS% %~1
if errorlevel 1 set ERR=1
goto :eof
