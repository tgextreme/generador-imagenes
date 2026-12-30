"""Genera assets 3D locales: concepto SDXL, malla Hunyuan3D y textura opcional."""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import shutil
import sys
from pathlib import Path

import generate
from glb_inspect import (
    finalize_asset_sidecars,
    format_qa_summary,
    inspect_glb,
    record_review,
    validate_glb_structure,
)
from mcp_utils import ensure_venv, project_root, resolve_project_path
from mesh_pipeline import (
    DEFAULT_TEXTURE_RES,
    HY3D_MODELS,
    TEXTURE_RES_CHOICES,
    PipelineStatus,
    build_concept_prompt,
    copy_to_comfy_input,
    export_game_sidecars_with_blender,
    extract_output_paths,
    find_godot,
    format_status,
    hy3d_default_steps,
    hy3d_model_ready,
    hy3d_workflow_path,
    newest_file,
    optimize_with_blender,
    pipeline_status,
    preview_with_blender,
    prepare_hy3d_workflow,
    prepare_texture_workflow,
    resolve_hy3d_model,
    resolve_target_height,
    validate_with_godot,
)

TIPO_CHOICES = ("prop", "personaje", "edificio", "vehiculo", "arma")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="generar-3d",
        description=(
            "Genera un asset 3D local (GLB) con SDXL + Hunyuan3D-2 o 2.1. "
            "Si GameAsset-Tex-4B esta instalado, aplica textura 2K."
        ),
    )
    parser.add_argument("--sujeto", "-s", default=None, help="Descripcion del asset")
    parser.add_argument(
        "--tipo",
        "-t",
        choices=TIPO_CHOICES,
        default="prop",
        help="Tipo de asset 3D",
    )
    parser.add_argument("--extra", default="", help="Detalle extra para el concepto")
    parser.add_argument("--imagen", type=Path, default=None, help="Imagen de referencia ya existente")
    parser.add_argument("--malla", type=Path, default=None, help="Malla GLB/OBJ/FBX ya existente")
    parser.add_argument("--semilla", "--seed", dest="semilla", type=int, default=None)
    parser.add_argument(
        "--modelo",
        choices=("auto", "2.0", "2.1"),
        default="auto",
        help="Malla: 2.0 = Hunyuan3D-2, 2.1 = Hunyuan3D 2.1, auto = 2.1 si esta instalado",
    )
    parser.add_argument("--pasos-concepto", type=int, default=24)
    parser.add_argument(
        "--pasos-malla",
        type=int,
        default=None,
        help="Pasos de malla. Por defecto 20 en Hunyuan3D-2 y 30 en 2.1",
    )
    parser.add_argument("--caras", type=int, default=12000, help="Tope de caras tras Blender")
    parser.add_argument(
        "--altura",
        type=float,
        default=None,
        help="Altura objetivo en metros. Si se omite, usa la altura por tipo (prop 0.8 m)",
    )
    parser.add_argument(
        "--sin-escala",
        action="store_true",
        help="Conserva la escala de Hunyuan en vez de aplicar la altura por tipo",
    )
    parser.add_argument("--sin-textura", action="store_true", help="Deja la malla sin texturizar")
    parser.add_argument(
        "--textura-res",
        type=int,
        choices=TEXTURE_RES_CHOICES,
        default=DEFAULT_TEXTURE_RES,
        help="Resolucion del atlas GameAsset-Tex-4B (1024 o 2048)",
    )
    parser.add_argument(
        "--solo-texturas",
        action="store_true",
        help="Extrae mapas embebidos de un GLB existente (--malla) y escribe QA, sin regenerar",
    )
    parser.add_argument(
        "--solo-optimizar",
        action="store_true",
        help="Reprocesa un GLB existente con Blender (suelo, pivote, colision) sin regenerar",
    )
    parser.add_argument("--sin-blender", action="store_true", help="No optimiza el GLB con Blender")
    parser.add_argument("--sin-preview", action="store_true", help="No renderiza las vistas de revision")
    parser.add_argument("--sin-godot", action="store_true", help="No importa el GLB en el proyecto QA de Godot")
    parser.add_argument("--aprobar", action="store_true", help="Marca un GLB (--malla) como aprobado")
    parser.add_argument("--rechazar", action="store_true", help="Marca un GLB (--malla) como rechazado")
    parser.add_argument("--nota", default=None, help="Nota de revision para --aprobar o --rechazar")
    parser.add_argument(
        "--lote",
        type=Path,
        default=None,
        help="JSON de lote con varios assets (sujeto, tipo, altura, semilla)",
    )
    parser.add_argument(
        "--reanudar",
        action="store_true",
        help="Con --lote, salta items ya marcados ok en lote_report.json",
    )
    parser.add_argument(
        "--parar-si-falla",
        action="store_true",
        help="Con --lote, detiene el lote al primer error",
    )
    parser.add_argument(
        "--validar-glb",
        action="store_true",
        help="Valida la estructura glTF de un GLB existente (--malla)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Muestra el plan sin generar")
    parser.add_argument("--estado", action="store_true", help="Comprueba modelos y nodos 3D")
    parser.add_argument("--timeout", type=float, default=1800.0)
    parser.add_argument(
        "--prefijo",
        default="gamedev/3d",
        help="Prefijo de salida en ComfyUI/output/",
    )
    return parser.parse_args()


