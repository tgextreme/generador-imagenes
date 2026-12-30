# Generador local con ComfyUI + Comfy MCP

Instalacion local preparada para Windows y una GPU NVIDIA RTX 5060 Ti.

## Que hay instalado

- ComfyUI `v0.35.2` en `ComfyUI/`.
- PyTorch `2.14.0+cu130` y las dependencias de ComfyUI en `ComfyUI/.venv/`.
- Comfy CLI `1.20.0` y Comfy MCP `0.10.0` en `.venv/`.
- ComfyUI-Manager.
- SDXL Base 1.0 en `ComfyUI/models/checkpoints/`.
- Configuracion MCP local para Codex, Cursor y Claude Code.

`run-comfy-mcp.py` prepara el `PATH` del proceso MCP para que las herramientas de iniciar, reiniciar y detener ComfyUI funcionen tambien cuando el cliente no activa el entorno virtual.

Se mantienen dos entornos virtuales deliberadamente: `.venv` contiene las herramientas de control y `ComfyUI/.venv` contiene el runtime pesado de GPU administrado por Comfy CLI.

## Instalacion desde cero

Si clonas solo los archivos del wrapper (sin `.venv/` ni `ComfyUI/`), ejecuta:

```powershell
.\setup.cmd
```

Eso crea `.venv`, instala Comfy CLI + Comfy MCP, descarga ComfyUI `v0.35.2`, baja SDXL Base 1.0, deja el workspace por defecto apuntando a `ComfyUI/` y registra `comfy-mcp` en Cursor.

Requisitos: Windows, Python 3.11+ en PATH, GPU NVIDIA con drivers CUDA recientes.

**Nota:** `.venv/` y `ComfyUI/` no se versionan. Tras clonar, hay que ejecutar `setup.cmd`. Las rutas MCP se regeneran con `register-cursor-mcp.cmd` (plantilla en `mcp.json.example`).

## Arrancar

Desde PowerShell, en esta carpeta:

```powershell
.\start-comfy.cmd
```

Deja esa terminal abierta y visita <http://127.0.0.1:8188>. Para pasar argumentos adicionales a ComfyUI, anadelos al comando anterior.

Si Codex o el MCP lo arrancaron en segundo plano, puedes detenerlo con:

```powershell
.\stop-comfy.cmd
```

Si lo arrancaste con `start-comfy.cmd`, detenlo con `Ctrl+C` en esa terminal.

## Comprobar la instalacion

```powershell
.\check-setup.cmd
```

La comprobacion confirma PyTorch, CUDA, el nombre de la GPU, el checkpoint y, si el servidor esta arrancado, la API local.

Para probar tambien el protocolo MCP de extremo a extremo, con ComfyUI arrancado:

```powershell
.\test-mcp.cmd
```

Anade `--generate` para ejecutar el workflow de prueba SDXL y crear una imagen en `ComfyUI/output/smoke-test/`.
Anade `--launch` para probar que el MCP puede arrancar ComfyUI en segundo plano.

## Assets 3D

Instala una sola vez los modelos y nodos 3D (varios GB):

```powershell
.\setup-3d.cmd
```

Reinicia ComfyUI y genera un GLB:

```powershell
.\generar-3d.cmd --estado
.\generar-3d.cmd --sujeto "cofre de madera medieval"
.\generar-3d.cmd --modelo 2.0 --sujeto "cofre de madera medieval"
.\generar-3d.cmd -s "robot de carga" -t personaje --semilla 42
.\generar-3d.cmd --imagen .\ref.png --sin-textura
.\generar-3d.cmd --sujeto "cofre de madera medieval" --textura-res 1024
.\generar-3d.cmd --solo-texturas --malla ComfyUI\output\gamedev\3d\final\textured_00001__2020.glb
.\generar-3d.cmd --solo-optimizar --malla ComfyUI\output\gamedev\3d\final\textured_00001__2020.glb
.\generar-3d.cmd --validar-glb --malla ComfyUI\output\gamedev\3d\final\textured_00001__2020_ready.glb
.\generar-3d.cmd --lote lotes\props_miravet.json --dry-run
.\godot-qa.cmd --malla ComfyUI\output\gamedev\3d\final\textured_00001__2020_ready.glb
```

