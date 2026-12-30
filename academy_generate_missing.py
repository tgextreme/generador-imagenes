"""Genera en cascada solo los assets Academia que aún no existen en Comfy output."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GENERATE = ROOT / "generate.cmd"
COMFY = ROOT / "ComfyUI" / "output" / "gamedev" / "academia"
STATIC_ICONS = (
    ROOT.parent / "preparador oposiciones" / "academy_web" / "static" / "ui" / "icons"
)

PORTRAIT_ANCHOR = (
    "visual novel portrait bust, Spanish civil service academy teacher, "
    "painterly digital illustration, soft daylight, simple blurred academy background, "
    "shoulders and head, single face centered, highly detailed, no text"
)

JOBS: list[tuple[str, list[str], Path]] = [
    (
        "icon_secretaria",
        [
            "--preset",
            "ui-icon",
            "--prefix",
            "gamedev/academia/icons/secretaria",
            "--seed",
            "88518",
            "--prompt",
            "flat game UI icon of reception bell counter and clipboard checklist, "
            "academy secretary office symbol, slate blue and silver palette, centered, no text",
        ],
        COMFY / "icons" / "secretaria_00001_.png",
    ),
    (
        "bg_secretaria",
        [
            "--preset",
            "miravet-environment",
            "--prefix",
            "gamedev/academia/bg/secretaria",
            "--seed",
            "88519",
            "--prompt",
            "visual novel background, academy secretary reception office, counter desk, "
            "notice board with schedules, soft slate blue and warm wood tones, "
            "empty lower third for dialogue UI, soft painted 2D, no characters, no text, 16:9",
        ],
        COMFY / "bg" / "secretaria_00001_.png",
    ),
    (
        "prof_const",
        [
            "--preset",
            "character-portrait",
            "--prefix",
            "gamedev/academia/teachers/prof_const",
            "--seed",
            "88530",
            "--prompt",
            f"{PORTRAIT_ANCHOR}, mature male constitutional law professor, "
            "grey hair, navy blazer, holding constitution book, calm authoritative expression",
        ],
        COMFY / "teachers" / "prof_const_00001_.png",
    ),
    (
        "prof_admin",
        [
            "--preset",
            "character-portrait",
            "--prefix",
            "gamedev/academia/teachers/prof_admin",
            "--seed",
            "88531",
            "--prompt",
            f"{PORTRAIT_ANCHOR}, male administrative law professor, glasses, "
            "folder and pen, green grey tones, professional approachable",
        ],
        COMFY / "teachers" / "prof_admin_00001_.png",
    ),
    (
        "prof_tic",
        [
            "--preset",
            "character-portrait",
            "--prefix",
            "gamedev/academia/teachers/prof_tic",
            "--seed",
            "88532",
            "--prompt",
            f"{PORTRAIT_ANCHOR}, female informatics professor, short hair, "
            "casual smart shirt, subtle laptop glow, friendly technical teacher",
        ],
        COMFY / "teachers" / "prof_tic_00001_.png",
    ),
    (
        "prof_office",
        [
            "--preset",
            "character-portrait",
            "--prefix",
            "gamedev/academia/teachers/prof_office",
            "--seed",
            "88533",
            "--prompt",
            f"{PORTRAIT_ANCHOR}, female office skills professor, tablet and stylus, "
            "warm smile, business casual blouse",
        ],
        COMFY / "teachers" / "prof_office_00001_.png",
    ),
    (
        "prof_psico",
        [
            "--preset",
            "character-portrait",
            "--prefix",
            "gamedev/academia/teachers/prof_psico",
            "--seed",
            "88534",
            "--prompt",
            f"{PORTRAIT_ANCHOR}, male psychotechnical trainer, puzzle cubes motif, "
            "charcoal jacket, encouraging analytical expression",
        ],
        COMFY / "teachers" / "prof_psico_00001_.png",
    ),
    (
        "secretaria_npc",
        [
            "--preset",
            "character-portrait",
            "--prefix",
            "gamedev/academia/companions/secretaria",
            "--seed",
            "88535",
            "--prompt",
            "visual novel portrait bust, female academy secretary receptionist, "
            "professional cardigan, headset, welcoming smile, slate blue accents, "
            "painterly illustration, soft office background blur, no text",
        ],
        COMFY / "companions" / "secretaria_00001_.png",
    ),
]


def _secretaria_icon_is_placeholder() -> bool:
    icon = STATIC_ICONS / "secretaria.webp"
    despacho = STATIC_ICONS / "despacho.webp"
    if not icon.is_file() or not despacho.is_file():
        return True
    return icon.read_bytes() == despacho.read_bytes()


def needs_job(name: str, marker: Path) -> bool:
    if marker.is_file():
        return False
    if name == "icon_secretaria" and not _secretaria_icon_is_placeholder():
        return False
    return True


def run_job(name: str, args: list[str]) -> None:
    cmd = [str(GENERATE), *args]
    print(f"\n=== {name} ===")
    result = subprocess.run(cmd, cwd=ROOT, shell=False)
    if result.returncode != 0:
        raise SystemExit(f"Fallo {name} (code {result.returncode})")


def main() -> int:
    if not GENERATE.is_file():
        print(f"No existe {GENERATE}", file=sys.stderr)
        return 1
    pending = [(name, args, marker) for name, args, marker in JOBS if needs_job(name, marker)]
    if not pending:
        print("Nada pendiente en Comfy/static (icono secretaría incluido).")
        return 0
    print(f"Generando {len(pending)} asset(s) en cascada…")
    for name, args, _marker in pending:
        run_job(name, args)
    print("\nListo. Ejecuta publish_all_art.py en preparador oposiciones.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
