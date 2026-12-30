$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$comfy = Join-Path $projectRoot ".venv\Scripts\comfy.exe"
$comfyPython = Join-Path $projectRoot "ComfyUI\.venv\Scripts\python.exe"
$comfyPip = Join-Path $projectRoot "ComfyUI\.venv\Scripts\pip.exe"
$workspace = Join-Path $projectRoot "ComfyUI"
$nodes = Join-Path $workspace "custom_nodes"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "==> $Message"
}

function Ensure-Download([string]$Url, [string]$RelativePath, [string]$Filename) {
    $dest = Join-Path $workspace (Join-Path $RelativePath $Filename)
    $parent = Split-Path -Parent $dest
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent | Out-Null
    }
    if (Test-Path -LiteralPath $dest) {
        Write-Host "Ya existe: $dest"
        return
    }
    Write-Step "Descargando $Filename"
    & $comfy --workspace $workspace model download --url $Url --relative-path $RelativePath --filename $Filename
    if ($LASTEXITCODE -ne 0) {
        throw "Fallo la descarga de $Filename"
    }
}

if (-not (Test-Path -LiteralPath $comfy)) {
    throw "Falta Comfy CLI. Ejecuta .\setup.cmd primero."
}
if (-not (Test-Path -LiteralPath $comfyPython)) {
    throw "Falta ComfyUI. Ejecuta .\setup.cmd primero."
}

Write-Step "Clonando nodos de textura 3D"
$ultra = Join-Path $nodes "ComfyUI-UltraTex"
$gameasset = Join-Path $nodes "GameAsset-Tex-4B"
if (-not (Test-Path -LiteralPath $ultra)) {
    git clone --depth 1 https://github.com/Mstafa-awad/UltraTex-ComfyUI-nodes $ultra
    if ($LASTEXITCODE -ne 0) { throw "No se pudo clonar UltraTex." }
}
if (-not (Test-Path -LiteralPath $gameasset)) {
    git clone --depth 1 https://github.com/studie-tech/GameAsset-Tex-4B $gameasset
    if ($LASTEXITCODE -ne 0) { throw "No se pudo clonar GameAsset-Tex-4B." }
}

Write-Step "Instalando compatibilidad UltraTex para ComfyUI 0.35.2"
$compatSrc = Join-Path $projectRoot "comfy_nodes\zz_generador_3d_compat"
$compatDst = Join-Path $nodes "zz_generador_3d_compat"
if (-not (Test-Path -LiteralPath $compatSrc)) {
    throw "Falta $compatSrc"
}
New-Item -ItemType Directory -Force -Path $compatDst | Out-Null
Copy-Item -LiteralPath (Join-Path $compatSrc "__init__.py") -Destination (Join-Path $compatDst "__init__.py") -Force

Write-Step "Instalando dependencias Python de UltraTex en ComfyUI/.venv"
& $comfyPip install -r (Join-Path $ultra "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "No se pudieron instalar las dependencias de UltraTex."
}

Write-Step "Instalando Triton para Windows (PyTorch 2.14 -> triton-windows 3.8)"
& $comfyPip install -U "triton-windows<3.9"
if ($LASTEXITCODE -ne 0) {
    throw "No se pudo instalar triton-windows. GameAsset-Tex-4B lo necesita."
}

Ensure-Download `
    "https://huggingface.co/Comfy-Org/hunyuan3D_2.0_repackaged/resolve/main/split_files/hunyuan3d-dit-v2_fp16.safetensors" `
    "models/checkpoints" `
    "hunyuan3d-dit-v2_fp16.safetensors"

Ensure-Download `
    "https://huggingface.co/Comfy-Org/Hunyuan-3D-2.1/resolve/main/hunyuan_3d_v2.1.safetensors" `
    "models/checkpoints" `
    "hunyuan_3d_v2.1.safetensors"

Ensure-Download `
    "https://huggingface.co/Comfy-Org/Flux-2-Klein-4B/resolve/main/split_files/diffusion_models/flux-2-klein-base-4b.safetensors" `
    "models/diffusion_models" `
    "flux-2-klein-base-4b.safetensors"

Ensure-Download `
    "https://huggingface.co/Comfy-Org/Flux-2-Klein-4B/resolve/main/split_files/vae/flux2-vae.safetensors" `
    "models/vae" `
    "flux2-vae.safetensors"

Ensure-Download `
    "https://huggingface.co/GameAsset-dev/GameAsset-Tex-4B/resolve/main/comfyui/gameasset_tex_4b_lora_comfy.safetensors" `
    "models/loras" `
    "gameasset_tex_4b_lora_comfy.safetensors"

Ensure-Download `
    "https://huggingface.co/GameAsset-dev/GameAsset-Tex-4B/resolve/main/vae/gameasset_tex_4b_decoder.pt" `
    "models/ultratex" `
    "gameasset_tex_4b_decoder.pt"

Ensure-Download `
    "https://huggingface.co/GameAsset-dev/GameAsset-Tex-4B/resolve/main/comfyui/empty_pos_4b.pt" `
    "models/ultratex" `
    "empty_pos_4b.pt"

Write-Host ""
Write-Host "Instalacion 3D completada."
Write-Host "Reinicia ComfyUI para cargar los nodos nuevos: .\stop-comfy.cmd ; .\start-comfy.cmd"
Write-Host "Estado: .\generar-3d.cmd --estado"
Write-Host "Prueba:  .\generar-3d.cmd --sujeto `"cofre de madera medieval`""
Write-Host "Malla:   .\generar-3d.cmd --modelo 2.0 --sujeto `"cofre de madera medieval`""
Write-Host "Nota: UltraTex se distribuye bajo GPL-3.0; GameAsset-Tex-4B usa pesos Apache-2.0."
Write-Host "Nota: Hunyuan3D-2 usa licencia comunitaria Tencent; revisa restricciones de territorio y uso."
