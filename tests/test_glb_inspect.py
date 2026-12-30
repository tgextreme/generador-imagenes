from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from glb_inspect import (
    evaluate_texture_qa,
    extract_glb_textures,
    finalize_asset_sidecars,
    inspect_glb,
    read_glb_header,
    validate_glb_structure,
    write_minimal_glb,
)


def _png_bytes(size: int = 4, color: tuple[int, int, int] = (200, 40, 40)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (size, size), color).save(buffer, format="PNG")
    return buffer.getvalue()


def test_read_glb_header_rejects_short_file(tmp_path: Path) -> None:
    broken = tmp_path / "roto.glb"
    broken.write_bytes(b"glTF-short")
    with pytest.raises(ValueError, match="incompleto"):
        read_glb_header(broken)


def test_inspect_untextured_fixture_allows_missing_textures(tmp_path: Path) -> None:
    glb = write_minimal_glb(tmp_path / "malla.glb", textured=False)
    magic, version, declared = read_glb_header(glb)
    assert magic == b"glTF"
    assert version == 2
    assert declared == glb.stat().st_size
    report = inspect_glb(glb)
    assert report["has_geometry"] is True
    assert report["triangle_count"] == 1
    assert report["has_uvs"] is False
    assert report["has_embedded_textures"] is False
    assert report["texture_mode"] == "none"
    assert report["gltf_ok"] is True
    assert report["gltf_issues"] == []
    assert validate_glb_structure(glb) == []
    ok, issues = evaluate_texture_qa(report, require_texture=False)
    assert ok is True
    assert issues == []
    ok_tex, issues_tex = evaluate_texture_qa(report, require_texture=True)
    assert ok_tex is False
    assert any("materiales" in item or "texturas" in item for item in issues_tex)


def test_inspect_textured_fixture_reports_maps_uvs_and_resolution(tmp_path: Path) -> None:
    glb = write_minimal_glb(tmp_path / "cofre.glb", textured=True, png_bytes=_png_bytes(8))
    report = inspect_glb(glb)
    assert report["has_materials"] is True
    assert report["has_embedded_textures"] is True
    assert report["has_uvs"] is True
    assert report["texture_mode"] == "basecolor"
    assert report["texture_resolutions"] == [[8, 8]]
    assert report["triangle_count"] == 1
    assert report["dimensions"] == [1.0, 1.0, 0.0]
    assert report["grounded"] is True
    assert report["xy_centered"] is False
    assert report["collision"]["type"] == "box"
    assert report["collision"]["size"] == [1.0, 1.0, 0.0]
    assert report["gltf_ok"] is True
    ok, issues = evaluate_texture_qa(report, require_texture=True)
    assert ok is True
    assert issues == []


def _rewrite_glb_json(path: Path, mutator) -> None:
    import json
    import struct

    data = path.read_bytes()
    chunk_len, chunk_type = struct.unpack_from("<I4s", data, 12)
    assert chunk_type == b"JSON"
    payload = data[20 : 20 + chunk_len]
    gltf = json.loads(payload.decode("utf-8"))
    mutator(gltf)
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b" " * json_pad
    rest = data[20 + chunk_len :]
    header = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(json_bytes) + len(rest))
    path.write_bytes(header + struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes + rest)


def test_validate_glb_structure_rejects_missing_position_and_bad_indices(tmp_path: Path) -> None:
    glb = write_minimal_glb(tmp_path / "roto.glb", textured=True, png_bytes=_png_bytes(4))

    def drop_position(gltf: dict) -> None:
        gltf["meshes"][0]["primitives"][0]["attributes"].pop("POSITION")

    _rewrite_glb_json(glb, drop_position)
    issues = validate_glb_structure(glb)
    assert any("POSITION" in item for item in issues)
    report = inspect_glb(glb)
    ok, qa_issues = evaluate_texture_qa(report, require_texture=True)
    assert ok is False
    assert any("POSITION" in item for item in qa_issues)

    glb_idx = write_minimal_glb(tmp_path / "indices.glb", textured=False)

    def bad_index(gltf: dict) -> None:
        gltf["accessors"][2]["count"] = 2

    _rewrite_glb_json(glb_idx, bad_index)
    index_issues = validate_glb_structure(glb_idx)
    assert any("multiplo de 3" in item or "indices" in item.lower() for item in index_issues)


