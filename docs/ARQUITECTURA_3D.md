# Arquitectura 3D real de generador-imagenes

Este documento traduce la especificación [`Arquitectura_Generador_Assets_IA_Local.md`](Arquitectura_Generador_Assets_IA_Local.md) al pipeline que **ya funciona** en este repositorio. No instala Stable Fast 3D, TripoSR ni TRELLIS, y no convierte el wrapper en una app FastAPI/SQLite.

Hardware de referencia: RTX 5060 Ti 16 GB, Windows 11. ComfyUI fijado en `v0.35.2`.

## Flujo real

```text
texto / imagen
    → concepto SDXL (generate.py / generar_3d.py)
    → malla Hunyuan3D-2 (--modelo 2.0) o Hunyuan3D 2.1 (--modelo 2.1 / auto)
    → remesh/decimate Blender (~12000 caras)
    → textura GameAsset-Tex-4B + UltraTex (albedo 1024 o 2048)
    → Blender conserva UV, materiales e imágenes embebidas
    → Blender quita el disco de suelo, centra XY y apoya la base en Y=0
    → GLB final + LOD1/LOD2 + colision box/convex
    → previews + manifiesto + QA de importacion Godot
```

Salida: `ComfyUI/output/gamedev/3d/final/`.

| Fase | Spec ChatGPT | Este proyecto |
|---|---|---|
| Concepto 2D | ComfyUI + SDXL | Igual, SDXL Base 1.0 |
| Imagen → malla | Stable Fast 3D / TripoSR | Hunyuan3D-2 y 2.1 (ya validados en esta GPU) |
| Textura | SF3D trae UV+textura; PBR completo más adelante | GameAsset-Tex-4B pinta **albedo/basecolor** |
| Postproceso | Blender normaliza y QA | `blender/optimize_game_asset.py` + `glb_inspect.py` |
| Orquestación | FastAPI, SQLite, cola, UI | CLI `generar-3d.cmd` y menú `imagen-menu.cmd` |
| Godot | Proyecto QA e import headless | `godot_qa/` + `.\godot-qa.cmd` |
| Lotes | Diez props con cola | CLI `--lote` secuencial, informe y reanudacion |

## Texturas 3D

La sección 10 de la spec distingue albedo y mapas PBR. Aquí:

- GameAsset-Tex-4B genera un atlas **basecolor/albedo** (por defecto 2048). El LoRA instalado es de albedo; no hay adaptador MR de GameAsset, asi que el baker deja `mr_setup`/`mr_views` desconectados.
- El GLB final debe llevar materiales, UVs e imagen PNG embebida.
- Blender, en el paso `keep` (después de texturizar), empaqueta imágenes, marca el albedo como sRGB y deja `roughness=0.7` y `metallic=0.0` si no hay mapas enlazados.
- El postproceso de juego quita islas finas pegadas al suelo (el anillo residual de Hunyuan), centra el prop en XZ, pone la base en Y=0 (glTF) y escribe una colisión de caja en el QA. Por defecto escala a la altura del tipo (`prop` 0.8 m). `--altura` la sustituye; `--sin-escala` conserva la escala de Hunyuan.
- Tras el LOD0 se exportan LOD1, LOD2, `collision_box` y `collision_convex`.
- Un RGB de IA **no** es un material PBR completo: puede llevar luces horneadas. No se inventan normales ni roughness a partir de la luminancia.

Tras el GLB final se escriben:

```text
ComfyUI/output/gamedev/3d/final/<asset>.glb
ComfyUI/output/gamedev/3d/final/<asset>.qa.json
ComfyUI/output/gamedev/3d/final/<asset>.manifest.json
ComfyUI/output/gamedev/3d/final/<asset>.licenses.md
ComfyUI/output/gamedev/3d/final/<asset>_textures/basecolor.png
ComfyUI/output/gamedev/3d/final/<asset>_preview/front.png
ComfyUI/output/gamedev/3d/final/<asset>_preview/rear.png
ComfyUI/output/gamedev/3d/final/<asset>_preview/side.png
ComfyUI/output/gamedev/3d/final/<asset>_preview/perspective.png
ComfyUI/output/gamedev/3d/final/<asset>_lod1.glb
ComfyUI/output/gamedev/3d/final/<asset>_lod2.glb
ComfyUI/output/gamedev/3d/final/<asset>_collision_box.glb
ComfyUI/output/gamedev/3d/final/<asset>_collision_convex.glb
```

El JSON de QA incluye materiales, texturas embebidas, UVs, resolución, triángulos, caja envolvente, semilla, backend de malla y de textura.

### CLI

