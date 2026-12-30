# AGENTS.md — generador-imagenes

## Propósito

Wrapper Windows para generar imágenes **locales** con **ComfyUI** + **comfy-mcp**. Un solo modelo: **SDXL Base 1.0** (`sd_xl_base_1.0.safetensors`). GPU NVIDIA. Servidor en `http://127.0.0.1:8188`.

## Entornos virtuales

| Ruta | Contenido |
|------|-----------|
| `.venv/` | Comfy CLI, Comfy MCP, scripts del wrapper |
| `ComfyUI/.venv/` | PyTorch CUDA, runtime ComfyUI (gestionado por Comfy CLI) |

No mezclar dependencias entre venvs. Tras clonar: `.\setup.cmd`.

## Scripts clave

| Script | Función |
|--------|---------|
| `setup.cmd` | Crea `.venv`, instala ComfyUI v0.35.2, descarga SDXL, registra MCP |
| `start-comfy.cmd` | Arranca ComfyUI (terminal abierta, `:8188`) |
| `generate.cmd` | Genera vía MCP stdio con presets SDXL |
| `imagen.cmd` | Compositor CLI en español (estilo, forma, ambientación, escena) |
| `imagen-menu.cmd` | **Menú interactivo** — elige opciones sin escribir flags |
| `imagen-miravet-pack.cmd` | Pack completo Miravet via `imagen.cmd` |
| `setup-3d.cmd` | Descarga Hunyuan3D-2, Hunyuan3D 2.1, FLUX.2 Klein 4B y GameAsset-Tex-4B |
| `generar-3d.cmd` | Genera un asset 3D GLB (concepto SDXL + malla + textura) |
| `godot-qa.cmd` | Importa un GLB en el proyecto QA de Godot 4 |
| `test.cmd` | Tests unitarios (pytest, sin GPU) |
| `register-cursor-mcp.cmd` | Regenera configs MCP tras mover el proyecto |

Auxiliares: `check-setup.cmd`, `test-mcp.cmd` (e2e MCP), `stop-comfy.cmd`.

## Presets SDXL

| Preset | Tipo | Salida |
|--------|------|--------|
| `miravet` | Workflow fijo 16:9 | `ComfyUI/output/miravet/` |
| `miravet-environment` | Plantilla paisaje Miravet | `ComfyUI/output/gamedev/miravet/environment/` |
| `miravet-npc` | Retrato Arnau / guardia | `ComfyUI/output/gamedev/miravet/npc/` |
| `miravet-prop` | Puerta, cofre, objeto | `ComfyUI/output/gamedev/miravet/prop/` |
| `miravet-stealth-ui` | Icono HUD sigilo | `ComfyUI/output/gamedev/miravet/stealth-ui/` |
| `smoke` | Prueba 512×512 | `ComfyUI/output/smoke-test/` |
| `pixel-sprite` | Plantilla gamedev | `ComfyUI/output/gamedev/pixel-sprite/` |
| `isometric-prop` | Plantilla gamedev | `ComfyUI/output/gamedev/isometric/` |
| `character-portrait` | Plantilla gamedev | `ComfyUI/output/gamedev/portrait/` |
| `ui-icon` | Plantilla gamedev | `ComfyUI/output/gamedev/ui-icon/` |

```powershell
.\generate.cmd --list-presets
.\generate.cmd --preset smoke
.\generate.cmd --preset character-portrait --prompt "..."
```

Workflows en `workflows/sdxl-*.json`. Plantilla base: `workflows/sdxl-template.json`.

## Assets 3D

Hunyuan3D-2 y Hunyuan3D 2.1 (nativos en ComfyUI) generan la malla. GameAsset-Tex-4B aplica albedo 2K (o 1024). Blender exporta GLB conservando UV, materiales e imagenes embebidas. Por defecto se usa 2.1 si esta instalado.

```powershell
.\setup-3d.cmd
.\generar-3d.cmd --estado
.\generar-3d.cmd --sujeto "cofre de madera medieval"
.\generar-3d.cmd --modelo 2.0 --sujeto "cofre de madera medieval"
.\generar-3d.cmd --imagen ComfyUI\output\gamedev\3d\concepto\foo.png --sin-textura
.\generar-3d.cmd --sujeto "cofre de madera medieval" --textura-res 1024
.\generar-3d.cmd --solo-texturas --malla ComfyUI\output\gamedev\3d\final\asset.glb
.\generar-3d.cmd --solo-optimizar --malla ComfyUI\output\gamedev\3d\final\asset.glb
.\generar-3d.cmd --sujeto "cofre de madera medieval" --altura 0.8
.\generar-3d.cmd --validar-glb --malla ComfyUI\output\gamedev\3d\final\asset.glb
.\generar-3d.cmd --lote lotes\props_miravet.json --dry-run
.\godot-qa.cmd --malla ComfyUI\output\gamedev\3d\final\asset.glb
```

Salida final: `ComfyUI/output/gamedev/3d/final/` con sidecar `<asset>.qa.json` y mapas en `<asset>_textures/`. El albedo de IA no es PBR completo. Blender deja el prop centrado en XZ y apoyado en Y=0, y exporta LOD1/LOD2 y colision box/convex. Por defecto un prop mide 0.8 m. QA: materiales, textura embebida, UV, resolucion, triangulos, dimensiones, colision, manifiesto, previews, estructura glTF e importacion Godot. `--lote` genera varios props desde JSON. Tras `setup-3d.cmd`, reinicia ComfyUI para cargar los nodos nuevos. Arquitectura: `docs/ARQUITECTURA_3D.md`.

## Carpeta de salida

Todas las imágenes: **`ComfyUI/output/<prefijo>/`**. Los GLB 3D: **`ComfyUI/output/gamedev/3d/`**.

## MCP (servidor `comfy-mcp`)

Herramientas principales:

- **`server_info`** — GPU, workspace, estado de ComfyUI. Llamar primero.
- **`run_workflow`** — Ejecuta JSON de `workflows/`. **Única vía MCP para SDXL.**

No usar `generate_image` para SDXL (usa plantilla SD1.5). Control servidor: `launch_comfyui`, `stop_comfyui`.

ComfyUI debe estar activo antes de generar (salvo `launch_comfyui`).

## CLI vs MCP

| CLI (`generate.cmd`) | MCP |
|----------------------|-----|
| Presets y flags reproducibles | Exploración desde Cursor |
| Scripts y CI | `server_info`, arrancar/parar ComfyUI |
| | `run_workflow` con JSON custom |

Regla: **SDXL siempre** vía `generate.cmd` o `run_workflow`.

## Convenciones

1. Workspace raíz = esta carpeta.
2. Tras mover el repo: `.\register-cursor-mcp.cmd`.
3. OOM: reducir `--width`, `--height` o `--steps`.
4. Cambios de workflow: validar con `.\test.cmd`.
5. No versionar `.venv/`, `ComfyUI/`, ni `ComfyUI/output/`.