def test_extract_and_qa_sidecar_include_texture_fields(tmp_path: Path) -> None:
    glb = write_minimal_glb(tmp_path / "asset.glb", textured=True, png_bytes=_png_bytes(4))
    extracted = extract_glb_textures(glb, tmp_path / "asset_textures")
    assert len(extracted) == 1
    assert extracted[0].name == "basecolor.png"
    assert extracted[0].is_file()
    report = finalize_asset_sidecars(
        glb,
        extra={"seed": 7, "texture_backend": "GameAsset-Tex-4B", "mesh_backend": "Hunyuan3D 2.1"},
        require_texture=True,
    )
    qa_path = glb.with_suffix(".qa.json")
    assert qa_path.is_file()
    payload = json.loads(qa_path.read_text(encoding="utf-8"))
    assert payload["seed"] == 7
    assert payload["texture_backend"] == "GameAsset-Tex-4B"
    assert payload["qa"]["has_embedded_textures"] is True
    assert payload["qa"]["has_uvs"] is True
    assert payload["qa"]["texture_resolutions"] == [[4, 4]]
    assert payload["qa_ok"] is True
    assert report["extracted_textures"]
    sidecar_png = glb.parent / "asset_textures" / "basecolor.png"
    assert sidecar_png.is_file()
    manifest_path = glb.with_suffix(".manifest.json")
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["file_sha256"] == payload["qa"]["sha256"]
    assert manifest["qa_status"] == "needs_review"
    assert manifest["up_axis"] == "Y"
    assert manifest["license_review"] == "pending"
    assert (glb.parent / "asset.licenses.md").is_file()


def test_placement_flags_require_grounded_centered_box() -> None:
    from glb_inspect import box_collision, placement_flags

    flags = placement_flags([-0.4, 0.0, -0.3], [0.4, 0.8, 0.3])
    assert flags["grounded"] is True
    assert flags["xy_centered"] is True
    collision = box_collision([-0.4, 0.0, -0.3], [0.4, 0.8, 0.3], [0.8, 0.8, 0.6])
    assert collision is not None
    assert collision["type"] == "box"
    assert collision["center"] == [0.0, 0.4, 0.0]
    floating = placement_flags([-0.4, -0.2, -0.3], [0.4, 0.6, 0.3])
    assert floating["grounded"] is False


def test_triangle_budget_and_placement_can_fail_qa(tmp_path: Path) -> None:
    glb = write_minimal_glb(tmp_path / "prop.glb", textured=True, png_bytes=_png_bytes(4))
    report = inspect_glb(glb)
    ok, issues = evaluate_texture_qa(report, require_texture=True, triangle_budget=0)
    assert ok is False
    assert any("presupuesto" in item for item in issues)
    ok_place, issues_place = evaluate_texture_qa(
        report,
        require_texture=True,
        require_placement=True,
    )
    assert ok_place is False
    assert any("centrado" in item for item in issues_place)


def test_record_review_updates_manifest_approval(tmp_path: Path) -> None:
    from glb_inspect import record_review

    glb = write_minimal_glb(tmp_path / "prop.glb", textured=True, png_bytes=_png_bytes(4))
    finalize_asset_sidecars(glb, require_texture=True)
    payload = record_review(glb, approved=True, note="silueta correcta")
    assert payload["approval"] == "approved"
    assert payload["qa_status"] == "approved"
    saved = json.loads(glb.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert saved["review_note"] == "silueta correcta"