def _require_ready(status: PipelineStatus, *, need_texture: bool, modelo: str | None = None) -> None:
    if modelo is not None and not hy3d_model_ready(modelo, status):
        label = str(HY3D_MODELS[modelo]["label"])
        raise SystemExit(
            f"Falta {label}. Ejecuta .\\setup-3d.cmd\n" + format_status(status)
        )
    if modelo is None and not status.hunyuan_ready:
        raise SystemExit(
            "Falta Hunyuan3D-2 o Hunyuan3D 2.1. Ejecuta .\\setup-3d.cmd\n" + format_status(status)
        )
    if need_texture and not status.texture_ready:
        raise SystemExit(
            "Falta GameAsset-Tex-4B. Ejecuta .\\setup-3d.cmd o usa --sin-textura.\n"
            + format_status(status)
        )


async def _free_memory() -> None:
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client

    from mcp_utils import mcp_server_params, tool_text

    server = mcp_server_params()
    async with stdio_client(server) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool("free_memory", {})
            if result.is_error:
                print(f"Aviso: no se pudo liberar VRAM: {tool_text(result)}", file=sys.stderr)


def _run_workflow(path: Path, timeout: float) -> dict:
    return asyncio.run(generate.generate(path, timeout_seconds=timeout))


def _resolve_mesh_output(result: dict, search_dir: Path) -> Path:
    for candidate in extract_output_paths(result):
        if candidate.suffix.lower() == ".glb" and candidate.is_file():
            return candidate
    found = newest_file(search_dir, (".glb",))
    if found is None:
        raise RuntimeError(f"No aparecio ningun GLB en {search_dir}")
    return found


def _resolve_image_output(result: dict, search_dir: Path) -> Path:
    for candidate in extract_output_paths(result):
        if candidate.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and candidate.is_file():
            return candidate
    found = newest_file(search_dir, (".png", ".jpg", ".jpeg", ".webp"))
    if found is None:
        raise RuntimeError(f"No aparecio la imagen de concepto en {search_dir}")
    return found


def _write_sidecars(
    final_path: Path,
    *,
    require_texture: bool,
    extra: dict,
    require_placement: bool = False,
) -> dict:
    report = finalize_asset_sidecars(
        final_path,
        extra=extra,
        require_texture=require_texture,
        require_placement=require_placement,
    )
    print(format_qa_summary(report))
    if not report.get("qa_ok") and (require_texture or require_placement):
        issues = "; ".join(report.get("qa_issues") or ["QA del GLB fallida"])
        raise RuntimeError(issues)
    return report


def _render_previews(
    glb_path: Path,
    *,
    blender: Path | None,
    skip: bool,
) -> list[Path]:
    if skip or blender is None:
        if blender is None and not skip:
            print("Aviso: Blender no encontrado; no hay previews.")
        return []
    from glb_inspect import preview_dir_for

    dest_dir = preview_dir_for(glb_path)
    print("\n>>> Renders de revision")
    try:
        return preview_with_blender(glb_path, dest_dir, blender=blender)
    except RuntimeError as exc:
        print(f"Aviso: {exc}")
        return []


