$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$comfy = Join-Path $projectRoot ".venv\Scripts\comfy.exe"
$workspace = Join-Path $projectRoot "ComfyUI"

if (-not (Test-Path -LiteralPath $comfy)) {
    throw "No se encontro Comfy CLI en $comfy"
}

Write-Host "Iniciando ComfyUI en http://127.0.0.1:8188"
& $comfy --workspace $workspace --where local launch @args
exit $LASTEXITCODE

