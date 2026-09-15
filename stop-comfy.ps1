$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$comfy = Join-Path $projectRoot ".venv\Scripts\comfy.exe"
$workspace = Join-Path $projectRoot "ComfyUI"

if (-not (Test-Path -LiteralPath $comfy)) {
    throw "No se encontro Comfy CLI en $comfy"
}

& $comfy --workspace $workspace --where local stop
exit $LASTEXITCODE
