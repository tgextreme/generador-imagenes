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
from mcp_utils import ensure_venv, project_root, resolve_project_path
from mesh_pipeline import (
    PipelineStatus,
    build_concept_prompt,
    copy_to_comfy_input,
    extract_output_paths,
    format_status,
    newest_file,
    optimize_with_blender,
    pipeline_status,
    prepare_hy3d_workflow,
    prepare_texture_workflow,
)

TIPO_CHOICES = ("prop", "personaje", "edificio", "vehiculo", "arma")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="generar-3d",
        description=(
            "Genera un asset 3D local (GLB) con SDXL + Hunyuan3D 2.1. "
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
    parser.add_argument("--pasos-concepto", type=int, default=24)
    parser.add_argument("--pasos-malla", type=int, default=30)
    parser.add_argument("--caras", type=int, default=12000, help="Tope de caras tras Blender")
    parser.add_argument("--sin-textura", action="store_true", help="Deja la malla sin texturizar")
    parser.add_argument("--sin-blender", action="store_true", help="No optimiza el GLB con Blender")
    parser.add_argument("--dry-run", action="store_true", help="Muestra el plan sin generar")
    parser.add_argument("--estado", action="store_true", help="Comprueba modelos y nodos 3D")
    parser.add_argument("--timeout", type=float, default=900.0)
    parser.add_argument(
        "--prefijo",
        default="gamedev/3d",
        help="Prefijo de salida en ComfyUI/output/",
    )
    return parser.parse_args()


def _require_ready(status: PipelineStatus, *, need_texture: bool) -> None:
    if not status.hunyuan_ready:
        raise SystemExit(
            "Falta Hunyuan3D 2.1. Ejecuta .\\setup-3d.cmd\n" + format_status(status)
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


def main() -> None:
    args = _parse_args()
    root = project_root()
    status = pipeline_status(root)

    if args.estado:
        print(format_status(status))
        return

    if not args.sujeto and not args.imagen and not args.malla:
        raise SystemExit("Indica --sujeto, --imagen o --malla.")

    ensure_venv(root)
    seed = args.semilla if args.semilla is not None else random.randint(1, 2_000_000_000)
    want_texture = not args.sin_textura
    prompt, negative = ("", "")
    if args.sujeto:
        prompt, negative = build_concept_prompt(args.sujeto, args.tipo, args.extra)

    print("=== Asset 3D ===")
    print(format_status(status))
    print(f"Semilla: {seed}")
    print(f"Tipo: {args.tipo}")
    if prompt:
        print(f"\nConcepto:\n{prompt}\n")
        print(f"Negativo:\n{negative}\n")
    if args.imagen:
        print(f"Imagen: {args.imagen}")
    if args.malla:
        print(f"Malla: {args.malla}")
    print(f"Textura: {'si' if want_texture else 'no'}")
    print(f"Blender: {'no' if args.sin_blender else 'si'}")

    if args.dry_run:
        return

    if args.malla is None:
        _require_ready(status, need_texture=False)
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
    else:
        assert concept_image is not None
        input_name = f"asset3d_{seed}{concept_image.suffix.lower() or '.png'}"
        copy_to_comfy_input(concept_image, input_name, root)
        hy_template = resolve_project_path(Path("workflows/hy3d-v21-api.json"), root)
        hy_workflow = prepare_hy3d_workflow(
            hy_template,
            image_name=input_name,
            seed=seed,
            prefix=mesh_prefix,
            steps=args.pasos_malla,
        )
        print("\n>>> Generando malla Hunyuan3D 2.1")
        result = _run_workflow(hy_workflow, args.timeout)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        mesh_path = _resolve_mesh_output(result, output_root / mesh_prefix)
        asyncio.run(_free_memory())

    textured_path = mesh_path
    if want_texture:
        if concept_image is None:
            raise SystemExit("La textura necesita --imagen o un concepto generado con --sujeto.")
        assert mesh_path is not None
        image_name = f"asset3d_tex_{seed}{concept_image.suffix.lower() or '.png'}"
        copy_to_comfy_input(concept_image, image_name, root)
        tex_template = resolve_project_path(Path("workflows/gameasset-tex-4b.json"), root)
        tex_workflow = prepare_texture_workflow(
            tex_template,
            mesh_path=mesh_path,
            image_name=image_name,
            seed=seed,
            prefix=tex_prefix,
        )
        print("\n>>> Texturizando con GameAsset-Tex-4B")
        result = _run_workflow(tex_workflow, args.timeout)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        textured_path = _resolve_mesh_output(result, output_root / tex_prefix)
        asyncio.run(_free_memory())

    assert textured_path is not None
    slug = (args.sujeto or textured_path.stem).strip().replace(" ", "_")[:48] or "asset"
    final_path = final_dir / f"{slug}_{seed}.glb"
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
            )
        except RuntimeError as exc:
            print(f"Aviso: {exc}")
            shutil.copy2(textured_path, final_path)

    print("\nAsset 3D generado:")
    if concept_image:
        print(f"  Concepto: {concept_image}")
    if mesh_path:
        print(f"  Malla:    {mesh_path}")
    print(f"  Final:    {final_path}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
