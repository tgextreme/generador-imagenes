"""Inspeccion de GLB y extraccion de texturas embebidas, sin GPU ni trimesh."""

from __future__ import annotations

import hashlib
import json
import struct
import uuid
from io import BytesIO
from pathlib import Path
from typing import Any

GLB_MAGIC = b"glTF"
JSON_CHUNK = b"JSON"
BIN_CHUNK = b"BIN\x00"
TEXTURE_NOTE = (
    "El albedo RGB generado por IA no es un material PBR completo: "
    "puede llevar luces horneadas. Metallic y roughness son escalares "
    "por defecto, no mapas fisicos."
)
DEFAULT_ROUGHNESS = 0.7
DEFAULT_METALLIC = 0.0
PLACEMENT_TOLERANCE = 0.02


def read_glb_header(path: Path) -> tuple[bytes, int, int]:
    data = path.read_bytes()
    if len(data) < 12:
        raise ValueError(f"Encabezado GLB incompleto: {path}")
    magic, version, declared_size = struct.unpack_from("<4sII", data, 0)
    if magic != GLB_MAGIC or version != 2:
        raise ValueError(f"Encabezado GLB invalido: {path}")
    if declared_size != path.stat().st_size:
        raise ValueError(f"Tamano GLB declarado no coincide: {path}")
    return magic, version, declared_size


def _read_chunks(path: Path) -> tuple[dict[str, Any], bytes]:
    read_glb_header(path)
    data = path.read_bytes()
    offset = 12
    gltf: dict[str, Any] | None = None
    blob = b""
    while offset + 8 <= len(data):
        chunk_len, chunk_type = struct.unpack_from("<I4s", data, offset)
        offset += 8
        payload = data[offset : offset + chunk_len]
        offset += chunk_len
        if chunk_type == JSON_CHUNK:
            gltf = json.loads(payload.decode("utf-8"))
        elif chunk_type == BIN_CHUNK:
            blob = payload
    if gltf is None:
        raise ValueError(f"GLB sin chunk JSON: {path}")
    return gltf, blob


def _image_bytes(gltf: dict[str, Any], blob: bytes, image: dict[str, Any]) -> bytes | None:
    if "bufferView" in image:
        views = gltf.get("bufferViews") or []
        index = int(image["bufferView"])
        if index < 0 or index >= len(views):
            return None
        view = views[index]
        start = int(view.get("byteOffset") or 0)
        length = int(view.get("byteLength") or 0)
        return blob[start : start + length]
    uri = image.get("uri")
    if isinstance(uri, str) and uri.startswith("data:"):
        import base64

        _, _, encoded = uri.partition(",")
        try:
            return base64.b64decode(encoded)
        except (ValueError, TypeError):
            return None
    return None


def _image_size(payload: bytes) -> tuple[int, int] | None:
    if len(payload) >= 24 and payload.startswith(b"\x89PNG\r\n\x1a\n"):
        width, height = struct.unpack_from(">II", payload, 16)
        return int(width), int(height)
    try:
        from PIL import Image

        with Image.open(BytesIO(payload)) as image:
            return int(image.size[0]), int(image.size[1])
    except Exception:
        return None


def _accessor_count(gltf: dict[str, Any], index: int | None) -> int:
    if index is None:
        return 0
    accessors = gltf.get("accessors") or []
    if index < 0 or index >= len(accessors):
        return 0
    return int(accessors[index].get("count") or 0)


def _triangle_count(gltf: dict[str, Any], primitive: dict[str, Any]) -> int:
    mode = int(primitive.get("mode", 4))
    if "indices" in primitive:
        count = _accessor_count(gltf, int(primitive["indices"]))
    else:
        attrs = primitive.get("attributes") or {}
        count = _accessor_count(gltf, attrs.get("POSITION"))
    if mode == 4:
        return count // 3
    if mode in {5, 6}:
        return max(count - 2, 0)
    return 0


