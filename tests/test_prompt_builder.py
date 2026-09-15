from __future__ import annotations

import pytest

from prompt_builder import PromptRequest, build_prompt


def test_build_pixel_art_miravet_sprite() -> None:
    result = build_prompt(
        PromptRequest(
            sujeto="goblin archer",
            estilo="pixel-art",
            forma="cuadrado",
            ambientacion="miravet",
        )
    )

    assert "pixel art game sprite of goblin archer" in result.prompt
    assert "Sombras de Miravet" in result.prompt
    assert result.width == 1024
    assert result.height == 1024
    assert result.steps == 28
    assert "anti-aliased" in result.negative
    assert "glowing magic" in result.negative


def test_build_retrato_arnau() -> None:
    result = build_prompt(
        PromptRequest(
            sujeto="Arnau de Rocafort",
            estilo="retrato",
            forma="retrato",
            ambientacion="miravet",
            animo="cauteloso y disciplinado",
        )
    )

    assert "dialogue portrait bust of Arnau de Rocafort" in result.prompt
    assert "cauteloso y disciplinado" in result.prompt
    assert result.width == 832
    assert result.height == 1216
    assert "full body" in result.negative


def test_raw_prompt_bypass() -> None:
    result = build_prompt(
        PromptRequest(
            sujeto="ignored",
            estilo="pixel-art",
            raw_prompt="custom prompt only",
        )
    )
    assert result.prompt == "custom prompt only"


def test_unknown_estilo_raises() -> None:
    with pytest.raises(ValueError, match="Estilo desconocido"):
        build_prompt(PromptRequest(sujeto="x", estilo="no-existe"))


def test_build_tortosa_environment() -> None:
    result = build_prompt(
        PromptRequest(
            sujeto="medieval river port at dawn",
            estilo="cinematico",
            forma="16:9",
            ambientacion="tortosa",
        )
    )
    assert "Tortosa river port" in result.prompt
    assert "stone quay" in result.prompt
    assert result.prefix.startswith("gamedev/miravet/tortosa/")


def test_build_logo_miravet() -> None:
    result = build_prompt(
        PromptRequest(
            sujeto="templar red cross with castle silhouette on hill",
            estilo="logo",
            ambientacion="miravet",
        )
    )
    assert "game logo symbol mark" in result.prompt
    assert "no text" in result.prompt.lower() or "no letters" in result.prompt.lower()
    assert result.meta["tipo"] == "logo"


def test_build_monasterio_acuarela() -> None:
    result = build_prompt(
        PromptRequest(
            sujeto="cloister with monks copying manuscripts",
            estilo="acuarela",
            ambientacion="monasterio",
        )
    )
    assert "watercolor" in result.prompt
    assert "scriptorium" in result.prompt or "cloister" in result.prompt
    assert "modern furniture" in result.negative


def test_build_stealth_scene() -> None:
    result = build_prompt(
        PromptRequest(
            sujeto="Arnau hiding near archive room",
            estilo="miravet",
            forma="16:9",
            ambientacion="miravet",
            escena="sigilo",
        )
    )
    assert "stealth game scene" in result.prompt
    assert "shadow" in result.prompt
    assert result.prefix.endswith("/stealth/arnau-hiding-near-archive-room")
    assert result.meta["escena"] == "sigilo"


def test_build_combat_scene() -> None:
    result = build_prompt(
        PromptRequest(
            sujeto="knight defending the gate",
            estilo="cinematico",
            ambientacion="miravet",
            escena="combate",
        )
    )
    assert "sword and shield combat" in result.prompt
    assert "anime action lines" in result.negative
    assert result.meta["escena"] == "combate"
