$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$script = Join-Path $projectRoot "generar_3d.py"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Falta .venv. Ejecuta .\setup.cmd primero."
}

$env:PYTHONUNBUFFERED = "1"
& $python -u $script @args
exit $LASTEXITCODE