def _bounds(gltf: dict[str, Any]) -> tuple[list[float] | None, list[float] | None, list[float] | None]:
    mins: list[float] | None = None
    maxs: list[float] | None = None
    accessors = gltf.get("accessors") or []
    for mesh in gltf.get("meshes") or []:
        for primitive in mesh.get("primitives") or []:
            pos = (primitive.get("attributes") or {}).get("POSITION")
            if pos is None or pos >= len(accessors):
                continue
            accessor = accessors[pos]
            amin = accessor.get("min")
            amax = accessor.get("max")
            if not (isinstance(amin, list) and isinstance(amax, list) and len(amin) >= 3 and len(amax) >= 3):
                continue
            if mins is None:
                mins = [float(amin[0]), float(amin[1]), float(amin[2])]
                maxs = [float(amax[0]), float(amax[1]), float(amax[2])]
            else:
                assert maxs is not None
                for axis in range(3):
                    mins[axis] = min(mins[axis], float(amin[axis]))
                    maxs[axis] = max(maxs[axis], float(amax[axis]))
    if mins is None or maxs is None:
        return None, None, None
    dimensions = [maxs[axis] - mins[axis] for axis in range(3)]
    return mins, maxs, dimensions


def _texture_source(gltf: dict[str, Any], texture_info: dict[str, Any] | None) -> int | None:
    if not texture_info or "index" not in texture_info:
        return None
    textures = gltf.get("textures") or []
    index = int(texture_info["index"])
    if index < 0 or index >= len(textures):
        return None
    source = textures[index].get("source")
    return int(source) if source is not None else None


def _material_maps(gltf: dict[str, Any]) -> dict[int, str]:
    roles: dict[int, str] = {}
    for material in gltf.get("materials") or []:
        pbr = material.get("pbrMetallicRoughness") or {}
        mapping = (
            (_texture_source(gltf, pbr.get("baseColorTexture")), "basecolor"),
            (_texture_source(gltf, pbr.get("metallicRoughnessTexture")), "metallic_roughness"),
            (_texture_source(gltf, material.get("normalTexture")), "normal"),
            (_texture_source(gltf, material.get("occlusionTexture")), "occlusion"),
            (_texture_source(gltf, material.get("emissiveTexture")), "emissive"),
        )
        for source, role in mapping:
            if source is not None and source not in roles:
                roles[source] = role
    return roles


def inspect_glb(path: Path) -> dict[str, Any]:
    path = path.resolve()
    gltf, blob = _read_chunks(path)
    materials = gltf.get("materials") or []
    images = gltf.get("images") or []
    meshes = gltf.get("meshes") or []
    has_uvs = False
    triangles = 0
    vertices = 0
    primitives = 0
    for mesh in meshes:
        for primitive in mesh.get("primitives") or []:
            primitives += 1
            attrs = primitive.get("attributes") or {}
            if "TEXCOORD_0" in attrs:
                has_uvs = True
            triangles += _triangle_count(gltf, primitive)
            vertices += _accessor_count(gltf, attrs.get("POSITION"))

    image_reports: list[dict[str, Any]] = []
    resolutions: list[list[int]] = []
    embedded = 0
    roles = _material_maps(gltf)
    for index, image in enumerate(images):
        payload = _image_bytes(gltf, blob, image)
        size = _image_size(payload) if payload else None
        is_embedded = payload is not None and ("bufferView" in image or str(image.get("uri", "")).startswith("data:"))
        if is_embedded:
            embedded += 1
        if size:
            resolutions.append([size[0], size[1]])
        image_reports.append(
            {
                "index": index,
                "name": image.get("name"),
                "mimeType": image.get("mimeType"),
                "embedded": is_embedded,
                "role": roles.get(index, "image"),
                "width": size[0] if size else None,
                "height": size[1] if size else None,
            }
        )

    pbr_maps = {role for role in roles.values() if role != "basecolor"}
    if not images:
        texture_mode = "none"
    elif pbr_maps:
        texture_mode = "pbr"
    else:
        texture_mode = "basecolor"

    roughness = None
    metallic = None
    if materials:
        pbr = materials[0].get("pbrMetallicRoughness") or {}
        roughness = pbr.get("roughnessFactor")
        metallic = pbr.get("metallicFactor")

    bounds_min, bounds_max, dimensions = _bounds(gltf)
    placement = placement_flags(bounds_min, bounds_max)
    collision = box_collision(bounds_min, bounds_max, dimensions)
    return {
        "path": str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
        "generator": (gltf.get("asset") or {}).get("generator"),
        "mesh_count": len(meshes),
        "primitive_count": primitives,
        "has_geometry": primitives > 0 and vertices > 0,
        "has_materials": bool(materials),
        "material_count": len(materials),
        "has_embedded_textures": embedded > 0,
        "embedded_image_count": embedded,
        "has_uvs": has_uvs,
        "texture_mode": texture_mode,
        "texture_resolutions": resolutions,
        "triangle_count": triangles,
        "face_count": triangles,
        "vertex_count": vertices,
        "bounds_min": bounds_min,
        "bounds_max": bounds_max,
        "dimensions": dimensions,
        "up_axis": "Y",
        "grounded": placement["grounded"],
        "xy_centered": placement["xy_centered"],
        "collision": collision,
        "roughness_factor": roughness,
        "metallic_factor": metallic,
        "images": image_reports,
        "pbr_note": TEXTURE_NOTE,
    }


