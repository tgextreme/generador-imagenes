$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
$venvPip = Join-Path $projectRoot ".venv\Scripts\pip.exe"
$comfy = Join-Path $projectRoot ".venv\Scripts\comfy.exe"
$workspace = Join-Path $projectRoot "ComfyUI"
$model = Join-Path $projectRoot "ComfyUI\models\checkpoints\sd_xl_base_1.0.safetensors"
$sdxlUrl = "https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "==> $Message"
}

Write-Step "Proyecto: $projectRoot"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python no esta en PATH. Instala Python 3.11+ y vuelve a ejecutar setup."
}

$pythonVersion = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ([version]$pythonVersion -lt [version]"3.11") {
    throw "Se requiere Python 3.11 o superior. Detectado: $pythonVersion"
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Step "Creando entorno virtual .venv"
    python -m venv (Join-Path $projectRoot ".venv")
}

Write-Step "Instalando Comfy CLI y Comfy MCP"
& $venvPip install --upgrade pip
& $venvPip install -r (Join-Path $projectRoot "requirements-mcp.txt")

if (-not (Test-Path -LiteralPath (Join-Path $workspace "main.py"))) {
    Write-Step "Instalando ComfyUI v0.35.2 (puede tardar varios minutos)"
    & $comfy --workspace $workspace install --version v0.35.2 --nvidia --skip-prompt
    if ($LASTEXITCODE -ne 0) {
        throw "La instalacion de ComfyUI fallo."
    }
}
else {
    Write-Host "ComfyUI ya existe en $workspace"
}

if (-not (Test-Path -LiteralPath $model)) {
    Write-Step "Descargando SDXL Base 1.0 (~6.5 GB)"
    & $comfy --workspace $workspace model download `
        --url $sdxlUrl `
        --relative-path "models/checkpoints" `
        --filename "sd_xl_base_1.0.safetensors"
    if ($LASTEXITCODE -ne 0) {
        throw "La descarga del modelo SDXL fallo."
    }
}
else {
    Write-Host "Modelo SDXL ya existe: $model"
}

Write-Step "Configurando workspace por defecto de Comfy CLI"
& $comfy set-default $workspace

Write-Step "Comprobando instalacion"
& (Join-Path $projectRoot "check-setup.ps1")

Write-Step "Registrando comfy-mcp en Cursor"
& $venvPython (Join-Path $projectRoot "register-cursor-mcp.py")
if ($LASTEXITCODE -ne 0) {
    throw "No se pudo registrar comfy-mcp en Cursor."
}

Write-Host ""
Write-Host "Instalacion completada."
Write-Host "Siguiente paso: .\start-comfy.cmd"
Write-Host "Prueba MCP: .\test-mcp.cmd --generate"
Write-Host "Generar: .\generate.cmd --preset miravet"
