$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$testMcp = Join-Path $projectRoot "test-mcp.py"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Falta .venv. Ejecuta .\setup.cmd primero."
}

& $python $testMcp @args
exit $LASTEXITCODE