def extract_glb_textures(glb_path: Path, dest_dir: Path) -> list[Path]:
    gltf, blob = _read_chunks(glb_path)
    images = gltf.get("images") or []
    if not images:
        dest_dir.mkdir(parents=True, exist_ok=True)
        return []
    dest_dir.mkdir(parents=True, exist_ok=True)
    roles = _material_maps(gltf)
    written: list[Path] = []
    used_names: set[str] = set()
    for index, image in enumerate(images):
        payload = _image_bytes(gltf, blob, image)
        if not payload:
            continue
        mime = str(image.get("mimeType") or "")
        suffix = ".jpg" if "jpeg" in mime or payload.startswith(b"\xff\xd8") else ".png"
        role = roles.get(index, f"image_{index}")
        name = f"{role}{suffix}"
        if name in used_names:
            name = f"{role}_{index}{suffix}"
        used_names.add(name)
        dest = dest_dir / name
        dest.write_bytes(payload)
        written.append(dest)
    return written


def placement_flags(
    bounds_min: list[float] | None,
    bounds_max: list[float] | None,
    *,
    tolerance: float = PLACEMENT_TOLERANCE,
) -> dict[str, bool]:
    if not (
        isinstance(bounds_min, list)
        and isinstance(bounds_max, list)
        and len(bounds_min) >= 3
        and len(bounds_max) >= 3
    ):
        return {"grounded": False, "xy_centered": False}
    grounded = abs(float(bounds_min[1])) <= tolerance
    center_x = (float(bounds_min[0]) + float(bounds_max[0])) / 2.0
    center_z = (float(bounds_min[2]) + float(bounds_max[2])) / 2.0
    xy_centered = abs(center_x) <= tolerance and abs(center_z) <= tolerance
    return {"grounded": grounded, "xy_centered": xy_centered}


def box_collision(
    bounds_min: list[float] | None,
    bounds_max: list[float] | None,
    dimensions: list[float] | None,
) -> dict[str, Any] | None:
    if not (
        isinstance(bounds_min, list)
        and isinstance(bounds_max, list)
        and isinstance(dimensions, list)
        and len(bounds_min) >= 3
        and len(bounds_max) >= 3
        and len(dimensions) >= 3
    ):
        return None
    return {
        "type": "box",
        "min": [float(bounds_min[0]), float(bounds_min[1]), float(bounds_min[2])],
        "max": [float(bounds_max[0]), float(bounds_max[1]), float(bounds_max[2])],
        "size": [float(dimensions[0]), float(dimensions[1]), float(dimensions[2])],
        "center": [
            (float(bounds_min[0]) + float(bounds_max[0])) / 2.0,
            (float(bounds_min[1]) + float(bounds_max[1])) / 2.0,
            (float(bounds_min[2]) + float(bounds_max[2])) / 2.0,
        ],
    }


