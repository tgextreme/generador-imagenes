"""Optimiza un GLB para juego: limpieza, pivote al suelo, escala, remesh opcional y exportacion GLB."""

from __future__ import annotations

import sys
from pathlib import Path

DEFAULT_ROUGHNESS = 0.7
DEFAULT_METALLIC = 0.0
GROUND_BAND = 0.04
GROUND_THIN = 0.04


def _argv_after_dash() -> list[str]:
    if "--" not in sys.argv:
        raise SystemExit(
            "Uso: blender --background --python optimize_game_asset.py -- "
            "in.glb out.glb [caras] [remesh|keep] [altura_m]"
        )
    return sys.argv[sys.argv.index("--") + 1 :]


def _mesh_objects():
    import bpy

    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def _face_count(obj) -> int:
    return len(obj.data.polygons)


def _collapse_to_target(obj, target_faces: int) -> None:
    import bpy

    for index in range(8):
        faces = _face_count(obj)
        if faces <= target_faces or target_faces <= 0:
            return
        modifier = obj.modifiers.new(name=f"GameDecimate{index}", type="DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = max(min(target_faces / faces, 0.95), 0.01)
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        if _face_count(obj) >= faces:
            break


def _voxel_remesh(obj) -> None:
    import bpy

    longest = max(obj.dimensions) if obj.dimensions else 1.0
    obj.data.remesh_voxel_size = max(longest / 96.0, 0.001)
    bpy.ops.object.voxel_remesh()


def _principled_node(material):
    if material.node_tree is None:
        return None
    return next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)


def _ensure_basecolor_pbr_defaults() -> None:
    """Conserva el albedo y deja roughness/metallic como escalares honestos."""
    import bpy

    for image in bpy.data.images:
        if image.source == "FILE" and image.packed_file is None:
            try:
                image.pack()
            except RuntimeError:
                pass

    for material in bpy.data.materials:
        principled = _principled_node(material)
        if principled is None:
            continue
        base = principled.inputs.get("Base Color")
        if base is not None and base.is_linked:
            for link in base.links:
                node = link.from_node
                if node.type == "TEX_IMAGE" and node.image is not None:
                    node.image.colorspace_settings.name = "sRGB"
                    if node.image.packed_file is None:
                        try:
                            node.image.pack()
                        except RuntimeError:
                            pass
        roughness = principled.inputs.get("Roughness")
        metallic = principled.inputs.get("Metallic")
        if roughness is not None and not roughness.is_linked:
            roughness.default_value = DEFAULT_ROUGHNESS
        if metallic is not None and not metallic.is_linked:
            metallic.default_value = DEFAULT_METALLIC


def _world_bounds(meshes):
    from mathutils import Vector

    points = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    if not points:
        return None
    xs = [p.x for p in points]
    ys = [p.y for p in points]
    zs = [p.z for p in points]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _object_bounds(obj):
    from mathutils import Vector

    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    xs = [p.x for p in points]
    ys = [p.y for p in points]
    zs = [p.z for p in points]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _select_only(objects) -> None:
    import bpy

    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    if objects:
        bpy.context.view_layer.objects.active = objects[0]


def _apply_transforms(obj) -> None:
    import bpy

    _select_only([obj])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def _separate_loose_parts() -> None:
    import bpy

    for obj in list(_mesh_objects()):
        _select_only([obj])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="LOOSE")
        bpy.ops.object.mode_set(mode="OBJECT")


def _join_meshes():
    import bpy

    meshes = _mesh_objects()
    if not meshes:
        return None
    if len(meshes) == 1:
        return meshes[0]
    _select_only(meshes)
    bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def _remove_ground_leftovers() -> int:
    """Quita discos finos de Hunyuan que quedan pegados al suelo, sin tocar las patas."""
    import bpy

    _separate_loose_parts()
    meshes = _mesh_objects()
    bounds = _world_bounds(meshes)
    if bounds is None:
        return 0
    (xmin, ymin, zmin), (xmax, ymax, zmax) = bounds
    height = zmax - zmin
    if height < 1e-6:
        _join_meshes()
        return 0
    band_top = zmin + GROUND_BAND * height
    max_thin = max(GROUND_THIN * height, 0.01)
    doomed = []
    for obj in meshes:
        (_oxmin, _oymin, ozmin), (_oxmax, _oymax, ozmax) = _object_bounds(obj)
        thickness = ozmax - ozmin
        if ozmax <= band_top and thickness <= max_thin:
            doomed.append(obj)
    if not doomed or len(doomed) == len(meshes):
        _join_meshes()
        return 0
    removed_faces = sum(_face_count(obj) for obj in doomed)
    _select_only(doomed)
    bpy.ops.object.delete()
    _join_meshes()
    print(f"islas de suelo: {len(doomed)} piezas, {removed_faces} caras")
    return len(doomed)


