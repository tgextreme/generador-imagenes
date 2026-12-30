from __future__ import annotations

import json
from pathlib import Path

from mesh_pipeline import (
    build_concept_prompt,
    export_game_sidecars_with_blender,
    find_blender,
    find_godot,
    format_status,
    make_white_background_transparent,
    optimize_with_blender,
    pipeline_status,
    preview_with_blender,
    prepare_hy3d_workflow,
    prepare_texture_workflow,
    resolve_hy3d_model,
    resolve_target_height,
    validate_with_godot,
)


def test_build_concept_prompt_includes_subject_and_white_background() -> None:
    prompt, negative = build_concept_prompt("cofre de madera", "prop")
    assert "cofre de madera" in prompt
    assert "plain solid white background" in prompt
    assert "text" in negative


def test_prepare_hy3d_workflow_patches_image_seed_and_prefix(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    template = root / "workflows" / "hy3d-v21-api.json"
    out = prepare_hy3d_workflow(
        template,
        image_name="asset3d_7.png",
        seed=7,
        prefix="gamedev/3d/mesh",
        steps=12,
        out_dir=tmp_path,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["1"]["inputs"]["image"] == "asset3d_7.png"
    assert payload["6"]["inputs"]["seed"] == 7
    assert payload["6"]["inputs"]["steps"] == 12
    assert payload["9"]["inputs"]["filename_prefix"] == "gamedev/3d/mesh"
    assert payload["10"]["class_type"] == "ModelSamplingAuraFlow"
    assert payload["2"]["inputs"]["ckpt_name"] == "hunyuan_3d_v2.1.safetensors"


def test_prepare_hy3d_v20_workflow_uses_hunyuan3d2_defaults(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    template = root / "workflows" / "hy3d-v20-api.json"
    out = prepare_hy3d_workflow(
        template,
        image_name="asset3d_7.png",
        seed=7,
        prefix="gamedev/3d/mesh",
        steps=20,
        out_dir=tmp_path,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert out.name == "hy3d-v20-run-7.json"
    assert payload["1"]["inputs"]["image"] == "asset3d_7.png"
    assert payload["2"]["inputs"]["ckpt_name"] == "hunyuan3d-dit-v2_fp16.safetensors"
    assert payload["5"]["inputs"]["resolution"] == 3072
    assert payload["6"]["inputs"]["steps"] == 20
    assert payload["6"]["inputs"]["cfg"] == 8.0
    assert payload["9"]["inputs"]["filename_prefix"] == "gamedev/3d/mesh"


def test_resolve_hy3d_model_prefers_21_when_both_ready(tmp_path: Path) -> None:
    checkpoints = tmp_path / "ComfyUI" / "models" / "checkpoints"
    checkpoints.mkdir(parents=True)
    (checkpoints / "hunyuan_3d_v2.1.safetensors").write_bytes(b"x")
    (checkpoints / "hunyuan3d-dit-v2_fp16.safetensors").write_bytes(b"x")
    status = pipeline_status(tmp_path)
    assert status.hunyuan_v20_ready is True
    assert status.hunyuan_v21_ready is True
    assert resolve_hy3d_model("auto", status) == "2.1"
    assert resolve_hy3d_model("2.0", status) == "2.0"


def test_prepare_texture_workflow_patches_mesh_image_and_seed(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    template = root / "workflows" / "gameasset-tex-4b.json"
    mesh = tmp_path / "cofre.glb"
    mesh.write_bytes(b"glb")
    out = prepare_texture_workflow(
        template,
        mesh_path=mesh,
        image_name="ref.png",
        seed=42,
        prefix="gamedev/3d/textured",
        out_dir=tmp_path,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    by_type = {node["type"]: node for node in payload["nodes"]}
    assert by_type["LoadImage"]["widgets_values"][0] == "ref.png"
    assert by_type["UTXLoadMeshV2"]["widgets_values"][1] == str(mesh.resolve())
    assert by_type["SaveGLB"]["widgets_values"][0] == "gamedev/3d/textured"
    assert by_type["UTXGenerateTextureViewsV23"]["widgets_values"][6] == 42
    assert by_type["UTXUnwrapMeshUVV25"]["widgets_values"][0] == 2048
    assert by_type["UTXFastSurfaceTextureBaker"]["widgets_values"][0] == 2048
    assert "Generador3DCompatPatch" in by_type


def test_prepare_texture_workflow_patches_1024_resolution(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    template = root / "workflows" / "gameasset-tex-4b.json"
    mesh = tmp_path / "cofre.glb"
    mesh.write_bytes(b"glb")
    out = prepare_texture_workflow(
        template,
        mesh_path=mesh,
        image_name="ref.png",
        seed=42,
        prefix="gamedev/3d/textured",
        texture_res=1024,
        out_dir=tmp_path,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    by_type = {node["type"]: node for node in payload["nodes"]}
    assert by_type["UTXUnwrapMeshUVV25"]["widgets_values"][0] == 1024
    assert by_type["UTXPrepareTextureV25"]["widgets_values"][3] == 1024
    assert by_type["UTXFastSurfaceTextureBaker"]["widgets_values"][0] == 1024


def test_white_background_becomes_transparent(tmp_path: Path) -> None:
    from PIL import Image

    source = tmp_path / "concepto.png"
    image = Image.new("RGB", (4, 4), (210, 210, 210))
    image.putpixel((1, 1), (40, 30, 20))
    image.save(source)
    dest = tmp_path / "ref.png"
    make_white_background_transparent(source, dest)
    result = Image.open(dest)
    assert result.getpixel((0, 0))[3] == 0
    assert result.getpixel((1, 1))[3] == 255


def test_pipeline_status_reports_missing_models(tmp_path: Path) -> None:
    (tmp_path / "ComfyUI").mkdir()
    status = pipeline_status(tmp_path)
    assert status.hunyuan_ready is False
    assert status.hunyuan_v20_ready is False
    assert status.hunyuan_v21_ready is False
    assert status.texture_ready is False
    text = format_status(status)
    assert "setup-3d.cmd" in text
    assert "Hunyuan3D-2" in text


def test_flood_fill_clears_studio_background_but_keeps_subject(tmp_path: Path) -> None:
    from PIL import Image

    source = tmp_path / "concepto.png"
    image = Image.new("RGB", (8, 8), (180, 180, 182))
    for y in range(2, 6):
        for x in range(2, 6):
            image.putpixel((x, y), (40, 30, 20))
    image.save(source)
    dest = tmp_path / "ref.png"
    make_white_background_transparent(source, dest)
    result = Image.open(dest)
    assert result.getpixel((0, 0))[3] == 0
    assert result.getpixel((3, 3))[3] == 255


def test_resolve_target_height_uses_tipo_default_and_can_keep_source_scale() -> None:
    assert resolve_target_height("prop", None) == 0.8
    assert resolve_target_height("personaje", None) == 1.7
    assert resolve_target_height("prop", 1.2) == 1.2
    assert resolve_target_height("prop", None, keep_source_scale=True) is None


def test_optimize_with_blender_grounds_and_centers_fixture(tmp_path: Path) -> None:
    import pytest
    from glb_inspect import inspect_glb, write_minimal_glb

    blender = find_blender()
    if blender is None:
        pytest.skip("Blender no esta instalado")
    source = write_minimal_glb(tmp_path / "tri.glb", textured=False)
    dest = tmp_path / "tri_ready.glb"
    optimize_with_blender(
        source,
        dest,
        blender=blender,
        target_faces=12,
        remesh=False,
        target_height_m=2.0,
    )
    report = inspect_glb(dest)
    assert dest.is_file()
    assert report["has_geometry"] is True
    assert report["grounded"] is True
    assert report["xy_centered"] is True
    assert report["collision"]["type"] == "box"
    assert report["dimensions"][1] == pytest.approx(2.0, abs=0.05)

    preview_dir = tmp_path / "tri_preview"
    written = preview_with_blender(dest, preview_dir, blender=blender, size=128)
    assert len(written) == 4
    assert all(path.is_file() and path.stat().st_size > 0 for path in written)

    sidecars = export_game_sidecars_with_blender(dest, blender=blender, dest_dir=tmp_path)
    assert sidecars["lod1"].is_file()
    assert sidecars["lod2"].is_file()
    assert sidecars["collision_box"].is_file()
    assert sidecars["collision_convex"].is_file()
    lod1 = inspect_glb(sidecars["lod1"])
    box = inspect_glb(sidecars["collision_box"])
    assert lod1["has_geometry"] is True
    assert box["has_geometry"] is True

    godot = find_godot()
    if godot is not None:
        root = Path(__file__).resolve().parents[1]
        report = validate_with_godot(dest, godot=godot, project_dir=root / "godot_qa")
        assert report["ok"] is True
        assert str(report["summary"]).startswith("godot_ok")
