"""Asistente interactivo para generar imagenes sin memorizar flags de imagen.cmd."""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp_utils import ensure_venv, project_root
from prompt_builder import (
    AMBIENTACION_BUNDLES,
    ESCENA_BUNDLES,
    FORM_PRESETS,
    STYLE_BUNDLES,
    PromptRequest,
    build_prompt,
)

FORM_CHOICES = ("cuadrado", "retrato", "panoramico", "16:9", "isometrico")
TIPO_CHOICES = ("sprite", "prop", "retrato", "entorno", "icono", "logo")

AMBIENTACION_LABELS = {
    "neutro": "Neutro (sin lore)",
    "miravet": "Sombras de Miravet — castillo, Ebro, 1307",
    "tortosa": "Puerto medieval de Tortosa",
    "monasterio": "Monasterio — scriptorium, velas, piedra",
}

QUICK_SUBJECTS: tuple[tuple[str, str], ...] = (
    ("Arnau de Rocafort, young Catalan squire", "retrato + miravet"),
    ("templar guard with white mantle and red cross", "retrato + miravet"),
    ("Miravet castle above the Ebro at golden hour", "cinematico + miravet"),
    ("medieval oak castle door with iron studs", "prop + miravet"),
    ("iron banded chest with sealed documents", "prop + miravet"),
    ("half-closed eye suspicion meter", "icono-ui + miravet"),
    ("sealed parchment with red wax seal", "icono-ui + miravet"),
    ("templar red cross with castle silhouette", "logo + miravet"),
    ("river port at dawn with wooden boats", "cinematico + tortosa"),
    ("scriptorium with monks and candles", "acuarela + monasterio"),
    ("Arnau hiding in castle corridor", "sigilo + miravet"),
    ("templar knight blocking with shield", "combate + miravet"),
    ("goblin archer side view", "pixel-art + miravet"),
)


def _read_line(prompt: str, input_fn: Callable[[str], str] = input) -> str:
    try:
        return input_fn(prompt).strip()
    except EOFError:
        return ""


def pick_from_menu(
    title: str,
    options: list[tuple[str, str]],
    *,
    default_key: str | None = None,
    allow_skip: bool = False,
    skip_label: str = "Omitir (valor por defecto)",
    input_fn: Callable[[str], str] = input,
) -> str | None:
    """Elige una opcion numerada. Devuelve la clave o None si se omite."""
    print(f"\n--- {title} ---")
    default_index: int | None = None
    for index, (key, label) in enumerate(options, start=1):
        marker = ""
        if default_key and key == default_key:
            default_index = index
            marker = " [defecto]"
        print(f"  {index}. {label}{marker}")
    if allow_skip:
        print(f"  0. {skip_label}")

    default_hint = f" [{default_index}]" if default_index else ""
    while True:
        raw = _read_line(f"Elige numero{default_hint}: ", input_fn)
        if not raw and default_index is not None:
            return default_key
        if allow_skip and raw in ("0", ""):
            return None
        if not raw and not allow_skip and default_index is not None:
            return default_key
        if not raw:
            print("  Indica un numero.")
            continue
        if not raw.isdigit():
            print("  Escribe solo el numero de la lista.")
            continue
        choice = int(raw)
        if allow_skip and choice == 0:
            return None
        if 1 <= choice <= len(options):
            return options[choice - 1][0]
        print(f"  Opcion invalida. Usa 1-{len(options)}.")


def style_options() -> list[tuple[str, str]]:
    return [(key, bundle["label"]) for key, bundle in STYLE_BUNDLES.items()]


def ambientacion_options() -> list[tuple[str, str]]:
    return [(key, AMBIENTACION_LABELS.get(key, key)) for key in AMBIENTACION_BUNDLES]


def escena_options() -> list[tuple[str, str]]:
    return [(key, bundle["label"]) for key, bundle in ESCENA_BUNDLES.items()]


def form_options() -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    for key in FORM_CHOICES:
        dims = FORM_PRESETS[key]
        items.append((key, f"{key} — {dims['width']}x{dims['height']}"))
    return items


def tipo_options() -> list[tuple[str, str]]:
    labels = {
        "sprite": "Sprite / personaje",
        "prop": "Prop / objeto",
        "retrato": "Retrato busto",
        "entorno": "Entorno / escena",
        "icono": "Icono UI",
        "logo": "Logo / emblema",
    }
    return [(key, labels[key]) for key in TIPO_CHOICES]


