from __future__ import annotations

import json
from pathlib import Path

import pytest

from generar_3d import _args_for_lote_item, _lote_item_key, load_lote


def test_load_lote_accepts_schema_and_bare_list(tmp_path: Path) -> None:
    schema = tmp_path / "schema.json"
    schema.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "assets": [
                    {"sujeto": "cofre de madera medieval", "tipo": "prop", "altura": 0.8},
                    {"imagen": "ref.png", "sin_textura": True},
                ],
            }
        ),
        encoding="utf-8",
    )
    items = load_lote(schema)
    assert len(items) == 2
    assert items[0]["sujeto"] == "cofre de madera medieval"

    bare = tmp_path / "bare.json"
    bare.write_text(json.dumps([{"malla": "asset.glb"}]), encoding="utf-8")
    assert load_lote(bare)[0]["malla"] == "asset.glb"


def test_load_lote_rejects_empty_or_incomplete_items(tmp_path: Path) -> None:
    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"assets": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="assets"):
        load_lote(empty)

    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps([{"tipo": "prop"}]), encoding="utf-8")
    with pytest.raises(ValueError, match="sujeto"):
        load_lote(broken)

    invalid = tmp_path / "invalid.json"
    invalid.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="lote"):
        load_lote(invalid)


def test_lote_item_overrides_cli_defaults() -> None:
    import argparse

    args = argparse.Namespace(
        lote=Path("lote.json"),
        sujeto=None,
        tipo="prop",
        extra="",
        imagen=None,
        malla=None,
        semilla=None,
        modelo="auto",
        altura=None,
        sin_textura=False,
        sin_escala=False,
    )
    item_args = _args_for_lote_item(
        args,
        {"sujeto": "barril", "tipo": "prop", "altura": 1.1, "semilla": 9, "sin_textura": True},
    )
    assert item_args.lote is None
    assert item_args.sujeto == "barril"
    assert item_args.altura == 1.1
    assert item_args.semilla == 9
    assert item_args.sin_textura is True
    assert _lote_item_key(0, {"sujeto": "barril"}) == "0:barril"
