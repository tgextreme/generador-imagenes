"""Genera imagenes SDXL ensamblando prompts desde flags en espanol."""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from pathlib import Path

import generate
from mcp_utils import ensure_venv, project_root, resolve_project_path
from prompt_builder import PromptRequest, build_prompt, list_styles


def _add_bilingual(
    parser: argparse.ArgumentParser,
    spanish: str,
    english: str,
    dest: str,
    *args,
    **kwargs,
) -> None:
    parser.add_argument(spanish, english, dest=dest, *args, **kwargs)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="imagen",
        description=(
            "Genera imagenes SDXL componiendo el prompt desde estilo, forma, "
            "ambientacion y sujeto. Usa Comfy MCP (requiere ComfyUI en :8188)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  imagen --sujeto "goblin archer" --estilo pixel-art --forma cuadrado
  imagen -s "Arnau de Rocafort" -e retrato -f retrato --ambientacion miravet
  imagen -s "pozo de piedra" --estilo isometrico --paleta "tierra y musgo"
  imagen -s "pergamino sellado" --estilo icono-ui --ambientacion miravet
  imagen -s "castillo al atardecer" --estilo cinematico --forma 16:9 --dry-run
        """,
    )

    content = parser.add_argument_group("contenido")
    _add_bilingual(
        content,
        "--sujeto",
        "--subject",
        "sujeto",
        "-s",
        metavar="TEXTO",
        help="Sujeto principal (personaje, objeto, escena).",
    )
    _add_bilingual(
        content,
        "--estilo",
        "--style",
        "estilo",
        "-e",
        default="pixel-art",
        metavar="NOMBRE",
        help="Estilo visual: pixel-art, isometrico, retrato, icono-ui, cinematico, prop, miravet, acuarela, logo.",
    )
    _add_bilingual(
        content,
        "--forma",
        "--form",
        "forma",
        "-f",
        default=None,
        metavar="NOMBRE",
        help="Forma: cuadrado, retrato, panoramico, 16:9, isometrico.",
    )
    _add_bilingual(
        content,
        "--ambientacion",
        "--setting",
        "ambientacion",
        "-a",
        default="neutro",
        metavar="NOMBRE",
        help="Mundo o lore: neutro, miravet, tortosa, monasterio.",
    )
    _add_bilingual(
        content,
        "--tipo",
        "--type",
        "tipo",
        "-t",
        default=None,
        metavar="NOMBRE",
        help="Encuadre: sprite, prop, retrato, entorno, icono (opcional; se infiere del estilo).",
    )
    _add_bilingual(
        content,
        "--animo",
        "--mood",
        "animo",
        default=None,
        metavar="TEXTO",
        help="Ambiente emocional. Ej: 'tenso y sombrio'.",
    )
    content.add_argument(
        "--paleta",
        default=None,
        metavar="TEXTO",
        help="Paleta de color. Ej: 'ocres piedra y rojo templario'.",
    )
    content.add_argument(
        "--escena",
        default=None,
        metavar="NOMBRE",
        help="Capa de escena: sigilo, combate.",
    )
    content.add_argument(
        "--extra",
        default="",
        metavar="TEXTO",
        help="Fragmentos extra para el prompt positivo.",
    )
    content.add_argument(
        "--prompt",
        default=None,
        help="Prompt positivo crudo (omite ensamblado estructurado).",
    )

    neg = parser.add_argument_group("negativo")
    _add_bilingual(
        neg,
        "--negativo-extra",
        "--negative-extra",
        "negativo_extra",
        default="",
        metavar="TEXTO",
        help="Terminos extra a excluir.",
    )
    neg.add_argument(
        "--negativo",
        default=None,
        help="Reemplaza por completo el prompt negativo.",
    )

    gen = parser.add_argument_group("generacion")
    _add_bilingual(gen, "--semilla", "--seed", "semilla", type=int, default=None, help="Semilla aleatoria.")
    _add_bilingual(gen, "--pasos", "--steps", "pasos", type=int, default=None, help="Pasos del sampler.")
    _add_bilingual(gen, "--ancho", "--width", "ancho", type=int, default=None, help="Ancho en pixeles.")
    _add_bilingual(gen, "--alto", "--height", "alto", type=int, default=None, help="Alto en pixeles.")
    _add_bilingual(
        gen,
        "--prefijo",
        "--prefix",
        "prefijo",
        default=None,
        help="Prefijo en ComfyUI/output/.",
    )
    gen.add_argument(
        "--timeout",
        type=float,
        default=600.0,
        help="Segundos maximos de espera.",
    )

    util = parser.add_argument_group("utilidades")
    util.add_argument(
        "--list-estilos",
        action="store_true",
        help="Lista estilos, formas y ambientaciones.",
    )
    util.add_argument(
        "--dry-run",
        action="store_true",
        help="Muestra prompt y parametros sin generar.",
    )

    return parser.parse_args()


def _args_to_request(args: argparse.Namespace) -> PromptRequest:
    if not args.sujeto and not args.prompt:
        raise SystemExit("Indica --sujeto o --prompt.")

    if args.prompt and args.sujeto:
        print("Aviso: --prompt ignora --sujeto y partes estructuradas.", file=sys.stderr)

    return PromptRequest(
        sujeto=args.sujeto or "scene",
        estilo=args.estilo,
        forma=args.forma,
        ambientacion=args.ambientacion,
        tipo=args.tipo,
        animo=args.animo,
        paleta=args.paleta,
        escena=args.escena,
        extra=args.extra or "",
        negativo_extra=args.negativo_extra or "",
        pasos=args.pasos,
        prefix=args.prefijo,
        raw_prompt=args.prompt,
        raw_negative=args.negativo,
    )


def main() -> None:
    args = parse_args()

    if args.list_estilos:
        list_styles()
        return

    root = project_root()
    ensure_venv(root)

    built = build_prompt(_args_to_request(args))
    width = args.ancho or built.width
    height = args.alto or built.height
    seed = args.semilla or random.randint(1, 2_000_000_000)

    print(f"Estilo: {built.meta['estilo']} | Forma: {built.meta['forma']} | Tipo: {built.meta['tipo']}", end="")
    if built.meta.get("escena"):
        print(f" | Escena: {built.meta['escena']}", end="")
    print()
    print(f"Resolucion: {width}x{height} | Steps: {built.steps} | Seed: {seed}")
    print(f"Prefijo: {built.prefix}")
    print(f"\nPrompt:\n{built.prompt}\n")
    print(f"Negativo:\n{built.negative}\n")

    if args.dry_run:
        return

    template = resolve_project_path(Path("workflows/sdxl-template.json"), root)
    preset_slug = f"imagen-{built.meta['estilo']}-{seed}"
    workflow_path = generate._prepare_workflow(
        template,
        preset=preset_slug,
        prompt=built.prompt,
        negative=built.negative,
        width=width,
        height=height,
        seed=seed,
        steps=built.steps,
        prefix=built.prefix,
    )

    result = asyncio.run(generate.generate(workflow_path, timeout_seconds=args.timeout))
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
    except (ValueError, SystemExit) as exc:
        if isinstance(exc, SystemExit):
            raise
        raise SystemExit(str(exc)) from None
