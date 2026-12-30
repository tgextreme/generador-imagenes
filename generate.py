"""Genera imagenes locales via Comfy MCP (stdio)."""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from mcp_utils import ensure_venv, mcp_server_params, project_root, resolve_project_path, tool_text

DEFAULT_NEGATIVE = (
    "blurry, low quality, watermark, text, logo, distorted, deformed, ugly"
)
MIRAVET_PROMPT = (
    "cinematic wide shot of Miravet castle in Tarragona Catalonia, templar knight "
    "in white mantle with red cross on the riverbank of the Ebro, limestone fortress "
    "on the hill, golden hour, dramatic clouds, medieval Spain, highly detailed, "
    "epic composition"
)
REQUIRED_NODES = ("3", "5", "6", "7", "9")

PRESET_WORKFLOWS: dict[str, str] = {
    "miravet": "workflows/sdxl-miravet-16x9.json",
    "smoke": "workflows/sdxl-smoke-test.json",
}

PRESETS: dict[str, dict[str, Any]] = {
    "pixel-sprite": {
        "prompt": (
            "pixel art game sprite of a fantasy knight, 16-bit retro RPG style, "
            "limited 32-color palette, crisp hard pixels, clean silhouette, "
            "orthographic side view, plain solid white background, centered full body, "
            "single character, game asset"
        ),
        "negative": (
            "blurry, anti-aliased, smooth gradient, photorealistic, 3d render, "
            "realistic lighting, depth of field, watermark, text, logo, "
            "multiple characters, cropped, deformed, ugly, noisy background"
        ),
        "width": 1024,
        "height": 1024,
        "steps": 28,
        "prefix": "gamedev/pixel-sprite",
    },
    "isometric-prop": {
        "prompt": (
            "isometric game asset of a medieval stone well with wooden roof, "
            "2.5D orthographic isometric view, 30-degree angle, clean stylized "
            "illustration, hand-painted texture, soft ambient lighting, "
            "plain neutral gray background, single object centered, game-ready prop"
        ),
        "negative": (
            "perspective distortion, top-down view, side view, photorealistic, "
            "blurry, low quality, watermark, text, logo, multiple objects, "
            "busy background, deformed, ugly"
        ),
        "width": 1024,
        "height": 1024,
        "steps": 26,
        "prefix": "gamedev/isometric",
    },
    "character-portrait": {
        "prompt": (
            "fantasy RPG character portrait bust of an elven mage with silver hair, "
            "painterly digital illustration, expressive face, detailed costume, "
            "dramatic rim lighting, dark vignette background, shoulders and head, "
            "dialogue box portrait, highly detailed"
        ),
        "negative": (
            "full body, wide shot, landscape, blurry, low quality, watermark, "
            "text, logo, multiple faces, cropped head, deformed, ugly, photograph"
        ),
        "width": 832,
        "height": 1216,
        "steps": 24,
        "prefix": "gamedev/portrait",
    },
    "ui-icon": {
        "prompt": (
            "flat game UI icon of a red health potion bottle, centered single symbol, "
            "bold readable silhouette, limited color palette, soft gradient background "
            "circle, mobile game inventory icon style, high contrast, no text"
        ),
        "negative": (
            "photorealistic, 3d render, complex scene, blurry, low quality, "
            "watermark, text, letters, numbers, logo, multiple icons, deformed, ugly"
        ),
        "width": 1024,
        "height": 1024,
        "steps": 22,
        "prefix": "gamedev/ui-icon",
    },
    "miravet-environment": {
        "prompt": (
            "cinematic wide establishing shot of Miravet castle on a limestone hill "
            "above the Ebro river, Tarragona Catalonia Spain, 13th century medieval "
            "fortress with round keep and stone walls, cypress trees, olive groves, "
            "narrow riverbank path, golden hour volumetric light, dramatic clouds, "
            "painterly digital matte painting, moody stealth adventure game background, "
            "atmospheric depth, highly detailed architecture, epic horizontal composition, "
            "no characters"
        ),
        "negative": (
            "blurry, low quality, watermark, text, logo, modern buildings, cars, "
            "anachronistic objects, cartoon, anime, oversaturated, fisheye, "
            "distorted perspective, deformed architecture, ugly, cropped castle, "
            "busy foreground characters, photograph, hdr halos, fantasy magic"
        ),
        "width": 1344,
        "height": 768,
        "steps": 28,
        "prefix": "gamedev/miravet/environment",
    },
    "miravet-npc": {
        "prompt": (
            "dialogue portrait bust of Arnau de Rocafort, young Catalan squire in "
            "the 13th century, short dark hair, weathered linen tunic, leather belt "
            "and pouch with sealed documents, wary disciplined expression, subtle dirt "
            "on face, painterly digital illustration, warm candle rim light, dark "
            "vignette background, shoulders and head, Sombras de Miravet stealth game "
            "NPC portrait, historical realism not fantasy, single face centered"
        ),
        "negative": (
            "full body, wide shot, landscape, multiple faces, helmet covering face, "
            "modern clothing, glowing magic, anime, cartoon, blurry, low quality, "
            "watermark, text, logo, cropped head, deformed, ugly, photograph, "
            "oversaturated, extra limbs, fantasy armor"
        ),
        "width": 832,
        "height": 1216,
        "steps": 24,
        "prefix": "gamedev/miravet/npc",
    },
    "miravet-prop": {
        "prompt": (
            "game-ready medieval prop, heavy oak castle door with iron studs and "
            "rusty ring handle, aged limestone frame, worn wood grain, moss in cracks, "
            "orthographic front view, centered single object, painterly hand-textured "
            "stylized realism, soft neutral studio lighting, plain dark gray background, "
            "Sombras de Miravet stealth game asset, highly detailed"
        ),
        "negative": (
            "room interior, corridor, wide scene, multiple objects, character, hands, "
            "perspective distortion, isometric, top-down, photorealistic product photo, "
            "blurry, low quality, watermark, text, logo, modern hardware, plastic, "
            "deformed, ugly, busy background, cropped object"
        ),
        "width": 1024,
        "height": 1024,
        "steps": 26,
        "prefix": "gamedev/miravet/prop",
    },
    "miravet-stealth-ui": {
        "prompt": (
            "flat stealth game HUD icon of an eye with half-closed lid, visibility and "
            "suspicion meter symbol, bold readable silhouette, limited muted palette "
            "ochre stone gray and dark red accent, soft circular gradient background, "
            "adventure game UI style, centered single icon, high contrast, no text, "
            "no letters"
        ),
        "negative": (
            "photorealistic, 3d render, complex scene, document, parchment, handwriting, "
            "blurry, low quality, watermark, text, letters, numbers, words, logo, "
            "multiple icons, busy background, deformed, ugly, neon colors, "
            "oversaturated"
        ),
        "width": 1024,
        "height": 1024,
        "steps": 22,
        "prefix": "gamedev/miravet/stealth-ui",
    },
    "miravet-guard": {
        "prompt": (
            "dialogue portrait bust of a templar guard, white mantle with red cross, "
            "chainmail coif, stern suspicious face, torchlit stone corridor bokeh, "
            "painterly digital illustration, Sombras de Miravet stealth game NPC "
            "portrait, shoulders and head, historical realism 1307, single face centered"
        ),
        "negative": (
            "full body, wide shot, glowing magic, anime, cartoon, blurry, low quality, "
            "watermark, text, logo, multiple faces, cropped head, deformed, ugly, "
            "photograph, fantasy plate armor, oversaturated"
        ),
        "width": 832,
        "height": 1216,
        "steps": 24,
        "prefix": "gamedev/miravet/guard",
    },
    "miravet-tortosa": {
        "prompt": (
            "cinematic wide shot of medieval Tortosa river port on the Ebro, stone quay, "
            "wooden boats, walled city in background, Crown of Aragon 14th century, "
            "muted earth tones, overcast dramatic sky, painterly environment concept art, "
            "compact game level vista, Sombras de Miravet, no modern elements"
        ),
        "negative": (
            "blurry, low quality, watermark, text, logo, modern buildings, cars, "
            "anachronistic objects, cartoon, anime, oversaturated, fantasy magic, "
            "deformed architecture, ugly, photograph"
        ),
        "width": 1344,
        "height": 768,
        "steps": 28,
        "prefix": "gamedev/miravet/tortosa",
    },
    "miravet-logo": {
        "prompt": (
            "game logo symbol mark, stylized templar red cross integrated with castle "
            "silhouette on hill, dark moody background, legible at small size, medieval "
            "historical drama Sombras de Miravet, minimal high contrast emblem, "
            "no text, no letters, centered composition"
        ),
        "negative": (
            "readable text, letters, words, watermark, blurry, low quality, photorealistic, "
            "complex scene, multiple logos, busy background, neon colors, cartoon, "
            "oversaturated, deformed"
        ),
        "width": 1024,
        "height": 1024,
        "steps": 26,
        "prefix": "gamedev/miravet/logo",
    },
}


