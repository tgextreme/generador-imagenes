"""Genera assets opcionales del pack completo Academia (mapa, iconos, compañeros)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GENERATE = ROOT / "generate.cmd"

BG_ANCHOR = (
    "visual novel background, Spanish civil service exam academy, soft painted 2D, "
    "warm cinematic lighting, empty lower third for dialogue UI, no text, no watermark, "
    "high detail, horizontal 16:9"
)

JOBS: list[tuple[str, list[str]]] = [
    (
        "hall_map",
        [
            "--preset",
            "miravet-environment",
            "--prefix",
            "gamedev/academia/bg/hall_map",
            "--seed",
            "88501",
            "--prompt",
            f"{BG_ANCHOR}, isometric illustrated campus map of academy building, "
            "visible wings for library lecture hall gym theater courtyard coach office, "
            "polished floors courtyards corridors, strategic game map style, no characters",
        ],
    ),
    (
        "icon_library",
        [
            "--preset",
            "ui-icon",
            "--prefix",
            "gamedev/academia/icons/library",
            "--seed",
            "88511",
            "--prompt",
            "flat game UI icon of stacked books and scroll, academy library symbol, "
            "teal and purple palette, centered, no text",
        ],
    ),
    (
        "icon_despacho",
        [
            "--preset",
            "ui-icon",
            "--prefix",
            "gamedev/academia/icons/despacho",
            "--seed",
            "88512",
            "--prompt",
            "flat game UI icon of desk lamp and legal book, coach office symbol, green tones, no text",
        ],
    ),
    (
        "icon_lecture",
        [
            "--preset",
            "ui-icon",
            "--prefix",
            "gamedev/academia/icons/lecture",
            "--seed",
            "88513",
            "--prompt",
            "flat game UI icon of lecture podium and projector screen, blue grey palette, no text",
        ],
    ),
    (
        "icon_yard",
        [
            "--preset",
            "ui-icon",
            "--prefix",
            "gamedev/academia/icons/yard",
            "--seed",
            "88514",
            "--prompt",
            "flat game UI icon of park bench and tree, school courtyard symbol, sky blue, no text",
        ],
    ),
    (
        "icon_gym",
        [
            "--preset",
            "ui-icon",
            "--prefix",
            "gamedev/academia/icons/gym",
            "--seed",
            "88515",
            "--prompt",
            "flat game UI icon of clipboard with checkmarks and stopwatch, exam training symbol, red gold, no text",
        ],
    ),
    (
        "icon_theater",
        [
            "--preset",
            "ui-icon",
            "--prefix",
            "gamedev/academia/icons/theater",
            "--seed",
            "88516",
            "--prompt",
            "flat game UI icon of theater masks and stage curtains, purple orange, no text",
        ],
    ),
    (
        "icon_arena",
        [
            "--preset",
            "ui-icon",
            "--prefix",
            "gamedev/academia/icons/arena",
            "--seed",
            "88517",
            "--prompt",
            "flat game UI icon of trophy under spotlight, final exam arena symbol, red gold black, no text",
        ],
    ),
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
    ),
    (
        "mate_elena",
        [
            "--preset",
            "character-portrait",
            "--prefix",
            "gamedev/academia/companions/elena",
            "--seed",
            "88520",
            "--prompt",
            "visual novel portrait bust, young female Spanish opositora student Elena, "
            "shoulder-length brown hair, casual hoodie, friendly smile, patio recreo mood, "
            "painterly illustration, soft daylight, simple blurred courtyard background, no text",
        ],
    ),
    (
        "mate_marcos",
        [
            "--preset",
            "character-portrait",
            "--prefix",
            "gamedev/academia/companions/marcos",
            "--seed",
            "88521",
            "--prompt",
            "visual novel portrait bust, young male Spanish opositor student Marcos, "
            "short curly hair, denim jacket, thoughtful expression, patio recreo mood, "
            "painterly illustration, soft daylight, simple blurred courtyard background, no text",
        ],
    ),
]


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
    for name, args in JOBS:
        run_job(name, args)
    print("\nPack extra generado. Ejecuta publish_all_art.py en academy_web.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
