"""Pipeline local de assets 3D: concepto SDXL, malla Hunyuan3D y textura GameAsset-Tex-4B."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp_utils import project_root

HY3D_CHECKPOINT = "hunyuan_3d_v2.1.safetensors"
FLUX_UNET = "flux-2-klein-base-4b.safetensors"
FLUX_VAE = "flux2-vae.safetensors"
TEX_LORA = "gameasset_tex_4b_lora_comfy.safetensors"
TEX_DECODER = "gameasset_tex_4b_decoder.pt"
TEX_EMPTY = "empty_pos_4b.pt"

TIPO_HINTS: dict[str, str] = {
    "prop": (
        "single isolated game prop, three-quarter view, full object visible, "
        "centered, clean silhouette"
    ),
    "personaje": (
        "single full-body game character, A-pose, front three-quarter view, "
        "full figure visible, centered, clean silhouette"
    ),
    "edificio": (
        "single isolated building, three-quarter view, complete structure visible, "
        "centered, clean silhouette"
    ),
    "vehiculo": (
        "single isolated vehicle, three-quarter view, full vehicle visible, "
        "centered, clean silhouette"
    ),
    "arma": (
        "single isolated weapon or equipment, three-quarter view, full object visible, "
        "centered, clean silhouette"
    ),
}

CONCEPT_NEGATIVE = (
    "blurry, low quality, watermark, text, logo, cropped, multiple objects, "
    "busy background, scenery, landscape, people in background, extra limbs, "
    "deformed, ugly, photorealistic product photo, cluttered"
)

BLENDER_CANDIDATES = (
    Path(r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"),
    Path(r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe"),
    Path(r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"),
)


@dataclass(frozen=True)
class PipelineStatus:
    hunyuan_ready: bool
    texture_ready: bool
    blender_path: Path | None
    missing_hunyuan: tuple[str, ...]
    missing_texture: tuple[str, ...]


def comfy_root(root: Path | None = None) -> Path:
    return (root or project_root()) / "ComfyUI"


def find_blender() -> Path | None:
    env = os.environ.get("BLENDER_BIN")
    if env:
        candidate = Path(env)
        if candidate.is_file():
            return candidate
    for candidate in BLENDER_CANDIDATES:
        if candidate.is_file():
            return candidate
    which = shutil.which("blender")
    return Path(which) if which else None


def pipeline_status(root: Path | None = None) -> PipelineStatus:
    root = root or project_root()
    comfy = comfy_root(root)
    hunyuan_checks = {
        "checkpoint Hunyuan3D 2.1": comfy / "models" / "checkpoints" / HY3D_CHECKPOINT,
    }
    texture_checks = {
        "nodo ComfyUI-UltraTex": comfy / "custom_nodes" / "ComfyUI-UltraTex" / "__init__.py",
        "nodo GameAsset-Tex-4B": comfy / "custom_nodes" / "GameAsset-Tex-4B" / "__init__.py",
        "FLUX.2 Klein 4B": comfy / "models" / "diffusion_models" / FLUX_UNET,
        "VAE FLUX.2": comfy / "models" / "vae" / FLUX_VAE,
        "LoRA GameAsset-Tex-4B": comfy / "models" / "loras" / TEX_LORA,
        "decoder GameAsset-Tex-4B": comfy / "models" / "ultratex" / TEX_DECODER,
        "empty conditioning 4B": comfy / "models" / "ultratex" / TEX_EMPTY,
    }
    missing_h = tuple(name for name, path in hunyuan_checks.items() if not path.is_file())
    missing_t = tuple(name for name, path in texture_checks.items() if not path.is_file())
    return PipelineStatus(
        hunyuan_ready=not missing_h,
        texture_ready=not missing_t,
        blender_path=find_blender(),
        missing_hunyuan=missing_h,
        missing_texture=missing_t,
    )


def format_status(status: PipelineStatus) -> str:
    lines = [
        f"Hunyuan3D 2.1: {'listo' if status.hunyuan_ready else 'falta instalar'}",
        f"GameAsset-Tex-4B: {'listo' if status.texture_ready else 'falta instalar'}",
        f"Blender: {status.blender_path or 'no encontrado'}",
    ]
    for item in status.missing_hunyuan:
        lines.append(f"  - falta {item}")
    for item in status.missing_texture:
        lines.append(f"  - falta {item}")
    if not status.hunyuan_ready or not status.texture_ready:
        lines.append("Ejecuta .\\setup-3d.cmd para descargar modelos y nodos.")
    return "\n".join(lines)


def build_concept_prompt(sujeto: str, tipo: str, extra: str = "") -> tuple[str, str]:
    hint = TIPO_HINTS.get(tipo, TIPO_HINTS["prop"])
    parts = [
        f"game-ready 3D asset concept of {sujeto.strip()}",
        hint,
        "plain solid white background, studio lighting, highly detailed, no text",
    ]
    if extra.strip():
        parts.append(extra.strip())
    return ", ".join(parts), CONCEPT_NEGATIVE


def newest_file(folder: Path, suffixes: tuple[str, ...]) -> Path | None:
    if not folder.is_dir():
        return None
    matches = [
        path
        for path in folder.rglob("*")
        if path.is_file() and path.suffix.lower() in suffixes
    ]
    if not matches:
        return None
    return max(matches, key=lambda path: path.stat().st_mtime)


def copy_to_comfy_input(source: Path, dest_name: str, root: Path | None = None) -> Path:
    dest_dir = comfy_root(root) / "input"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / dest_name
    shutil.copy2(source, dest)
    return dest


def prepare_hy3d_workflow(
    template: Path,
    *,
    image_name: str,
    seed: int,
    prefix: str,
    steps: int = 30,
    out_dir: Path | None = None,
) -> Path:
    workflow = json.loads(template.read_text(encoding="utf-8"))
    workflow["1"]["inputs"]["image"] = image_name
    workflow["6"]["inputs"]["seed"] = seed
    workflow["6"]["inputs"]["steps"] = steps
    workflow["9"]["inputs"]["filename_prefix"] = prefix
    generated = out_dir or (template.parent / ".generated")
    generated.mkdir(exist_ok=True)
    out_path = generated / f"hy3d-run-{seed}.json"
    out_path.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
    return out_path


def prepare_texture_workflow(
    template: Path,
    *,
    mesh_path: Path,
    image_name: str,
    seed: int,
    prefix: str,
    out_dir: Path | None = None,
) -> Path:
    workflow = json.loads(template.read_text(encoding="utf-8"))
    mesh_abs = str(mesh_path.resolve())
    for node in workflow.get("nodes", []):
        node_type = node.get("type")
        widgets = node.get("widgets_values")
        if not isinstance(widgets, list):
            continue
        if node_type == "UTXLoadMeshV2" and len(widgets) >= 2:
            widgets[0] = "(enter a custom path)"
            widgets[1] = mesh_abs
        elif node_type == "LoadImage" and widgets:
            widgets[0] = image_name
        elif node_type == "SaveGLB" and widgets:
            widgets[0] = prefix
        elif node_type == "UTXGenerateTextureViewsV23" and len(widgets) >= 7:
            widgets[6] = seed
    generated = out_dir or (template.parent / ".generated")
    generated.mkdir(exist_ok=True)
    out_path = generated / f"gameasset-tex-run-{seed}.json"
    out_path.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
    return out_path


def extract_output_paths(result: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    for item in result.get("outputs") or []:
        if isinstance(item, str):
            paths.append(Path(item))
        elif isinstance(item, dict):
            raw = item.get("path") or item.get("filename")
            if raw:
                paths.append(Path(str(raw)))
    return paths


def optimize_with_blender(
    source_glb: Path,
    dest_glb: Path,
    *,
    blender: Path,
    target_faces: int = 12000,
) -> Path:
    root = project_root()
    script = root / "blender" / "optimize_game_asset.py"
    dest_glb.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(blender),
        "--background",
        "--python",
        str(script),
        "--",
        str(source_glb.resolve()),
        str(dest_glb.resolve()),
        str(target_faces),
    ]
    completed = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if completed.returncode != 0 or not dest_glb.is_file():
        detail = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(f"Blender no pudo optimizar el GLB.\n{detail}")
    return dest_glb