El flujo es: imagen de concepto SDXL, malla Hunyuan3D-2 o 2.1, textura GameAsset-Tex-4B y optimizacion con Blender. El GLB final queda en `ComfyUI/output/gamedev/3d/final/`, junto a `<asset>.qa.json` y la carpeta `<asset>_textures/` (al menos `basecolor.png`). Blender apoya el prop en Y=0, lo centra en XZ y exporta LOD1/LOD2 mas colision box/convex. Por defecto un prop mide 0.8 m. Junto al GLB quedan manifiesto, licencias, previews y, si Godot esta instalado, una QA de importacion. `--altura` fija metros; `--sin-escala` conserva la de Hunyuan; `--solo-optimizar` reprocesa un GLB ya generado. `--lote lotes\props_miravet.json` recorre varios props; `--validar-glb` comprueba la estructura glTF. En el menu (`.\imagen-menu.cmd`) usa la opcion **Asset 3D (GLB)** y elige si quieres textura.

`--modelo 2.0` usa Hunyuan3D-2; `--modelo 2.1` usa Hunyuan3D 2.1; `auto` elige 2.1 si el checkpoint esta instalado. Ambos generan geometria sin textura; GameAsset-Tex-4B pinta un albedo 2K (o 1024 con `--textura-res 1024`). Ese RGB no es un material PBR completo: Blender deja roughness/metallic como escalares. UltraTex (nodos de textura) es GPL-3.0. Hunyuan3D-2 usa licencia comunitaria Tencent (territorio publicado sin la UE). GameAsset-Tex-4B es Apache-2.0. Arquitectura: `docs/ARQUITECTURA_3D.md`.

## Generar imagenes

Presets incluidos:

| Preset | Uso | Salida |
|---|---|---|
| `miravet` | Escena templaria 16:9 | `ComfyUI/output/miravet/` |
| `smoke` | Prueba rapida 512x512 | `ComfyUI/output/smoke-test/` |
| `pixel-sprite` | Sprite pixel art 1024x1024 | `ComfyUI/output/gamedev/pixel-sprite/` |
| `isometric-prop` | Prop isometrico | `ComfyUI/output/gamedev/isometric/` |
| `character-portrait` | Retrato RPG 832x1216 | `ComfyUI/output/gamedev/portrait/` |
| `ui-icon` | Icono UI plano | `ComfyUI/output/gamedev/ui-icon/` |

Presets **Sombras de Miravet** (1307, sigilo, documentos, Ebro):

| Preset | Uso | Salida |
|---|---|---|
| `miravet-environment` | Fondo castillo/paisaje 16:9 | `ComfyUI/output/gamedev/miravet/environment/` |
| `miravet-npc` | Retrato Arnau / NPC | `ComfyUI/output/gamedev/miravet/npc/` |
| `miravet-prop` | Puerta, cofre, objeto | `ComfyUI/output/gamedev/miravet/prop/` |
| `miravet-stealth-ui` | Icono HUD sigilo | `ComfyUI/output/gamedev/miravet/stealth-ui/` |
| `miravet-guard` | Retrato guardia templario | `ComfyUI/output/gamedev/miravet/guard/` |
| `miravet-tortosa` | Puerto fluvial Tortosa 16:9 | `ComfyUI/output/gamedev/miravet/tortosa/` |
| `miravet-logo` | Emblema del juego | `ComfyUI/output/gamedev/miravet/logo/` |

Via `imagen.cmd`: `-e logo -a miravet`, `-a tortosa`, `-a monasterio`, `-e acuarela`

```powershell
.\generate.cmd
.\generate.cmd --preset miravet-npc
.\generate.cmd --preset miravet-environment
.\generate.cmd --preset miravet-prop --prompt "medieval iron chest with parchment documents"
.\generate.cmd --preset smoke
.\generate.cmd --seed 12345
.\generate.cmd --workflow .\workflows\sdxl-miravet-16x9.json
```

Pack completo Sombras de Miravet:

```powershell
.\generate-miravet-pack.cmd
.\generate-miravet-pack.cmd 4242
```

Catalogo de assets: `ASSETS-MIRAVET.md`.

Pack completo via compositor:

```powershell
.\imagen-miravet-pack.cmd
.\imagen-miravet-pack.cmd 4242
```

Las imagenes quedan en `ComfyUI/output/<prefijo>/`.

Regenera configs MCP (Cursor, Claude Code y Codex) tras mover el proyecto:

```powershell
.\register-cursor-mcp.cmd
```

## Usar el MCP desde Cursor

Herramientas utiles del servidor `comfy-mcp`:

- `server_info` — comprueba GPU, workspace y si ComfyUI esta activo
- `run_workflow` — ejecuta un JSON de workflow (como los de `workflows/`)
- `generate_image` — atajo rapido con plantilla SD1.5 integrada (no SDXL)
- `launch_comfyui` / `stop_comfyui` — control del servidor local

