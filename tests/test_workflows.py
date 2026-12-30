from __future__ import annotations

import json
from pathlib import Path

import pytest

import generate


@pytest.mark.parametrize(
    "relative_path",
    [
        "workflows/sdxl-template.json",
        "workflows/sdxl-smoke-test.json",
        "workflows/sdxl-miravet-16x9.json",
    ],
)
def test_workflow_files_are_valid_sdxl_graphs(relative_path: str) -> None:
    root = Path(__file__).resolve().parents[1]
    workflow = json.loads((root / relative_path).read_text(encoding="utf-8"))

    generate._validate_template(workflow)
    assert workflow["4"]["inputs"]["ckpt_name"] == "sd_xl_base_1.0.safetensors"
    assert workflow["5"]["inputs"]["width"] % 8 == 0
    assert workflow["5"]["inputs"]["height"] % 8 == 0


def test_hy3d_workflow_has_required_nodes() -> None:
    root = Path(__file__).resolve().parents[1]
    workflow = json.loads((root / "workflows" / "hy3d-v21-api.json").read_text(encoding="utf-8"))
    for node_id in ("1", "2", "6", "9", "10"):
        assert node_id in workflow
    assert workflow["2"]["inputs"]["ckpt_name"] == "hunyuan_3d_v2.1.safetensors"
    assert workflow["9"]["class_type"] == "SaveGLB"


def test_gameasset_tex_workflow_has_texture_nodes() -> None:
    root = Path(__file__).resolve().parents[1]
    workflow = json.loads((root / "workflows" / "gameasset-tex-4b.json").read_text(encoding="utf-8"))
    by_type = {node["type"]: node for node in workflow["nodes"]}
    assert "UTXUnwrapMeshUVV25" in by_type
    assert "UTXFastSurfaceTextureBaker" in by_type
    assert by_type["UTXFastSurfaceTextureBaker"]["widgets_values"][0] == 2048
    assert by_type["UTXGenerateTextureViewsV23"]["widgets_values"][3] == "albedo"
    baker_inputs = {item["name"]: item.get("link") for item in by_type["UTXFastSurfaceTextureBaker"]["inputs"]}
    assert baker_inputs["albedo_setup"] is not None
    assert baker_inputs["mr_setup"] is None
    assert baker_inputs["mr_views"] is None
    assert "SaveGLB" in by_type
    assert "Generador3DCompatPatch" in by_type


def test_hy3d_v20_workflow_has_required_nodes() -> None:
    root = Path(__file__).resolve().parents[1]
    workflow = json.loads((root / "workflows" / "hy3d-v20-api.json").read_text(encoding="utf-8"))
    for node_id in ("1", "2", "6", "9", "10"):
        assert node_id in workflow
    assert workflow["2"]["inputs"]["ckpt_name"] == "hunyuan3d-dit-v2_fp16.safetensors"
    assert workflow["5"]["inputs"]["resolution"] == 3072
    assert workflow["6"]["inputs"]["cfg"] == 8.0
    assert workflow["9"]["class_type"] == "SaveGLB"