def sidecar_paths(glb_path: Path) -> tuple[Path, Path]:
    return glb_path.with_suffix(".qa.json"), glb_path.parent / f"{glb_path.stem}_textures"


PREVIEW_NAMES = ("front.png", "rear.png", "side.png", "perspective.png")


def preview_dir_for(glb_path: Path) -> Path:
    return glb_path.parent / f"{glb_path.stem}_preview"


def _preview_files(preview_dir: Path) -> list[str]:
    if not preview_dir.is_dir():
        return []
    return [str(preview_dir / name) for name in PREVIEW_NAMES if (preview_dir / name).is_file()]


def manifest_path_for(glb_path: Path) -> Path:
    return glb_path.with_suffix(".manifest.json")


def licenses_path_for(glb_path: Path) -> Path:
    return glb_path.parent / f"{glb_path.stem}.licenses.md"


def evaluate_texture_qa(
    report: dict[str, Any],
    *,
    require_texture: bool,
    triangle_budget: int | None = None,
    require_placement: bool = False,
) -> tuple[bool, list[str]]:
    issues: list[str] = []
    if not report.get("has_geometry"):
        issues.append("El GLB no contiene geometria.")
    if require_texture:
        if not report.get("has_materials"):
            issues.append("La salida texturizada no tiene materiales.")
        if not report.get("has_embedded_textures"):
            issues.append("La salida texturizada no tiene texturas embebidas.")
        if not report.get("has_uvs"):
            issues.append("La malla texturizada no tiene UVs.")
    if triangle_budget is not None and int(report.get("triangle_count") or 0) > triangle_budget:
        issues.append(
            f"Triangulos {report.get('triangle_count')} superan el presupuesto {triangle_budget}."
        )
    if require_placement:
        if not report.get("grounded"):
            issues.append("El prop no esta apoyado en Y=0.")
        if not report.get("xy_centered"):
            issues.append("El prop no esta centrado en XZ.")
    return (not issues), issues


def write_qa_sidecar(
    glb_path: Path,
    report: dict[str, Any],
    extra: dict[str, Any] | None = None,
) -> Path:
    qa_path, _textures_dir = sidecar_paths(glb_path)
    payload = {
        "schema_version": 1,
        "glb": str(glb_path.resolve()),
        "qa": report,
        "license_review": "pending",
        "pbr_note": TEXTURE_NOTE,
    }
    if extra:
        payload.update(extra)
    qa_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return qa_path


LICENSES_TEXT = """# Licencias y procedencia

Revision de licencia: pending.

Este asset se genero en local con el pipeline de `generador-imagenes`.
No redistribuir pesos, nodos ni el paquete sin revisar cada licencia.

| Componente | Nota |
|---|---|
| Hunyuan3D-2 / 2.1 | Licencia comunitaria Tencent; el territorio publicado excluye la Union Europea. |
| GameAsset-Tex-4B | Apache-2.0 segun su ficha. |
| UltraTex | GPL-3.0. |
| SDXL Base 1.0 | CreativeML Open RAIL++-M. |

El albedo RGB de IA no es un material PBR completo. Hace falta revision humana de silueta, escala e importacion en el motor.
"""


