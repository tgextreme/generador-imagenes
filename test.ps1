$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$pip = Join-Path $projectRoot ".venv\Scripts\pip.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Falta .venv. Ejecuta .\setup.cmd primero."
}

& $pip install -q -r (Join-Path $projectRoot "requirements-dev.txt")
& $python -m pytest (Join-Path $projectRoot "tests") -q
exit $LASTEXITCODE