def _export_lods_and_collision(
    glb_path: Path,
    *,
    blender: Path | None,
    skip: bool,
) -> dict[str, str]:
    if skip or blender is None:
        return {}
    print("\n>>> LOD y colisionadores")
    try:
        paths = export_game_sidecars_with_blender(glb_path, blender=blender)
    except RuntimeError as exc:
        print(f"Aviso: {exc}")
        return {}
    return {name: str(path) for name, path in paths.items()}


def _godot_qa(glb_path: Path, root: Path, *, skip: bool) -> dict | None:
    if skip:
        return None
    godot = find_godot()
    if godot is None:
        print("Aviso: Godot no encontrado; se omite la QA de importacion.")
        return {"ok": False, "summary": "Godot no encontrado"}
    print("\n>>> QA de importacion Godot")
    report = validate_with_godot(glb_path, godot=godot, project_dir=root / "godot_qa")
    if not report.get("ok"):
        print("Aviso: Godot no confirmo la importacion del GLB.")
    return {
        "ok": bool(report.get("ok")),
        "summary": report.get("summary"),
    }


def load_lote(path: Path) -> list[dict]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"No se pudo leer el lote {path}: {exc}") from exc
    if isinstance(payload, list):
        assets = payload
    elif isinstance(payload, dict):
        assets = payload.get("assets")
    else:
        assets = None
    if not isinstance(assets, list) or not assets:
        raise ValueError("El lote debe ser una lista o un objeto con assets[].")
    items: list[dict] = []
    for index, raw in enumerate(assets):
        if not isinstance(raw, dict):
            raise ValueError(f"El item {index} del lote no es un objeto.")
        if not (raw.get("sujeto") or raw.get("imagen") or raw.get("malla")):
            raise ValueError(f"El item {index} necesita sujeto, imagen o malla.")
        tipo = raw.get("tipo", "prop")
        if tipo not in TIPO_CHOICES:
            raise ValueError(f"El item {index} tiene tipo no valido: {tipo}")
        modelo = raw.get("modelo", "auto")
        if modelo not in ("auto", "2.0", "2.1"):
            raise ValueError(f"El item {index} tiene modelo no valido: {modelo}")
        if raw.get("altura") is not None and float(raw["altura"]) <= 0:
            raise ValueError(f"El item {index} tiene altura no valida.")
        items.append(raw)
    return items


def lote_report_path(root: Path, prefijo: str) -> Path:
    return root / "ComfyUI" / "output" / prefijo / "lote_report.json"


def _args_for_lote_item(args: argparse.Namespace, item: dict) -> argparse.Namespace:
    item_args = argparse.Namespace(**vars(args))
    item_args.lote = None
    item_args.sujeto = item.get("sujeto")
    item_args.tipo = item.get("tipo", args.tipo)
    item_args.extra = item.get("extra", args.extra)
    item_args.imagen = Path(item["imagen"]) if item.get("imagen") else None
    item_args.malla = Path(item["malla"]) if item.get("malla") else None
    item_args.semilla = item.get("semilla", args.semilla)
    item_args.modelo = item.get("modelo", args.modelo)
    if "altura" in item:
        item_args.altura = float(item["altura"]) if item["altura"] is not None else None
    if item.get("sin_textura"):
        item_args.sin_textura = True
    if item.get("sin_escala"):
        item_args.sin_escala = True
    return item_args


def _lote_item_key(index: int, item: dict) -> str:
    label = str(item.get("sujeto") or item.get("imagen") or item.get("malla") or index)
    return f"{index}:{label}"


