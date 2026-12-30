"""Tests del asistente interactivo imagen_menu."""

from __future__ import annotations

import io

from imagen_menu import build_imagen_argv, pick_from_menu, style_options


def test_build_imagen_argv_minimal() -> None:
    argv = build_imagen_argv(
        {
            "sujeto": "goblin archer",
            "estilo": "pixel-art",
            "ambientacion": "miravet",
        }
    )
    assert argv == ["-s", "goblin archer", "-e", "pixel-art", "-a", "miravet"]


def test_build_imagen_argv_full() -> None:
    argv = build_imagen_argv(
        {
            "sujeto": "Arnau",
            "estilo": "miravet",
            "ambientacion": "miravet",
            "forma": "16:9",
            "escena": "sigilo",
            "tipo": "entorno",
            "animo": "tenso",
            "paleta": "ocres",
            "extra": "torchlight",
            "semilla": 1307,
            "dry_run": True,
        }
    )
    assert "-s" in argv and "Arnau" in argv
    assert "--escena" in argv and "sigilo" in argv
    assert "--semilla" in argv and "1307" in argv
    assert "--dry-run" in argv


def test_pick_from_menu_default() -> None:
    picked = pick_from_menu(
        "Estilo",
        style_options(),
        default_key="pixel-art",
        input_fn=lambda _: "",
    )
    assert picked == "pixel-art"


def test_pick_from_menu_number() -> None:
    picked = pick_from_menu(
        "Estilo",
        [("a", "A"), ("b", "B")],
        input_fn=lambda _: "2",
    )
    assert picked == "b"


def test_run_asset_3d_cancels_without_subject(tmp_path) -> None:
    from imagen_menu import run_asset_3d

    answers = iter([""])
    code = run_asset_3d(tmp_path, input_fn=lambda _: next(answers))
    assert code == 0


def test_pick_from_menu_skip() -> None:
    picked = pick_from_menu(
        "Escena",
        [("sigilo", "Sigilo")],
        allow_skip=True,
        input_fn=lambda _: "0",
    )
    assert picked is None
