$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$generate = Join-Path $projectRoot "generate.py"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Falta .venv. Ejecuta .\setup.cmd primero."
}

& $python $generate @args
exit $LASTEXITCODE
