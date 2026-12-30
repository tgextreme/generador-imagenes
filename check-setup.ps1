$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$comfyPython = Join-Path $projectRoot "ComfyUI\.venv\Scripts\python.exe"
$mcpPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
$comfyMcp = Join-Path $projectRoot ".venv\Scripts\comfy-mcp.exe"
$comfyBin = Join-Path $projectRoot ".venv\Scripts\comfy.exe"
$model = Join-Path $projectRoot "ComfyUI\models\checkpoints\sd_xl_base_1.0.safetensors"

if (-not (Test-Path -LiteralPath $mcpPython)) {
    throw "Falta el entorno MCP: $mcpPython. Ejecuta .\setup.cmd"
}
if (-not (Test-Path -LiteralPath $comfyPython)) {
    throw "Falta el entorno de ComfyUI: $comfyPython. Ejecuta .\setup.cmd"
}
if (-not (Test-Path -LiteralPath $comfyMcp)) {
    throw "Falta Comfy MCP: $comfyMcp. Ejecuta .\setup.cmd"
}
if (-not (Test-Path -LiteralPath $comfyBin)) {
    throw "Falta Comfy CLI: $comfyBin. Ejecuta .\setup.cmd"
}
if (-not (Test-Path -LiteralPath $model)) {
    throw "Falta el modelo SDXL: $model"
}

$pythonCheck = "import torch; print('PyTorch:', torch.__version__); print('CUDA disponible:', torch.cuda.is_available()); gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'ninguna'; print('GPU:', gpu); assert torch.cuda.is_available(), 'PyTorch no detecta CUDA'"
& $comfyPython -c $pythonCheck
if ($LASTEXITCODE -ne 0) {
    throw "La comprobacion CUDA fallo."
}


$modelInfo = Get-Item -LiteralPath $model
Write-Host ("Modelo: {0} ({1:N2} GB)" -f $modelInfo.Name, ($modelInfo.Length / 1GB))
Write-Host "Comfy MCP: $comfyMcp"

$mcpCheck = "import comfy_mcp; print('Comfy MCP importado:', comfy_mcp.__version__)"
& $mcpPython -c $mcpCheck
if ($LASTEXITCODE -ne 0) {
    throw "Comfy MCP no se puede importar en .venv."
}

$workflows = @(
    "workflows\sdxl-template.json",
    "workflows\sdxl-smoke-test.json",
    "workflows\sdxl-miravet-16x9.json"
)
foreach ($workflow in $workflows) {
    $path = Join-Path $projectRoot $workflow
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Falta workflow: $path"
    }
}
Write-Host "Workflows SDXL: OK"

$hy3d = Join-Path $projectRoot "workflows\hy3d-v21-api.json"
$hy3d20 = Join-Path $projectRoot "workflows\hy3d-v20-api.json"
if (-not (Test-Path -LiteralPath $hy3d)) {
    throw "Falta workflow 3D: $hy3d"
}
if (-not (Test-Path -LiteralPath $hy3d20)) {
    throw "Falta workflow 3D: $hy3d20"
}
Write-Host "Workflow Hunyuan3D: OK"
& $mcpPython (Join-Path $projectRoot "generar_3d.py") --estado

Write-Host "Probando handshake MCP..."
& $mcpPython (Join-Path $projectRoot "test-mcp.py")
if ($LASTEXITCODE -ne 0) {
    throw "El handshake MCP fallo."
}

try {
    $server = Invoke-RestMethod -Uri "http://127.0.0.1:8188/system_stats" -TimeoutSec 2
    Write-Host "ComfyUI responde en http://127.0.0.1:8188"
}
catch {
    Write-Host "ComfyUI esta instalado pero no esta arrancado. Ejecuta .\start-comfy.cmd"
}