def write_manifest(
    glb_path: Path,
    report: dict[str, Any],
    extra: dict[str, Any] | None = None,
    *,
    qa_ok: bool,
) -> Path:
    extra = extra or {}
    preview_dir = preview_dir_for(glb_path)
    previews = _preview_files(preview_dir)
    payload = {
        "schema_version": 1,
        "asset_id": str(uuid.uuid5(uuid.NAMESPACE_URL, str(report.get("sha256") or glb_path.name))),
        "slug": glb_path.stem,
        "kind": extra.get("kind") or "prop_3d",
        "style": extra.get("style"),
        "format": "glb",
        "units": "meters",
        "up_axis": "Y",
        "target_height_m": extra.get("target_height_m"),
        "triangle_budget": extra.get("triangle_budget"),
        "actual_triangles": report.get("triangle_count"),
        "texture_resolution": extra.get("texture_resolution")
        or ((report.get("texture_resolutions") or [[None]])[0][0]),
        "reference_backend": extra.get("reference_backend") or "comfyui-sdxl",
        "mesh_backend": extra.get("mesh_backend"),
        "texture_backend": extra.get("texture_backend"),
        "backend_revision": extra.get("backend_revision"),
        "seed": extra.get("seed"),
        "source_sha256": extra.get("source_sha256"),
        "file_sha256": report.get("sha256"),
        "license_review": "pending",
        "qa_status": "needs_review" if qa_ok else "fail",
        "approval": None,
        "glb": str(glb_path.resolve()),
        "qa": str(glb_path.with_suffix(".qa.json").resolve()),
        "previews": previews,
        "collision": report.get("collision"),
        "grounded": report.get("grounded"),
        "xy_centered": report.get("xy_centered"),
    }
    path = manifest_path_for(glb_path)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def write_licenses(glb_path: Path) -> Path:
    path = licenses_path_for(glb_path)
    path.write_text(LICENSES_TEXT, encoding="utf-8")
    return path


def finalize_asset_sidecars(
    glb_path: Path,
    *,
    extra: dict[str, Any] | None = None,
    require_texture: bool = False,
    require_placement: bool = False,
) -> dict[str, Any]:
    extra = extra or {}
    report = inspect_glb(glb_path)
    _qa_path, textures_dir = sidecar_paths(glb_path)
    extracted = extract_glb_textures(glb_path, textures_dir) if report["has_embedded_textures"] else []
    budget = extra.get("triangle_budget")
    triangle_budget = int(budget) if isinstance(budget, int) else None
    ok, issues = evaluate_texture_qa(
        report,
        require_texture=require_texture,
        triangle_budget=triangle_budget,
        require_placement=require_placement,
    )
    preview_dir = preview_dir_for(glb_path)
    previews = _preview_files(preview_dir)
    sidecar = {
        "qa_ok": ok,
        "qa_issues": issues,
        "extracted_textures": [str(path) for path in extracted],
        "textures_dir": str(textures_dir) if extracted else None,
        "previews": previews,
        "preview_dir": str(preview_dir) if previews else None,
    }
    sidecar.update(extra)
    write_qa_sidecar(glb_path, report, sidecar)
    manifest = write_manifest(glb_path, report, extra, qa_ok=ok)
    licenses = write_licenses(glb_path)
    report["qa_ok"] = ok
    report["qa_issues"] = issues
    report["extracted_textures"] = extracted
    report["qa_path"] = glb_path.with_suffix(".qa.json")
    report["textures_dir"] = textures_dir if extracted else None
    report["manifest_path"] = manifest
    report["licenses_path"] = licenses
    report["previews"] = [Path(path) for path in previews]
    report["preview_dir"] = preview_dir if previews else None
    return report


def format_qa_summary(report: dict[str, Any]) -> str:
    resolutions = report.get("texture_resolutions") or []
    res_text = ", ".join(f"{w}x{h}" for w, h in resolutions) if resolutions else "ninguna"
    dims = report.get("dimensions")
    dim_text = "desconocidas"
    if isinstance(dims, list) and len(dims) == 3:
        dim_text = f"{dims[0]:.3f} x {dims[1]:.3f} x {dims[2]:.3f}"
    lines = [
        f"  Materiales: {'si' if report.get('has_materials') else 'no'} ({report.get('material_count', 0)})",
        f"  Texturas embebidas: {'si' if report.get('has_embedded_textures') else 'no'}",
        f"  UVs: {'si' if report.get('has_uvs') else 'no'}",
        f"  Resolucion textura: {res_text}",
        f"  Modo textura: {report.get('texture_mode')}",
        f"  Triangulos: {report.get('triangle_count')}",
        f"  Dimensiones: {dim_text}",
        f"  Suelo Y=0: {'si' if report.get('grounded') else 'no'}",
        f"  Centrado XZ: {'si' if report.get('xy_centered') else 'no'}",
        f"  Colision: {(report.get('collision') or {}).get('type') or 'ninguna'}",
        f"  PBR: albedo + roughness={report.get('roughness_factor')} metallic={report.get('metallic_factor')}",
    ]
    extracted = report.get("extracted_textures") or []
    if extracted:
        lines.append("  Mapas extraidos:")
        for path in extracted:
            lines.append(f"    - {path}")
    if report.get("qa_path"):
        lines.append(f"  QA: {report['qa_path']}")
    if report.get("manifest_path"):
        lines.append(f"  Manifiesto: {report['manifest_path']}")
    previews = report.get("previews") or []
    if previews:
        lines.append("  Previews:")
        for path in previews:
            lines.append(f"    - {path}")
    for issue in report.get("qa_issues") or []:
        lines.append(f"  Aviso QA: {issue}")
    return "\n".join(lines)