def _validate_template(workflow: dict[str, Any]) -> None:
    missing = [node_id for node_id in REQUIRED_NODES if node_id not in workflow]
    if missing:
        raise ValueError(f"Plantilla incompatible: faltan nodos {missing}")


def _apply_overrides(workflow: dict[str, Any], overrides: dict[str, Any]) -> None:
    _validate_template(workflow)
    workflow["3"]["inputs"]["seed"] = overrides["seed"]
    workflow["3"]["inputs"]["steps"] = overrides["steps"]
    workflow["5"]["inputs"]["width"] = overrides["width"]
    workflow["5"]["inputs"]["height"] = overrides["height"]
    workflow["6"]["inputs"]["text"] = overrides["prompt"]
    workflow["7"]["inputs"]["text"] = overrides["negative"]
    workflow["9"]["inputs"]["filename_prefix"] = overrides["prefix"]


def _patch_seed(workflow: dict[str, Any], seed: int) -> None:
    _validate_template(workflow)
    workflow["3"]["inputs"]["seed"] = seed


def _prepare_workflow(
    template: Path,
    *,
    preset: str,
    prompt: str,
    negative: str,
    width: int,
    height: int,
    seed: int,
    steps: int,
    prefix: str,
) -> Path:
    workflow = json.loads(template.read_text(encoding="utf-8"))
    _apply_overrides(
        workflow,
        {
            "prompt": prompt,
            "negative": negative,
            "width": width,
            "height": height,
            "seed": seed,
            "steps": steps,
            "prefix": prefix,
        },
    )

    generated_dir = template.parent / ".generated"
    generated_dir.mkdir(exist_ok=True)
    out_path = generated_dir / f"{preset}-run-{seed}.json"
    out_path.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
    return out_path


