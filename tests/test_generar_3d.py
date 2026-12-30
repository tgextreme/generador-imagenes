from __future__ import annotations

import json
from pathlib import Path

from mesh_pipeline import (
    build_concept_prompt,
    format_status,
    pipeline_status,
    prepare_hy3d_workflow,
    prepare_texture_workflow,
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


def test_pipeline_status_reports_missing_models(tmp_path: Path) -> None:
    (tmp_path / "ComfyUI").mkdir()
    status = pipeline_status(tmp_path)
    assert status.hunyuan_ready is False
    assert status.texture_ready is False
    text = format_status(status)
    assert "setup-3d.cmd" in text
