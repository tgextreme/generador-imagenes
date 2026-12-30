"""Renders de revision: frontal, trasera, lateral y perspectiva con luz neutra."""

from __future__ import annotations

import sys
from pathlib import Path

VIEWS = ("front", "rear", "side", "perspective")


def _argv_after_dash() -> list[str]:
    if "--" not in sys.argv:
        raise SystemExit(
            "Uso: blender --background --python preview_game_asset.py -- in.glb out_dir [lado_px]"
        )
    return sys.argv[sys.argv.index("--") + 1 :]


def _mesh_objects():
    import bpy

    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def _world_bounds(meshes):
    from mathutils import Vector

    points = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    if not points:
        return None
    xs = [p.x for p in points]
    ys = [p.y for p in points]
    zs = [p.z for p in points]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _set_engine(scene) -> None:
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        try:
            scene.render.engine = engine
            return
        except TypeError:
            continue
    raise SystemExit("Blender no tiene un motor de render usable para el preview.")


def _look_at(camera, location, target) -> None:
    camera.location = location
    direction = target - location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def main() -> None:
    import bpy
    from mathutils import Vector

    args = _argv_after_dash()
    if len(args) < 2:
        raise SystemExit("Faltan el GLB y la carpeta de preview.")
    source = Path(args[0])
    dest_dir = Path(args[1])
    size = int(args[2]) if len(args) > 2 else 768
    dest_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    meshes = _mesh_objects()
    if not meshes:
        raise SystemExit(f"No hay mallas en {source}")
    bounds = _world_bounds(meshes)
    if bounds is None:
        raise SystemExit("No se pudo medir el asset para el preview.")
    (xmin, ymin, zmin), (xmax, ymax, zmax) = bounds
    center = Vector(((xmin + xmax) / 2.0, (ymin + ymax) / 2.0, (zmin + zmax) / 2.0))
    extent = max(xmax - xmin, ymax - ymin, zmax - zmin, 0.2)
    distance = extent * 2.4

    scene = bpy.context.scene
    _set_engine(scene)
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(dest_dir / "preview")

    world = bpy.data.worlds.new("preview_world")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background is not None:
        background.inputs[0].default_value = (0.82, 0.82, 0.84, 1.0)
        background.inputs[1].default_value = 1.0

    sun_data = bpy.data.lights.new("preview_sun", "SUN")
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("preview_sun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (0.7, 0.15, 0.5)

    fill_data = bpy.data.lights.new("preview_fill", "SUN")
    fill_data.energy = 1.1
    fill = bpy.data.objects.new("preview_fill", fill_data)
    scene.collection.objects.link(fill)
    fill.rotation_euler = (0.9, -0.4, -2.2)

    cam_data = bpy.data.cameras.new("preview_cam")
    cam_data.lens = 50
    camera = bpy.data.objects.new("preview_cam", cam_data)
    scene.collection.objects.link(camera)
    scene.camera = camera

    offsets = {
        "front": Vector((0.0, -distance, extent * 0.12)),
        "rear": Vector((0.0, distance, extent * 0.12)),
        "side": Vector((distance, 0.0, extent * 0.12)),
        "perspective": Vector((distance * 0.72, -distance * 0.72, extent * 0.38)),
    }
    for name in VIEWS:
        _look_at(camera, center + offsets[name], center)
        out = dest_dir / f"{name}.png"
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        print(f"preview: {out}")


if __name__ == "__main__":
    main()