def _resolve_options(args: argparse.Namespace, root: Path) -> tuple[Path, int | None]:
    if args.workflow is not None:
        workflow_path = resolve_project_path(args.workflow, root)
        if not workflow_path.is_file():
            raise SystemExit(f"No existe el workflow: {workflow_path}")
        seed = args.seed
        if seed is not None:
            workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
            _patch_seed(workflow, seed)
            generated_dir = workflow_path.parent / ".generated"
            generated_dir.mkdir(exist_ok=True)
            patched = generated_dir / f"workflow-seed-{seed}.json"
            patched.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
            workflow_path = patched
        return workflow_path, seed

    if args.preset in PRESET_WORKFLOWS and not args.use_template:
        workflow_path = resolve_project_path(Path(PRESET_WORKFLOWS[args.preset]), root)
        if not workflow_path.is_file():
            raise SystemExit(f"No existe el preset workflow: {workflow_path}")
        seed = args.seed if args.seed is not None else random.randint(1, 2_000_000_000)
        if args.seed is not None:
            workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
            _patch_seed(workflow, seed)
            generated_dir = workflow_path.parent / ".generated"
            generated_dir.mkdir(exist_ok=True)
            patched = generated_dir / f"{args.preset}-seed-{seed}.json"
            patched.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
            workflow_path = patched
        return workflow_path, seed

    if args.preset not in PRESETS:
        raise SystemExit(f"Preset desconocido: {args.preset}")

    preset = PRESETS[args.preset]
    template = resolve_project_path(args.template, root)
    if not template.is_file():
        raise SystemExit(f"No existe la plantilla: {template}")

    prompt = args.prompt if args.prompt is not None else preset["prompt"]
    negative = args.negative if args.negative is not None else preset["negative"]
    width = args.width if args.width is not None else preset["width"]
    height = args.height if args.height is not None else preset["height"]
    steps = args.steps if args.steps is not None else preset["steps"]
    prefix = args.prefix if args.prefix is not None else preset["prefix"]
    seed = args.seed if args.seed is not None else random.randint(1, 2_000_000_000)

    workflow_path = _prepare_workflow(
        template,
        preset=args.preset,
        prompt=prompt,
        negative=negative,
        width=width,
        height=height,
        seed=seed,
        steps=steps,
        prefix=prefix,
    )
    return workflow_path, seed


def unwrap_exception(exc: BaseException) -> BaseException:
    current: BaseException = exc
    while isinstance(current, BaseExceptionGroup) and current.exceptions:
        current = current.exceptions[0]
    return current