```powershell
.\generar-3d.cmd --sujeto "cofre de madera medieval"
.\generar-3d.cmd --sujeto "cofre de madera medieval" --textura-res 1024
.\generar-3d.cmd --imagen ref.png --sin-textura
.\generar-3d.cmd --solo-texturas --malla ComfyUI\output\gamedev\3d\final\textured_00001__2020.glb
.\generar-3d.cmd --solo-optimizar --malla ComfyUI\output\gamedev\3d\final\textured_00001__2020.glb
.\generar-3d.cmd --sujeto "cofre de madera medieval" --altura 0.8
.\generar-3d.cmd --aprobar --malla ComfyUI\output\gamedev\3d\final\textured_00001__2020_ready.glb
.\generar-3d.cmd --validar-glb --malla ComfyUI\output\gamedev\3d\final\textured_00001__2020_ready.glb
.\generar-3d.cmd --lote lotes\props_miravet.json --dry-run
.\generar-3d.cmd --lote lotes\props_miravet.json --reanudar
.\godot-qa.cmd --malla ComfyUI\output\gamedev\3d\final\textured_00001__2020_ready.glb
```

- `--sin-textura`: malla permitida sin mapas.
- `--textura-res 1024|2048`: parchea atlas, resolución de normales y baker. Por defecto 2048.
- `--solo-texturas`: extrae mapas de un GLB existente; no regenera la malla.
- `--solo-optimizar`: reprocesa un GLB con Blender (limpieza de suelo, pivote, QA) sin GPU.
- `--altura`: altura objetivo en metros. El GLB queda con la base en Y=0.
- `--sin-escala`: no aplica la altura por tipo.
- `--sin-preview`: omite los renders de revision.
- `--sin-godot`: omite la importacion de QA en Godot.
- `--aprobar` / `--rechazar`: cierra la revision humana en el manifiesto.
- `--validar-glb`: comprueba cabecera, buffers, accessors, POSITION, indices, UV e imagenes embebidas.
- `--lote`: genera varios assets desde un JSON. `--reanudar` salta items ok; `--parar-si-falla` detiene el lote. Informe: `ComfyUI/output/gamedev/3d/lote_report.json`.

Si se pidió textura y el GLB final no tiene materiales o textura embebida, el proceso falla. El resumen de consola muestra el estado de UV, materiales y mapas.

## QA (secciones 14 y 15, recortado)

Controles automáticos actuales:

1. Cabecera GLB (`glTF` v2, tamaño coherente) y estructura glTF: buffers, accessors, POSITION FLOAT, indices en rango, UV e imagenes embebidas.
2. Geometría presente.
3. Si hay textura: materiales, imagen embebida y UV.
4. Recuento de triángulos y dimensiones.
5. Pivote de juego: base en Y=0 y centrado en XZ.
6. Colisión de caja derivada de la caja envolvente.
7. Presupuesto de triángulos (`--caras`).
8. Manifiesto reproducible (`asset_id` derivado del SHA-256, semilla, backends).
9. Previews frontal, trasera, lateral y perspectiva para revisión humana.
10. LOD1/LOD2 y mallas de colision box/convex.
11. Importacion headless en Godot 4.
12. Sidecar JSON con procedencia mínima.

Sigue haciendo falta revisión humana: silueta, partes flotantes, luces horneadas en el albedo, escala en el motor e importación en Godot. Un GLB que abre no es automáticamente game-ready.

## Licencias (aviso, sin bloquear el uso local ya pedido)

| Componente | Licencia / nota |
|---|---|
| Hunyuan3D-2 / 2.1 | Licencia comunitaria Tencent; el territorio publicado **excluye la Unión Europea**. El código en GitHub no equivale a permiso de distribución. |
| GameAsset-Tex-4B | Apache-2.0 (código/pesos según su ficha). |
| UltraTex | GPL-3.0. |
| SDXL Base 1.0 | CreativeML Open RAIL++-M. |

Uso local de generación: el usuario ya pidió Hunyuan. Redistribuir pesos, nodos o assets empaquetados exige revisar esas condiciones. `license_review` en el QA queda en `pending`.

## Fuera de este MVP

- App AssetForge (FastAPI, SQLite, worker, UI Three.js).
- Sustituir Hunyuan por Stable Fast 3D, TripoSR o TRELLIS.
- Mapas PBR completos (normal, roughness, metallic, AO, height) generados por IA.
- Atlas 2D y sprites con alfa de producción.
- Personajes con rig, deformación y animación.

## Qué sí se incorporó de la spec

- Separación concepto → malla → textura → Blender → GLB.
- Informe de triángulos, dimensiones, materiales, UV y revisión requerida.
- Manifiesto/QA junto al asset, con semilla y backends.
- Distinción honesta albedo vs PBR, con escalares de rugosidad/metalicidad.
- Validación GLB preliminar sin trimesh (cabecera + JSON glTF).
- Normalización de props estáticos: centro XZ, base en el suelo, altura opcional y colisión de caja.
- Manifiesto, nota de licencias y previews de revisión junto al GLB.
- LOD1/LOD2, colisionadores box/convex, altura por tipo y QA headless en Godot 4.
- Aprobación o rechazo humano en el manifiesto.
- Lote CLI secuencial con informe y reanudacion.
- Validacion glTF mas estricta del GLB final.
- Avisos de licencia territorial y de UltraTex.
