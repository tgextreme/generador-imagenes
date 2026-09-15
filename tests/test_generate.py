from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest

import generate
from mcp_utils import resolve_project_path


@pytest.fixture
def root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def template_workflow(root: Path) -> dict:
    path = root / "workflows" / "sdxl-template.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_apply_overrides_updates_nodes(template_workflow: dict) -> None:
    generate._apply_overrides(
        template_workflow,
        {
            "seed": 42,
            "steps": 12,
            "width": 832,
            "height": 1216,
            "prompt": "test prompt",
            "negative": "test negative",
            "prefix": "tests/output",
        },
    )

    assert template_workflow["3"]["inputs"]["seed"] == 42
    assert template_workflow["3"]["inputs"]["steps"] == 12
    assert template_workflow["5"]["inputs"]["width"] == 832
    assert template_workflow["5"]["inputs"]["height"] == 1216
    assert template_workflow["6"]["inputs"]["text"] == "test prompt"
    assert template_workflow["7"]["inputs"]["text"] == "test negative"
    assert template_workflow["9"]["inputs"]["filename_prefix"] == "tests/output"


def test_validate_template_rejects_missing_nodes(template_workflow: dict) -> None:
    del template_workflow["6"]
    with pytest.raises(ValueError, match="faltan nodos"):
        generate._validate_template(template_workflow)


def test_resolve_options_uses_fixed_workflow_for_smoke(root: Path) -> None:
    args = argparse.Namespace(
        workflow=None,
        preset="smoke",
        use_template=False,
        seed=123,
        prompt=None,
        negative=None,
        width=None,
        height=None,
        steps=None,
        prefix=None,
        template=Path("workflows/sdxl-template.json"),
    )

    workflow_path, seed = generate._resolve_options(args, root)

    assert seed == 123
    assert workflow_path.name == "smoke-seed-123.json"
    payload = json.loads(workflow_path.read_text(encoding="utf-8"))
    assert payload["3"]["inputs"]["seed"] == 123


def test_resolve_options_builds_gamedev_preset(root: Path) -> None:
    args = argparse.Namespace(
        workflow=None,
        preset="ui-icon",
        use_template=False,
        seed=555,
        prompt=None,
        negative=None,
        width=None,
        height=None,
        steps=None,
        prefix=None,
        template=Path("workflows/sdxl-template.json"),
    )

    workflow_path, seed = generate._resolve_options(args, root)

    assert seed == 555
    payload = json.loads(workflow_path.read_text(encoding="utf-8"))
    assert payload["5"]["inputs"]["width"] == 1024
    assert payload["9"]["inputs"]["filename_prefix"] == "gamedev/ui-icon"
    assert "health potion" in payload["6"]["inputs"]["text"]


def test_resolve_options_builds_miravet_npc_preset(root: Path) -> None:
    args = argparse.Namespace(
        workflow=None,
        preset="miravet-npc",
        use_template=False,
        seed=1307,
        prompt=None,
        negative=None,
        width=None,
        height=None,
        steps=None,
        prefix=None,
        template=Path("workflows/sdxl-template.json"),
    )

    workflow_path, seed = generate._resolve_options(args, root)

    assert seed == 1307
    payload = json.loads(workflow_path.read_text(encoding="utf-8"))
    assert payload["5"]["inputs"]["width"] == 832
    assert "Arnau de Rocafort" in payload["6"]["inputs"]["text"]
    assert payload["9"]["inputs"]["filename_prefix"] == "gamedev/miravet/npc"


def test_resolve_project_path_relative_to_root(root: Path) -> None:
    resolved = resolve_project_path(Path("workflows/sdxl-template.json"), root)
    assert resolved == root / "workflows" / "sdxl-template.json"
