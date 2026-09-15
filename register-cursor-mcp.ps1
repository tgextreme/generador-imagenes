$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Falta .venv. Ejecuta .\setup.cmd primero."
}

& $python (Join-Path $projectRoot "register-cursor-mcp.py")
exit $LASTEXITCODE