def build_imagen_argv(selection: dict[str, Any]) -> list[str]:
    argv: list[str] = ["-s", selection["sujeto"]]
    argv.extend(["-e", selection["estilo"]])
    argv.extend(["-a", selection["ambientacion"]])
    if selection.get("forma"):
        argv.extend(["-f", selection["forma"]])
    if selection.get("escena"):
        argv.extend(["--escena", selection["escena"]])
    if selection.get("tipo"):
        argv.extend(["-t", selection["tipo"]])
    if selection.get("animo"):
        argv.extend(["--animo", selection["animo"]])
    if selection.get("paleta"):
        argv.extend(["--paleta", selection["paleta"]])
    if selection.get("extra"):
        argv.extend(["--extra", selection["extra"]])
    if selection.get("semilla") is not None:
        argv.extend(["--semilla", str(selection["semilla"])])
    if selection.get("dry_run"):
        argv.append("--dry-run")
    return argv


def preview_selection(selection: dict[str, Any]) -> None:
    built = build_prompt(
        PromptRequest(
            sujeto=selection["sujeto"],
            estilo=selection["estilo"],
            forma=selection.get("forma"),
            ambientacion=selection["ambientacion"],
            tipo=selection.get("tipo"),
            animo=selection.get("animo"),
            paleta=selection.get("paleta"),
            escena=selection.get("escena"),
            extra=selection.get("extra") or "",
        )
    )
    print("\n=== Resumen ===")
    print(f"Sujeto:     {selection['sujeto']}")
    print(f"Estilo:     {built.meta['estilo']}")
    print(f"Forma:      {built.meta['forma']}")
    print(f"Ambient.:   {built.meta['ambientacion']}")
    if built.meta.get("escena"):
        print(f"Escena:     {built.meta['escena']}")
    print(f"Tipo:       {built.meta['tipo']}")
    print(f"Resolucion: {built.width}x{built.height} | Steps: {built.steps}")
    print(f"Prefijo:    {built.prefix}")
    if selection.get("semilla") is not None:
        print(f"Semilla:    {selection['semilla']}")
    print(f"\nPrompt:\n{built.prompt}\n")
    print(f"Negativo:\n{built.negative}\n")


def collect_wizard(input_fn: Callable[[str], str] = input) -> dict[str, Any] | None:
    print("\n=== Nueva imagen ===")

    quick = pick_from_menu(
        "Atajo de sujeto (opcional)",
        [(text, hint) for text, hint in QUICK_SUBJECTS],
        allow_skip=True,
        skip_label="Escribir sujeto a mano",
        input_fn=input_fn,
    )
    if quick:
        sujeto = quick
        print(f"  Sujeto: {sujeto}")
    else:
        sujeto = _read_line("\nDescribe que quieres generar: ", input_fn)
        if not sujeto:
            print("Cancelado: hace falta un sujeto.")
            return None

    estilo = pick_from_menu(
        "Estilo visual",
        style_options(),
        default_key="pixel-art",
        input_fn=input_fn,
    )
    assert estilo is not None

    ambientacion = pick_from_menu(
        "Ambientacion / lore",
        ambientacion_options(),
        default_key="miravet",
        input_fn=input_fn,
    )
    assert ambientacion is not None

    escena = pick_from_menu(
        "Escena extra",
        escena_options(),
        allow_skip=True,
        skip_label="Ninguna",
        input_fn=input_fn,
    )

    forma = pick_from_menu(
        "Forma / resolucion",
        form_options(),
        allow_skip=True,
        skip_label="Automatica segun estilo o escena",
        input_fn=input_fn,
    )

    tipo = pick_from_menu(
        "Tipo de encuadre",
        tipo_options(),
        allow_skip=True,
        skip_label="Automatico segun estilo",
        input_fn=input_fn,
    )

    print("\n--- Opciones extra (Enter = omitir) ---")
    animo = _read_line("Animo / mood: ", input_fn) or None
    paleta = _read_line("Paleta de color: ", input_fn) or None
    extra = _read_line("Detalle extra para el prompt: ", input_fn) or None

    seed_raw = _read_line("Semilla fija (Enter = aleatoria): ", input_fn)
    semilla: int | None = None
    if seed_raw:
        if not seed_raw.isdigit():
            print("Semilla invalida, se usara una aleatoria.")
        else:
            semilla = int(seed_raw)

    selection: dict[str, Any] = {
        "sujeto": sujeto,
        "estilo": estilo,
        "ambientacion": ambientacion,
        "escena": escena,
        "forma": forma,
        "tipo": tipo,
        "animo": animo,
        "paleta": paleta,
        "extra": extra,
        "semilla": semilla,
        "dry_run": False,
    }
    preview_selection(selection)

    action = _read_line("Generar ahora? [S]i / [n]o / [v]ista previa solamente: ", input_fn).lower()
    if action in ("n", "no"):
        print("Cancelado.")
        return None
    if action in ("v", "vista", "preview", "dry", "dry-run"):
        selection["dry_run"] = True
    return selection


def run_imagen(argv: list[str], root: Path) -> int:
    python = root / ".venv" / "Scripts" / "python.exe"
    imagen = root / "imagen.py"
    cmd = [str(python), str(imagen), *argv]
    print("\n>>> " + " ".join(f'"{part}"' if " " in part else part for part in cmd))
    return subprocess.call(cmd)


