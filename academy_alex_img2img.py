"""Regenera expresiones de Álex (academia oposiciones) desde retrato neutral con img2img."""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
from pathlib import Path

from generate import generate, project_root

NEGATIVE = (
    "blurry, low quality, watermark, text, logo, deformed, multiple faces, "
    "different person, anime, chibi, nsfw, cropped head"
)
BASE = (
    "visual novel portrait bust, male study coach Alex, short dark hair, "
    "smart casual navy blazer, character-id alex-coach-academia-oposiciones, "
    "same person as reference image, painterly digital illustration, soft rim light, "
    "dark teal gradient background, shoulders and head, single face centered, highly detailed"
)

EXPRESSIONS: dict[str, tuple[int, str]] = {
    "think": (88442, "thoughtful expression, hand near chin, slight frown, thinking"),
    "praise": (88443, "warm proud smile, encouraging praise expression"),
    "strict": (88444, "serious strict expression, firm gaze, slightly furrowed brow"),
    "scroll": (88445, "reading a document, eyes on paper, focused studious expression"),
}


def _prepare_workflow(
    template: Path,
    *,
    name: str,
    seed: int,
    prompt: str,
    ref_filename: str,
    denoise: float,
) -> Path:
    workflow = json.loads(template.read_text(encoding="utf-8"))
    workflow["3"]["inputs"]["seed"] = seed
    workflow["3"]["inputs"]["denoise"] = denoise
    workflow["6"]["inputs"]["text"] = prompt
    workflow["7"]["inputs"]["text"] = NEGATIVE
    workflow["9"]["inputs"]["filename_prefix"] = f"gamedev/academia/alex/{name}_i2i"
    workflow["11"]["inputs"]["image"] = ref_filename
    out_dir = template.parent / ".generated"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"academy-alex-{name}-img2img.json"
    out_path.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
    return out_path


async def main() -> int:
    root = project_root()
    template = root / "workflows" / "sdxl-img2img-portrait.json"
    if not template.is_file():
        print(f"No existe plantilla img2img: {template}", file=sys.stderr)
        return 1

    ref_src = root / "ComfyUI" / "output" / "gamedev" / "academia" / "alex_00001_.png"
    if not ref_src.is_file():
        print(f"Falta retrato neutral: {ref_src}", file=sys.stderr)
        return 1

    ref_name = "alex_coach_ref.png"
    ref_dst = root / "ComfyUI" / "input" / ref_name
    shutil.copy2(ref_src, ref_dst)
    print(f"Referencia: {ref_dst}")

    outputs: list[str] = []
    for name, (seed, extra) in EXPRESSIONS.items():
        prompt = f"{BASE}, {extra}"
        workflow_path = _prepare_workflow(
            template,
            name=name,
            seed=seed,
            prompt=prompt,
            ref_filename=ref_name,
            denoise=0.38,
        )
        print(f"--- {name} (seed {seed}) ---")
        result = await generate(workflow_path, timeout_seconds=180.0)
        for path in result.get("outputs", []):
            outputs.append(str(path))
            print(path)

    print("\nListo. Convierte a WebP en academy_web/static/chars/alex/")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