def _normalize_static_prop(target_height_m: float | None) -> None:
    """Centra XY, apoya la base en Z=0 y opcionalmente escala a una altura en metros."""
    import bpy
    from mathutils import Vector

    meshes = _mesh_objects()
    if not meshes:
        raise SystemExit("No quedan mallas tras la limpieza.")
    for obj in meshes:
        _apply_transforms(obj)

    bounds = _world_bounds(meshes)
    if bounds is None:
        raise SystemExit("No se pudo medir la caja envolvente.")
    (xmin, ymin, zmin), (xmax, ymax, zmax) = bounds
    height = zmax - zmin
    if height < 1e-6:
        raise SystemExit("Geometria degenerada: altura nula.")
    offset = Vector((-(xmin + xmax) / 2.0, -(ymin + ymax) / 2.0, -zmin))
    for obj in meshes:
        obj.location = obj.location + offset
        _apply_transforms(obj)

    if target_height_m is not None:
        bounds = _world_bounds(_mesh_objects())
        if bounds is None:
            raise SystemExit("No se pudo medir la altura tras apoyar el asset.")
        current = bounds[1][2] - bounds[0][2]
        if current < 1e-6:
            raise SystemExit("Geometria degenerada: altura nula tras apoyar.")
        factor = target_height_m / current
        for obj in _mesh_objects():
            obj.scale = (obj.scale[0] * factor, obj.scale[1] * factor, obj.scale[2] * factor)
            _apply_transforms(obj)
        bounds = _world_bounds(_mesh_objects())
        if bounds is not None:
            (xmin, ymin, zmin), (xmax, ymax, zmax) = bounds
            drift = Vector((-(xmin + xmax) / 2.0, -(ymin + ymax) / 2.0, -zmin))
            if drift.length > 1e-6:
                for obj in _mesh_objects():
                    obj.location = obj.location + drift
                    _apply_transforms(obj)

    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    for obj in _mesh_objects():
        _select_only([obj])
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    bounds = _world_bounds(_mesh_objects())
    if bounds is not None:
        (xmin, ymin, zmin), (xmax, ymax, zmax) = bounds
        print(
            "suelo: "
            f"x={xmin:.3f}..{xmax:.3f} y={ymin:.3f}..{ymax:.3f} z={zmin:.3f}..{zmax:.3f} "
            f"altura={zmax - zmin:.3f}"
        )


def main() -> None:
    import bpy

    args = _argv_after_dash()
    if len(args) < 2:
        raise SystemExit("Faltan rutas de entrada y salida.")
    source = Path(args[0])
    dest = Path(args[1])
    target_faces = int(args[2]) if len(args) > 2 else 12000
    remesh = len(args) > 3 and args[3].strip().lower() == "remesh"
    target_height_m = None
    if len(args) > 4:
        raw_height = args[4].strip().lower()
        if raw_height not in {"", "0", "none", "-"}:
            target_height_m = float(raw_height)
            if target_height_m <= 0:
                raise SystemExit("La altura objetivo debe ser positiva.")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))

    meshes = _mesh_objects()
    if not meshes:
        raise SystemExit(f"No hay mallas en {source}")

    for obj in meshes:
        _apply_transforms(obj)
        start_faces = _face_count(obj)
        has_uv = bool(obj.data.uv_layers)
        print(f"{obj.name}: {start_faces} caras, uv={'si' if has_uv else 'no'}")

        if remesh and start_faces > target_faces and (not has_uv or start_faces > target_faces * 4):
            print(f"{obj.name}: voxel remesh antes de decimate")
            _voxel_remesh(obj)
            print(f"{obj.name}: {_face_count(obj)} caras tras remesh")

        if target_faces > 0 and _face_count(obj) > target_faces:
            _collapse_to_target(obj, target_faces)

        print(f"{obj.name}: {_face_count(obj)} caras finales")

    _remove_ground_leftovers()
    _normalize_static_prop(target_height_m)

    if not remesh:
        _ensure_basecolor_pbr_defaults()

    dest.parent.mkdir(parents=True, exist_ok=True)
    export_kwargs = {
        "filepath": str(dest),
        "export_format": "GLB",
        "export_apply": True,
        "export_texcoords": True,
        "export_normals": True,
        "export_materials": "EXPORT",
        "export_image_format": "AUTO",
    }
    try:
        bpy.ops.export_scene.gltf(**export_kwargs)
    except TypeError:
        export_kwargs.pop("export_image_format", None)
        bpy.ops.export_scene.gltf(**export_kwargs)
    print(f"GLB optimizado: {dest}")


if __name__ == "__main__":
    main()