def run_asset_3d(root: Path, input_fn: Callable[[str], str] = input) -> int:
    from mesh_pipeline import TIPO_HINTS, format_status, pipeline_status

    print("\n=== Asset 3D (GLB) ===")
    print(format_status(pipeline_status(root)))
    sujeto = _read_line("\nDescribe el asset 3D: ", input_fn)
    if not sujeto:
        print("Cancelado: hace falta un sujeto.")
        return 0
    tipo = pick_from_menu(
        "Tipo de asset",
        [(key, key) for key in TIPO_HINTS],
        default_key="prop",
        input_fn=input_fn,
    )
    extra = _read_line("Detalle extra (Enter = omitir): ", input_fn)
    modelo = pick_from_menu(
        "Modelo de malla",
        [
            ("auto", "Automatico (2.1 si esta instalado)"),
            ("2.0", "Hunyuan3D-2 — mas ligero, ~6 GB VRAM"),
            ("2.1", "Hunyuan3D 2.1 — geometria mas reciente"),
        ],
        default_key="auto",
        input_fn=input_fn,
    )
    textura = pick_from_menu(
        "Textura",
        [
            ("si", "Si — GameAsset-Tex-4B (albedo 2K; no es PBR completo)"),
            ("no", "No — malla sin textura"),
        ],
        default_key="si",
        input_fn=input_fn,
    )
    from mesh_pipeline import DEFAULT_HEIGHTS_M

    default_height = DEFAULT_HEIGHTS_M.get(tipo or "prop", 0.8)
    altura_raw = _read_line(
        f"Altura en metros (Enter = {default_height}, 0 = escala original): ",
        input_fn,
    )
    seed_raw = _read_line("Semilla fija (Enter = aleatoria): ", input_fn)
    python = root / ".venv" / "Scripts" / "python.exe"
    script = root / "generar_3d.py"
    argv = [str(python), str(script), "--sujeto", sujeto, "--tipo", tipo or "prop"]
    if modelo and modelo != "auto":
        argv.extend(["--modelo", modelo])
    if extra:
        argv.extend(["--extra", extra])
    if textura == "no":
        argv.append("--sin-textura")
    if altura_raw.strip() in {"0", "original"}:
        argv.append("--sin-escala")
    elif altura_raw:
        argv.extend(["--altura", altura_raw])
    if seed_raw.isdigit():
        argv.extend(["--semilla", seed_raw])
    print("\n>>> " + " ".join(f'"{part}"' if " " in part else part for part in argv))
    confirm = _read_line("Generar ahora? [S]i / [n]o: ", input_fn).lower()
    if confirm in ("n", "no"):
        print("Cancelado.")
        return 0
    return subprocess.call(argv)


def run_pack(root: Path, input_fn: Callable[[str], str] = input) -> int:
    seed_raw = _read_line("Semilla para todo el pack (Enter = 1307): ", input_fn)
    seed = seed_raw if seed_raw.isdigit() else "1307"
    pack = root / "imagen-miravet-pack.cmd"
    print(f"\n>>> {pack} {seed}")
    return subprocess.call(["cmd.exe", "/c", str(pack), seed])


def main_menu(input_fn: Callable[[str], str] = input) -> int:
    root = project_root()
    ensure_venv(root)

    while True:
        print("\n========================================")
        print("  Generador de imagenes SDXL y assets 3D")
        print("========================================")
        print("  1. Nueva imagen (asistente paso a paso)")
        print("  2. Pack completo Miravet")
        print("  3. Ver catalogo de estilos y opciones")
        print("  4. Asset 3D (GLB)")
        print("  0. Salir")

        choice = _read_line("\nOpcion: ", input_fn)
        if choice in ("0", "q", "quit", "salir"):
            return 0
        if choice == "1":
            selection = collect_wizard(input_fn)
            if selection:
                code = run_imagen(build_imagen_argv(selection), root)
                if code != 0:
                    return code
            continue
        if choice == "2":
            code = run_pack(root, input_fn)
            if code != 0:
                return code
            continue
        if choice == "3":
            from prompt_builder import list_styles

            list_styles()
            continue
        if choice == "4":
            code = run_asset_3d(root, input_fn)
            if code != 0:
                return code
            continue
        print("Opcion no valida.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Menu interactivo para imagen.cmd")
    parser.add_argument(
        "--once",
        action="store_true",
        help="Ejecuta un solo asistente y sale (sin menu principal).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.once:
        root = project_root()
        ensure_venv(root)
        selection = collect_wizard()
        if not selection:
            raise SystemExit(1)
        raise SystemExit(run_imagen(build_imagen_argv(selection), root))
    raise SystemExit(main_menu())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrumpido.")
        raise SystemExit(130) from None