async def generate(workflow: Path, *, timeout_seconds: float) -> dict:
    server = mcp_server_params()

    try:
        async with stdio_client(server) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                info = await session.call_tool("server_info", {})
                if info.is_error:
                    raise RuntimeError(f"server_info fallo: {tool_text(info)}")
                payload = tool_text(info)
                if '"running": false' in payload or '"running":false' in payload:
                    raise RuntimeError(
                        "ComfyUI no esta arrancado. Ejecuta .\\start-comfy.cmd primero."
                    )

                validation = await session.call_tool(
                    "validate_workflow",
                    {"workflow_path": str(workflow.resolve())},
                )
                if validation.is_error:
                    raise RuntimeError(f"Validacion fallida: {tool_text(validation)}")

                result = await session.call_tool(
                    "run_workflow",
                    {
                        "workflow_path": str(workflow.resolve()),
                        "wait": True,
                        "timeout_seconds": timeout_seconds,
                    },
                )
                if result.is_error:
                    detail = tool_text(result)
                    structured = getattr(result, "structuredContent", None) or getattr(result, "structured_content", None)
                    if structured:
                        detail = f"{detail}\n{structured}"
                    raise RuntimeError(f"Generacion fallida: {detail}")

                payload = tool_text(result)
                try:
                    return json.loads(payload)
                except json.JSONDecodeError:
                    return {"raw": payload}
    except BaseExceptionGroup as group:
        inner = unwrap_exception(group)
        if isinstance(inner, RuntimeError):
            raise inner from None
        raise RuntimeError(str(inner)) from None


def _parse_args() -> argparse.Namespace:
    root = project_root()
    preset_choices = tuple(dict.fromkeys([*PRESET_WORKFLOWS.keys(), *PRESETS.keys()]))
    parser = argparse.ArgumentParser(
        description="Genera imagenes SDXL locales con Comfy MCP",
    )
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="Lista presets disponibles y sale",
    )
    parser.add_argument(
        "--preset",
        choices=preset_choices,
        default="miravet",
        help="Preset de workflow o plantilla",
    )
    parser.add_argument("--prompt", default=None, help="Prompt positivo")
    parser.add_argument("--negative", default=None, help="Prompt negativo")
    parser.add_argument("--width", type=int, default=None, help="Ancho en pixeles")
    parser.add_argument("--height", type=int, default=None, help="Alto en pixeles")
    parser.add_argument("--seed", type=int, default=None, help="Semilla aleatoria")
    parser.add_argument("--steps", type=int, default=None, help="Pasos del sampler")
    parser.add_argument(
        "--prefix",
        default=None,
        help="Prefijo de archivo en ComfyUI/output/",
    )
    parser.add_argument(
        "--template",
        type=Path,
        default=Path("workflows/sdxl-template.json"),
        help="Plantilla SDXL base para presets de gamedev",
    )
    parser.add_argument(
        "--workflow",
        type=Path,
        default=None,
        help="Workflow fijo (ignora preset salvo --seed)",
    )
    parser.add_argument(
        "--use-template",
        action="store_true",
        help="Fuerza plantilla aunque exista workflow fijo para el preset",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=600.0,
        help="Segundos maximos de espera",
    )
    return parser.parse_args()


def _print_presets() -> None:
    print("Presets de workflow fijo:")
    for name, path in PRESET_WORKFLOWS.items():
        print(f"  {name}: {path}")
    print("\nPresets de plantilla SDXL:")
    for name, preset in PRESETS.items():
        print(
            f"  {name}: {preset['width']}x{preset['height']}, "
            f"{preset['steps']} steps -> {preset['prefix']}/"
        )


def main() -> None:
    root = project_root()
    args = _parse_args()

    if args.list_presets:
        _print_presets()
        return

    ensure_venv(root)

    if args.workflow and args.preset != "miravet":
        print(
            "Aviso: --workflow ignora --preset salvo --seed.",
            file=sys.stderr,
        )

    workflow_path, seed = _resolve_options(args, root)
    print(f"Preset: {args.preset}")
    print(f"Workflow: {workflow_path}")
    if seed is not None:
        print(f"Seed: {seed}")

    result = asyncio.run(generate(workflow_path, timeout_seconds=args.timeout))
    print(json.dumps(result, indent=2, ensure_ascii=False))

    outputs = result.get("outputs") or []
    if outputs:
        print("\nImagenes generadas:")
        for path in outputs:
            print(f"  {path}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except BaseExceptionGroup as group:
        raise SystemExit(str(unwrap_exception(group))) from None
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
