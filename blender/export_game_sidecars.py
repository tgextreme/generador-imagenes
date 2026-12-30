"""Exporta LOD1, LOD2 y colisionadores box/convex a partir de un GLB LOD0."""

from __future__ import annotations

import sys
from pathlib import Path


def _argv_after_dash() -> list[str]:
    if "--" not in sys.argv:
        raise SystemExit(
            "Uso: blender --background --python export_game_sidecars.py -- lod0.glb out_dir"
        )
    return sys.argv[sys.argv.index("--") + 1 :]


def _mesh_objects():
    import bpy

    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def _face_count(obj) -> int:
    return len(obj.data.polygons)


def _select_only(objects) -> None:
    import bpy

    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    if objects:
        bpy.context.view_layer.objects.active = objects[0]


def _world_bounds(meshes):
    from mathutils import Vector

    points = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    xs = [p.x for p in points]
    ys = [p.y for p in points]
    zs = [p.z for p in points]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _collapse_to_target(obj, target_faces: int) -> None:
    import bpy

    for index in range(8):
        faces = _face_count(obj)
        if faces <= target_faces or target_faces <= 0:
            return
        modifier = obj.modifiers.new(name=f"LodDecimate{index}", type="DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = max(min(target_faces / faces, 0.95), 0.01)
        modifier.use_collapse_triangulate = True
        _select_only([obj])
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        if _face_count(obj) >= faces:
            break


def _duplicate(obj, name: str):
    clone = obj.copy()
    clone.data = obj.data.copy()
    clone.name = name
    import bpy

    bpy.context.scene.collection.objects.link(clone)
    return clone


def _export_selected(dest: Path) -> None:
    import bpy

    dest.parent.mkdir(parents=True, exist_ok=True)
    kwargs = {
        "filepath": str(dest),
        "export_format": "GLB",
        "use_selection": True,
        "export_apply": True,
        "export_texcoords": True,
        "export_normals": True,
        "export_materials": "EXPORT",
        "export_image_format": "AUTO",
    }
    try:
        bpy.ops.export_scene.gltf(**kwargs)
    except TypeError:
        kwargs.pop("export_image_format", None)
        kwargs.pop("use_selection", None)
        bpy.ops.export_scene.gltf(**kwargs)
    print(f"sidecar: {dest}")


def _export_lod(source_obj, dest: Path, target_faces: int) -> None:
    lod = _duplicate(source_obj, dest.stem)
    _collapse_to_target(lod, target_faces)
    print(f"{dest.stem}: {_face_count(lod)} caras")
    _select_only([lod])
    _export_selected(dest)
    import bpy

    bpy.data.objects.remove(lod, do_unlink=True)


def _export_box(meshes, dest: Path) -> None:
    import bpy

    (xmin, ymin, zmin), (xmax, ymax, zmax) = _world_bounds(meshes)
    size = (
        max(xmax - xmin, 0.01),
        max(ymax - ymin, 0.01),
        max(zmax - zmin, 0.01),
    )
    center = ((xmin + xmax) / 2.0, (ymin + ymax) / 2.0, (zmin + zmax) / 2.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    box = bpy.context.view_layer.objects.active
    box.name = dest.stem
    box.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _select_only([box])
    _export_selected(dest)
    bpy.data.objects.remove(box, do_unlink=True)


def _export_convex(source_obj, dest: Path) -> None:
    import bpy

    hull = _duplicate(source_obj, dest.stem)
    _select_only([hull])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.convex_hull()
    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"{dest.stem}: {_face_count(hull)} caras")
    _select_only([hull])
    _export_selected(dest)
    bpy.data.objects.remove(hull, do_unlink=True)


def main() -> None:
    import bpy

    args = _argv_after_dash()
    if len(args) < 2:
        raise SystemExit("Faltan el GLB LOD0 y la carpeta de salida.")
    source = Path(args[0])
    out_dir = Path(args[1])
    stem = source.stem
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    meshes = _mesh_objects()
    if not meshes:
        raise SystemExit(f"No hay mallas en {source}")
    source_obj = meshes[0]
    faces = _face_count(source_obj)
    lod1_faces = max(min(faces // 2, 6000), min(faces, 500))
    lod2_faces = max(min(lod1_faces // 2, 3000), min(faces, 250))
    if faces <= 2:
        lod1_faces = faces
        lod2_faces = faces

    _export_lod(source_obj, out_dir / f"{stem}_lod1.glb", lod1_faces)
    _export_lod(source_obj, out_dir / f"{stem}_lod2.glb", lod2_faces)
    _export_box(meshes, out_dir / f"{stem}_collision_box.glb")
    _export_convex(source_obj, out_dir / f"{stem}_collision_convex.glb")


if __name__ == "__main__":
    main()