def write_minimal_glb(
    path: Path,
    *,
    textured: bool = False,
    png_bytes: bytes | None = None,
) -> Path:
    """Crea un GLB minimo de un triangulo para tests, sin Blender."""
    positions = struct.pack("<9f", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
    uvs = struct.pack("<6f", 0.0, 0.0, 1.0, 0.0, 0.0, 1.0)
    indices = struct.pack("<3H", 0, 1, 2)
    blob = positions + uvs + indices
    image_bytes = png_bytes or b""
    if textured:
        if not image_bytes:
            raise ValueError("Hace falta un PNG para el GLB texturizado de prueba.")
        pad = (4 - (len(blob) % 4)) % 4
        blob = blob + (b"\x00" * pad)
        image_offset = len(blob)
        blob = blob + image_bytes

    views = [
        {"buffer": 0, "byteOffset": 0, "byteLength": 36, "target": 34962},
        {"buffer": 0, "byteOffset": 36, "byteLength": 24, "target": 34962},
        {"buffer": 0, "byteOffset": 60, "byteLength": 6, "target": 34963},
    ]
    accessors = [
        {
            "bufferView": 0,
            "componentType": 5126,
            "count": 3,
            "type": "VEC3",
            "max": [1.0, 1.0, 0.0],
            "min": [0.0, 0.0, 0.0],
        },
        {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"},
        {"bufferView": 2, "componentType": 5123, "count": 3, "type": "SCALAR"},
    ]
    primitive: dict[str, Any] = {
        "attributes": {"POSITION": 0, "TEXCOORD_0": 1} if textured else {"POSITION": 0},
        "indices": 2,
        "mode": 4,
    }
    gltf: dict[str, Any] = {
        "asset": {"version": "2.0", "generator": "generador-imagenes-fixture"},
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": views,
        "accessors": accessors,
        "meshes": [{"primitives": [primitive]}],
        "nodes": [{"mesh": 0}],
        "scenes": [{"nodes": [0]}],
        "scene": 0,
    }
    if textured:
        views.append({"buffer": 0, "byteOffset": image_offset, "byteLength": len(image_bytes)})
        primitive["material"] = 0
        gltf["materials"] = [
            {
                "name": "Material_0",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": DEFAULT_METALLIC,
                    "roughnessFactor": DEFAULT_ROUGHNESS,
                },
            }
        ]
        gltf["textures"] = [{"source": 0}]
        gltf["images"] = [{"mimeType": "image/png", "bufferView": 3, "name": "basecolor"}]
        gltf["buffers"] = [{"byteLength": len(blob)}]
    else:
        primitive.pop("attributes", None)
        primitive["attributes"] = {"POSITION": 0}

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b" " * json_pad
    bin_pad = (4 - (len(blob) % 4)) % 4
    blob += b"\x00" * bin_pad
    total = 12 + 8 + len(json_bytes) + 8 + len(blob)
    header = struct.pack("<4sII", GLB_MAGIC, 2, total)
    json_chunk = struct.pack("<I4s", len(json_bytes), JSON_CHUNK) + json_bytes
    bin_chunk = struct.pack("<I4s", len(blob), BIN_CHUNK) + blob
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + json_chunk + bin_chunk)
    return path