def _write_lote_report(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _validar_glb(args: argparse.Namespace, root: Path) -> None:
    if not args.malla:
        raise SystemExit("--validar-glb requiere --malla.")
    mesh_path = resolve_project_path(args.malla, root)
    if not mesh_path.is_file():
        raise SystemExit(f"No existe la malla: {mesh_path}")
    issues = validate_glb_structure(mesh_path)
    report = inspect_glb(mesh_path)
    print(f"GLB: {mesh_path}")
    print(format_qa_summary(report))
    if issues:
        print("Estructura glTF:")
        for issue in issues:
            print(f"  - {issue}")
        raise SystemExit("El GLB no pasa la validacion glTF.")
    print("Estructura glTF: ok")


def _run_lote(args: argparse.Namespace, root: Path, status: PipelineStatus) -> None:
    lote_path = resolve_project_path(args.lote, root)
    if not lote_path.is_file():
        raise SystemExit(f"No existe el lote: {lote_path}")
    try:
        items = load_lote(lote_path)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    report_path = lote_report_path(root, args.prefijo)
    previous: dict[str, dict] = {}
    if args.reanudar and report_path.is_file():
        saved = json.loads(report_path.read_text(encoding="utf-8"))
        for entry in saved.get("items") or []:
            if isinstance(entry, dict) and entry.get("key"):
                previous[str(entry["key"])] = entry
    print("=== Lote 3D ===")
    print(f"Archivo: {lote_path}")
    print(f"Items: {len(items)}")
    results: list[dict] = []
    failed = 0
    for index, item in enumerate(items):
        key = _lote_item_key(index, item)
        print(f"\n--- Lote {index + 1}/{len(items)}: {key} ---")
        if args.reanudar and previous.get(key, {}).get("status") == "ok":
            print("Reanudado: ya estaba ok.")
            results.append(previous[key])
            _write_lote_report(
                report_path,
                {"schema_version": 1, "lote": str(lote_path), "items": results},
            )
            continue
        item_args = _args_for_lote_item(args, item)
        if args.dry_run:
            print(
                f"Plan: sujeto={item_args.sujeto!r} tipo={item_args.tipo} "
                f"modelo={item_args.modelo} textura={not item_args.sin_textura}"
            )
            results.append({"key": key, "status": "dry-run", "sujeto": item_args.sujeto})
            continue
        try:
            final_path = _generate_one(item_args, root, status)
            results.append(
                {
                    "key": key,
                    "status": "ok",
                    "sujeto": item_args.sujeto,
                    "final": str(final_path) if final_path else None,
                }
            )
        except BaseExceptionGroup as group:
            failed += 1
            inner = generate.unwrap_exception(group)
            message = str(inner) if str(inner) else "error"
            print(f"Fallo en {key}: {message}")
            results.append({"key": key, "status": "fail", "sujeto": item.get("sujeto"), "error": message})
            _write_lote_report(
                report_path,
                {"schema_version": 1, "lote": str(lote_path), "items": results},
            )
            if args.parar_si_falla:
                raise SystemExit(f"Lote detenido en {key}: {message}") from None
            continue
        except (SystemExit, RuntimeError, ValueError) as exc:
            failed += 1
            message = str(exc) if str(exc) else "error"
            print(f"Fallo en {key}: {message}")
            results.append({"key": key, "status": "fail", "sujeto": item.get("sujeto"), "error": message})
            _write_lote_report(
                report_path,
                {"schema_version": 1, "lote": str(lote_path), "items": results},
            )
            if args.parar_si_falla:
                raise SystemExit(f"Lote detenido en {key}: {message}") from None
            continue
        _write_lote_report(
            report_path,
            {"schema_version": 1, "lote": str(lote_path), "items": results},
        )
    if not args.dry_run:
        _write_lote_report(
            report_path,
            {"schema_version": 1, "lote": str(lote_path), "items": results},
        )
        print(f"\nInforme de lote: {report_path}")
    if failed:
        raise SystemExit(f"Lote terminado con {failed} fallo(s).")


def _review_asset(args: argparse.Namespace, root: Path) -> None:
    if args.aprobar and args.rechazar:
        raise SystemExit("Usa --aprobar o --rechazar, no ambos.")
    if not args.malla:
        raise SystemExit("--aprobar/--rechazar requiere --malla.")
    mesh_path = resolve_project_path(args.malla, root)
    if not mesh_path.is_file():
        raise SystemExit(f"No existe la malla: {mesh_path}")
    payload = record_review(mesh_path, approved=args.aprobar, note=args.nota)
    print(f"Revision: {payload['qa_status']}")
    print(f"Manifiesto: {mesh_path.with_suffix('.manifest.json')}")


def _solo_texturas(args: argparse.Namespace, root: Path, status: PipelineStatus) -> None:
    if not args.malla:
        raise SystemExit("--solo-texturas requiere --malla con un GLB existente.")
    mesh_path = resolve_project_path(args.malla, root)
    if not mesh_path.is_file():
        raise SystemExit(f"No existe la malla: {mesh_path}")
    print("=== Extraer texturas 3D ===")
    print(f"GLB: {mesh_path}")
    _render_previews(mesh_path, blender=status.blender_path, skip=args.sin_preview)
    extra = {
        "kind": "prop_3d",
        "texture_backend": "glb-embebido",
        "source": "solo-texturas",
        "triangle_budget": args.caras,
    }
    _write_sidecars(mesh_path, require_texture=False, extra=extra)


def _solo_optimizar(args: argparse.Namespace, root: Path, status: PipelineStatus) -> None:
    if not args.malla:
        raise SystemExit("--solo-optimizar requiere --malla con un GLB existente.")
    if status.blender_path is None:
        raise SystemExit("Blender no encontrado; no se puede optimizar el GLB.")
    mesh_path = resolve_project_path(args.malla, root)
    if not mesh_path.is_file():
        raise SystemExit(f"No existe la malla: {mesh_path}")
    final_dir = root / "ComfyUI" / "output" / args.prefijo / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    stem = mesh_path.stem[:-6] if mesh_path.stem.endswith("_ready") else mesh_path.stem
    final_path = final_dir / f"{stem}_ready.glb"
    target_height = resolve_target_height(args.tipo, args.altura, keep_source_scale=args.sin_escala)
    print("=== Optimizar GLB existente ===")
    print(f"GLB: {mesh_path}")
    if target_height is not None:
        print(f"Altura: {target_height} m")
    optimize_with_blender(
        mesh_path,
        final_path,
        blender=status.blender_path,
        target_faces=args.caras,
        remesh=False,
        target_height_m=target_height,
    )
    _render_previews(final_path, blender=status.blender_path, skip=args.sin_preview)
    sidecars = _export_lods_and_collision(final_path, blender=status.blender_path, skip=args.sin_blender)
    extra = {
        "kind": "prop_3d",
        "source": "solo-optimizar",
        "mesh": str(mesh_path),
        "final": str(final_path),
        "target_height_m": target_height,
        "triangle_budget": args.caras,
        "collision": "box",
        "lods": {key: sidecars[key] for key in ("lod1", "lod2") if key in sidecars},
        "collision_meshes": {
            key: sidecars[key] for key in ("collision_box", "collision_convex") if key in sidecars
        },
        "godot_qa": _godot_qa(final_path, root, skip=args.sin_godot),
    }
    _write_sidecars(final_path, require_texture=False, extra=extra, require_placement=True)
    print(f"\nAsset 3D optimizado:\n  Final: {final_path}")


def main() -> None:
    args = _parse_args()
    root = project_root()
    status = pipeline_status(root)

    if args.estado:
        print(format_status(status))
        return

    if args.altura is not None and args.altura <= 0:
        raise SystemExit("--altura debe ser un numero positivo en metros.")

    if args.aprobar or args.rechazar:
        ensure_venv(root)
        _review_asset(args, root)
        return

    if args.solo_texturas:
        ensure_venv(root)
        _solo_texturas(args, root, status)
        return

    if args.solo_optimizar:
        ensure_venv(root)
        _solo_optimizar(args, root, status)
        return

    if args.validar_glb:
        _validar_glb(args, root)
        return

    if args.lote:
        if not args.dry_run:
            ensure_venv(root)
        _run_lote(args, root, status)
        return

    if not args.sujeto and not args.imagen and not args.malla:
        raise SystemExit("Indica --sujeto, --imagen, --malla o --lote.")

    ensure_venv(root)
    _generate_one(args, root, status)


def _generate_one(args: argparse.Namespace, root: Path, status: PipelineStatus) -> Path | None:
    seed = args.semilla if args.semilla is not None else random.randint(1, 2_000_000_000)
    modelo = resolve_hy3d_model(args.modelo, status)
    pasos_malla = args.pasos_malla if args.pasos_malla is not None else hy3d_default_steps(modelo)
    want_texture = not args.sin_textura
    prompt, negative = ("", "")
    if args.sujeto:
        prompt, negative = build_concept_prompt(args.sujeto, args.tipo, args.extra)

    print("=== Asset 3D ===")
    print(format_status(status))
    print(f"Semilla: {seed}")
    print(f"Tipo: {args.tipo}")
    if args.malla is None:
        print(f"Malla: {HY3D_MODELS[modelo]['label']} ({modelo}), {pasos_malla} pasos")
    if prompt:
        print(f"\nConcepto:\n{prompt}\n")
        print(f"Negativo:\n{negative}\n")
    if args.imagen:
        print(f"Imagen: {args.imagen}")
    if args.malla:
        print(f"Malla existente: {args.malla}")
    print(f"Textura: {'si' if want_texture else 'no'}")
    if want_texture:
        print(f"Textura res: {args.textura_res}")
    target_height = resolve_target_height(args.tipo, args.altura, keep_source_scale=args.sin_escala)
    print(f"Blender: {'no' if args.sin_blender else 'si'}")
    if target_height is not None:
        print(f"Altura: {target_height} m")
    else:
        print("Altura: escala original")

    if args.dry_run:
        return None

    if args.malla is None:
        _require_ready(status, need_texture=False, modelo=modelo)
    if want_texture:
        if not status.texture_ready:
            print("Aviso: GameAsset-Tex-4B no esta listo; se exportara la malla sin textura.")
            want_texture = False
        else:
            _require_ready(status, need_texture=True)

    output_root = root / "ComfyUI" / "output"
    concept_prefix = f"{args.prefijo}/concepto"
    mesh_prefix = f"{args.prefijo}/mesh"
    tex_prefix = f"{args.prefijo}/textured"
    final_dir = output_root / args.prefijo / "final"
    final_dir.mkdir(parents=True, exist_ok=True)

    concept_image: Path | None = None
    if args.imagen:
        concept_image = resolve_project_path(args.imagen, root)
        if not concept_image.is_file():
            raise SystemExit(f"No existe la imagen: {concept_image}")
    elif args.malla is None or want_texture:
        if not args.sujeto:
            raise SystemExit("Para generar el concepto hace falta --sujeto o --imagen.")
        template = resolve_project_path(Path("workflows/sdxl-template.json"), root)
        workflow = generate._prepare_workflow(
            template,
            preset="asset-3d-concepto",
            prompt=prompt,
            negative=negative,
            width=1024,
            height=1024,
            seed=seed,
            steps=args.pasos_concepto,
            prefix=concept_prefix,
        )
        print("\n>>> Generando imagen de concepto SDXL")
        result = _run_workflow(workflow, args.timeout)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        concept_image = _resolve_image_output(result, output_root / concept_prefix)
        asyncio.run(_free_memory())

    mesh_path: Path | None = None
    if args.malla:
        mesh_path = resolve_project_path(args.malla, root)
        if not mesh_path.is_file():
            raise SystemExit(f"No existe la malla: {mesh_path}")
        if status.blender_path is not None and not args.sin_blender:
            reduced = output_root / mesh_prefix / f"mesh_decimated_{seed}.glb"
            print("\n>>> Reduciendo malla con Blender antes de texturizar")
            try:
                mesh_path = optimize_with_blender(
                    mesh_path,
                    reduced,
                    blender=status.blender_path,
                    target_faces=args.caras,
                    remesh=True,
                    target_height_m=target_height,
                )
            except RuntimeError as exc:
                print(f"Aviso: {exc}")
    else:
        assert concept_image is not None
        input_name = f"asset3d_{seed}.png"
        copy_to_comfy_input(concept_image, input_name, root)
        hy_template = hy3d_workflow_path(modelo, root)
        hy_workflow = prepare_hy3d_workflow(
            hy_template,
            image_name=input_name,
            seed=seed,
            prefix=mesh_prefix,
            steps=pasos_malla,
        )
        print(f"\n>>> Generando malla {HY3D_MODELS[modelo]['label']}")
        result = _run_workflow(hy_workflow, args.timeout)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        mesh_path = _resolve_mesh_output(result, output_root / mesh_prefix)
        asyncio.run(_free_memory())
        if status.blender_path is not None and not args.sin_blender:
            reduced = output_root / mesh_prefix / f"mesh_decimated_{seed}.glb"
            print("\n>>> Reduciendo malla con Blender antes de texturizar")
            try:
                mesh_path = optimize_with_blender(
                    mesh_path,
                    reduced,
                    blender=status.blender_path,
                    target_faces=args.caras,
                    remesh=True,
                    target_height_m=target_height,
                )
            except RuntimeError as exc:
                print(f"Aviso: {exc}")

    textured_path = mesh_path
    if want_texture:
        if concept_image is None:
            raise SystemExit("La textura necesita --imagen o un concepto generado con --sujeto.")
        assert mesh_path is not None
        image_name = f"asset3d_tex_{seed}.png"
        copy_to_comfy_input(concept_image, image_name, root)
        tex_template = resolve_project_path(Path("workflows/gameasset-tex-4b.json"), root)
        tex_workflow = prepare_texture_workflow(
            tex_template,
            mesh_path=mesh_path,
            image_name=image_name,
            seed=seed,
            prefix=tex_prefix,
            texture_res=args.textura_res,
        )
        print("\n>>> Texturizando con GameAsset-Tex-4B")
        result = _run_workflow(tex_workflow, args.timeout)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        textured_path = _resolve_mesh_output(result, output_root / tex_prefix)
        asyncio.run(_free_memory())

    assert textured_path is not None
    slug = (args.sujeto or textured_path.stem).strip().replace(" ", "_")[:48] or "asset"
    final_path = final_dir / f"{slug}_{seed}.glb"
    optimized = False
    if args.sin_blender or status.blender_path is None:
        if status.blender_path is None and not args.sin_blender:
            print("Aviso: Blender no encontrado; se copia el GLB sin optimizar.")
        shutil.copy2(textured_path, final_path)
    else:
        print("\n>>> Optimizando GLB con Blender")
        try:
            optimize_with_blender(
                textured_path,
                final_path,
                blender=status.blender_path,
                target_faces=args.caras,
                remesh=False,
                target_height_m=target_height,
            )
            optimized = True
        except RuntimeError as exc:
            print(f"Aviso: {exc}")
            shutil.copy2(textured_path, final_path)

    print("\nAsset 3D generado:")
    if concept_image:
        print(f"  Concepto: {concept_image}")
    if mesh_path:
        print(f"  Malla:    {mesh_path}")
    print(f"  Final:    {final_path}")
    extra = {
        "kind": "prop_3d",
        "seed": seed,
        "mesh_backend": HY3D_MODELS[modelo]["label"] if args.malla is None else "malla-existente",
        "mesh_model": modelo if args.malla is None else None,
        "texture_backend": "GameAsset-Tex-4B" if want_texture else None,
        "texture_resolution": args.textura_res if want_texture else None,
        "texture_mode": "basecolor" if want_texture else "none",
        "concept": str(concept_image) if concept_image else None,
        "mesh": str(mesh_path) if mesh_path else None,
        "final": str(final_path),
        "sin_textura": not want_texture,
        "target_height_m": target_height,
        "triangle_budget": args.caras,
        "collision": "box",
        "reference_backend": "comfyui-sdxl",
    }
    _render_previews(final_path, blender=status.blender_path, skip=args.sin_preview)
    sidecars = _export_lods_and_collision(
        final_path,
        blender=status.blender_path,
        skip=args.sin_blender or not optimized,
    )
    extra["lods"] = {key: sidecars[key] for key in ("lod1", "lod2") if key in sidecars}
    extra["collision_meshes"] = {
        key: sidecars[key] for key in ("collision_box", "collision_convex") if key in sidecars
    }
    extra["godot_qa"] = _godot_qa(final_path, root, skip=args.sin_godot)
    _write_sidecars(
        final_path,
        require_texture=want_texture,
        extra=extra,
        require_placement=optimized,
    )
    return final_path


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except BaseExceptionGroup as group:
        inner = generate.unwrap_exception(group)
        raise SystemExit(str(inner)) from None
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