Para SDXL usa `run_workflow` o el CLI `generate.cmd`.

Listar presets:

```powershell
.\generate.cmd --list-presets
```

## Tests

Tests unitarios (sin GPU):

```powershell
.\test.cmd
```

Incluye validacion de workflows SDXL, presets y configuracion MCP.

Documentacion para agentes: `AGENTS.md`. Skill del proyecto: `@generador-imagenes-local`.

## Menu interactivo (`imagen-menu.cmd`) — recomendado

Sin memorizar flags: elige opciones con numeros en la consola.

```powershell
.\imagen-menu.cmd
```

Incluye la opcion **Asset 3D (GLB)** para props, personajes, edificios, vehiculos y armas.

El asistente de imagen pregunta paso a paso:

1. Sujeto (texto libre o atajo del pack Miravet)
2. Estilo (`pixel-art`, `retrato`, `miravet`, `acuarela`, `logo`, …)
3. Ambientacion (`miravet`, `tortosa`, `monasterio`, `neutro`)
4. Escena opcional (`sigilo`, `combate`)
5. Forma / resolucion (o automatica)
6. Animo, paleta, semilla (opcionales)

Tambien incluye **Pack completo Miravet** y **Ver catalogo** en el menu principal.
Antes de generar muestra el prompt ensamblado y pide confirmacion.

## Componer imagenes (`imagen.cmd`)

CLI en espanol que ensambla el prompt desde partes (estilo, forma, ambientacion):

```powershell
.\imagen.cmd --list-estilos
.\imagen.cmd --sujeto "goblin archer" --estilo pixel-art --forma cuadrado
.\imagen.cmd -s "Arnau de Rocafort" -e retrato -f retrato --ambientacion miravet --animo "cauteloso"
.\imagen.cmd -s "castillo al atardecer" --estilo cinematico --forma 16:9 --dry-run
```

| Parametro | Alias EN | Ejemplo |
|---|---|---|
| `--sujeto` | `--subject` | `"goblin archer"` |
| `--estilo` | `--style` | `pixel-art`, `retrato`, `miravet`, `isometrico`, `icono-ui`, `cinematico`, `prop`, `acuarela`, `logo` |
| `--forma` | `--form` | `cuadrado`, `retrato`, `panoramico`, `16:9`, `isometrico` |
| `--ambientacion` | `--setting` | `neutro`, `miravet`, `tortosa`, `monasterio` |
| `--escena` | — | `sigilo`, `combate` |
| `--paleta` | — | `"ocres y rojo templario"` |
| `--animo` | `--mood` | `"tenso y sombrio"` |
| `--semilla` | `--seed` | `1307` |
| `--dry-run` | — | muestra prompt sin generar |

La configuracion de Codex esta en `.codex/config.toml`, la de Cursor en `.cursor/mcp.json` y la de Claude Code en `.mcp.json`.

### Cursor

1. Abre esta carpeta como raiz del workspace.
2. Ve a **Settings → MCP** y comprueba que `comfy-mcp` aparece activo.
3. Si no aparece, recarga los servidores MCP o reinicia Cursor.
4. Arranca ComfyUI con `.\start-comfy.cmd` antes de pedir generacion.

Variables de entorno opcionales: `COMFY_API_KEY` (modelos cloud), `COMFYUI_URL` / `COMFYUI_HOST` (ComfyUI remoto), `COMFY_LOCAL_URL` (puerto distinto de `:8188`).

ComfyUI debe estar arrancado para ejecutar workflows. Entonces puedes pedir, por ejemplo:

> Confirma que mi ComfyUI local esta activo y genera con SDXL una ilustracion cinematografica de un caballero templario ante el castillo de Miravet, 16:9.

Las imagenes creadas por ComfyUI se guardan normalmente en `ComfyUI/output/`.

## Solucion de problemas

| Problema | Solucion |
|---|---|
| ComfyUI no responde | `.\start-comfy.cmd` y espera a que cargue en `:8188` |
| MCP no aparece en Cursor | `.\register-cursor-mcp.cmd` y recarga MCP |
| CUDA no detectada | Reinstala drivers NVIDIA; ejecuta `.\setup.cmd` |
| Falta SDXL | `.\setup.cmd` descarga el checkpoint automaticamente |
| OOM / VRAM | Reduce `--width`/`--height` o `--steps` |
| Rutas MCP rotas tras mover carpeta | `.\register-cursor-mcp.cmd` |
