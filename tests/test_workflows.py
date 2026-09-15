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
