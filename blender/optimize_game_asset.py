"""Optimiza un GLB para juego: origen, escala, decimate y exportacion GLB."""

from __future__ import annotations

import sys
from pathlib import Path


def _argv_after_dash() -> list[str]:
    if "--" not in sys.argv:
        raise SystemExit("Uso: blender --background --python optimize_game_asset.py -- in.glb out.glb [caras]")
    return sys.argv[sys.argv.index("--") + 1 :]


def main() -> None:
    import bpy

    args = _argv_after_dash()
    if len(args) < 2:
        raise SystemExit("Faltan rutas de entrada y salida.")
    source = Path(args[0])
    dest = Path(args[1])
    target_faces = int(args[2]) if len(args) > 2 else 12000

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes:
        raise SystemExit(f"No hay mallas en {source}")

    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        face_count = len(obj.data.polygons)
        if face_count > target_faces > 0:
            modifier = obj.modifiers.new(name="GameDecimate", type="DECIMATE")
            modifier.ratio = max(target_faces / face_count, 0.05)
            bpy.ops.object.modifier_apply(modifier=modifier.name)

        bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
        obj.location = (0.0, 0.0, 0.0)

    dest.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(dest),
        export_format="GLB",
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )
    print(f"GLB optimizado: {dest}")


if __name__ == "__main__":
    main()
