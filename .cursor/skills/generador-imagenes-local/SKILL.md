---
name: generador-imagenes-local
description: >-
  Generador local de imagenes SDXL con ComfyUI y comfy-mcp en Windows. Usar al
  generar assets, sprites, retratos, props isometricos, escenas o comprobar
  ComfyUI/MCP en el proyecto generador-imagenes. Invocar con @generador-imagenes-local
  o @generador-imagenes-mcp. Copia global: ~/.cursor/skills/generador-imagenes-local/
---
# Generador local ComfyUI + MCP

## Cuando usar este skill

Proyecto en `generador-imagenes`: wrapper Windows con ComfyUI v0.35.2, SDXL Base 1.0 y MCP `comfy-mcp`.

**Agente global:** `~/.cursor/agents/generador-imagenes-mcp.md`  
**Skill global:** `~/.cursor/skills/generador-imagenes-local/SKILL.md`  
**MCP:** registrado en `~/.cursor/mcp.json` (junto a `ollama-local`).

## Pre-vuelo obligatorio

1. Comprobar ComfyUI: MCP `server_info` o `http://127.0.0.1:8188/system_stats`
2. Si no responde: `.\start-comfy.cmd` o MCP `launch_comfyui`
3. Tras mover carpeta: `.\register-cursor-mcp.cmd`

## Generar SDXL

**Menu interactivo (sin flags):**

```powershell
.\imagen-menu.cmd
```

**Componer prompt (recomendado):**

```powershell
.\imagen.cmd --list-estilos
.\imagen.cmd -s "goblin archer" -e pixel-art -f cuadrado -a miravet
.\imagen.cmd -s "Arnau de Rocafort" -e retrato -f retrato -a miravet --animo "cauteloso"
.\imagen.cmd -s "castillo" -e cinematico -f 16:9 --dry-run
.\imagen.cmd -s "Arnau en corredor" -e miravet -f 16:9 -a miravet --escena sigilo
.\imagen.cmd -s "caballero bloqueando" -e cinematico -a miravet --escena combate
.\imagen-miravet-pack.cmd
```

**Presets fijos (`generate.cmd`):**

**Desde MCP (Cursor):**

1. `server_info` — confirmar GPU y ComfyUI activo
2. `run_workflow` — pasar ruta absoluta a JSON en `workflows/` o `.generated/`
3. **No** usar `generate_image` para SDXL (es SD1.5)

Salida: `ComfyUI/output/<prefijo>/`

## Assets 3D

```powershell
.\setup-3d.cmd
.\generar-3d.cmd --estado
.\generar-3d.cmd --sujeto "cofre de madera medieval"
.\generar-3d.cmd --modelo 2.0 --sujeto "cofre de madera medieval"
.\generar-3d.cmd --sujeto "cofre de madera medieval" --textura-res 1024
.\generar-3d.cmd --solo-texturas --malla ComfyUI\output\gamedev\3d\final\asset.glb
.\generar-3d.cmd --solo-optimizar --malla ComfyUI\output\gamedev\3d\final\asset.glb
.\generar-3d.cmd --validar-glb --malla ComfyUI\output\gamedev\3d\final\asset.glb
.\generar-3d.cmd --lote lotes\props_miravet.json --dry-run
.\godot-qa.cmd --malla ComfyUI\output\gamedev\3d\final\asset.glb
.\imagen-menu.cmd
```

Salida GLB: `ComfyUI/output/gamedev/3d/final/`. Junto al GLB: `<asset>.qa.json`, `<asset>.manifest.json`, `<asset>.licenses.md`, `<asset>_textures/basecolor.png`, `<asset>_preview/`, LOD1/LOD2 y colision box/convex. GameAsset-Tex-4B pinta albedo (1024/2048); no es PBR completo. Blender apoya el prop en Y=0 y centra XZ. Un prop mide 0.8 m por defecto. Si se pidio textura, el CLI falla cuando faltan materiales o imagen embebida. `--lote` genera varios props desde JSON. `--validar-glb` comprueba la estructura glTF. Tras instalar nodos 3D, reinicia ComfyUI. Ver `docs/ARQUITECTURA_3D.md`.

## Presets gamedev

| Preset | Resolucion | Uso |
|--------|------------|-----|
| `pixel-sprite` | 1024x1024 | Sprites (downscale en Aseprite) |
| `isometric-prop` | 1024x1024 | Props isometricos |
| `character-portrait` | 832x1216 | Retratos dialogo RPG |
| `ui-icon` | 1024x1024 | Iconos inventario |
| `miravet` | 1344x768 | Escena cinematografica 16:9 |
| `miravet-environment` | 1344x768 | Fondo castillo sin personajes |
| `miravet-npc` | 832x1216 | Arnau / NPC dialogo |
| `miravet-prop` | 1024x1024 | Puerta, cofre, objeto |
| `miravet-stealth-ui` | 1024x1024 | Icono ojo/sospecha HUD |
| `smoke` | 512x512 | Prueba rapida |

Escenas en `imagen.cmd` (`--escena`): `sigilo`, `combate` — capa extra de prompt y carpeta `stealth/` o `combate/`.

## Dos venvs

- `.venv` — Comfy CLI + MCP + scripts
- `ComfyUI/.venv` — PyTorch CUDA (no tocar pip aqui desde scripts MCP)

## Validacion

```powershell
.\check-setup.cmd
.\test.cmd
.\test-mcp.cmd
```

## OOM / errores

- Reducir `--width`, `--height`, `--steps`
- Ver logs: MCP `get_logs`
- MCP roto: `.\register-cursor-mcp.cmd` y recargar en Cursor

## Referencia

Ver `AGENTS.md` y `README.md` en la raiz del proyecto.
