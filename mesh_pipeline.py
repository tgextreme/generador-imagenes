"""Pipeline local de assets 3D: concepto SDXL, malla Hunyuan3D-2/2.1 y textura GameAsset-Tex-4B."""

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
HY3D_V20_CHECKPOINT = "hunyuan3d-dit-v2_fp16.safetensors"
HY3D_MODELS: dict[str, dict[str, str | int | float]] = {
    "2.0": {
        "label": "Hunyuan3D-2",
        "checkpoint": HY3D_V20_CHECKPOINT,
        "workflow": "workflows/hy3d-v20-api.json",
        "steps": 20,
    },
    "2.1": {
        "label": "Hunyuan3D 2.1",
        "checkpoint": HY3D_CHECKPOINT,
        "workflow": "workflows/hy3d-v21-api.json",
        "steps": 30,
    },
}
FLUX_UNET = "flux-2-klein-base-4b.safetensors"
FLUX_VAE = "flux2-vae.safetensors"
TEX_LORA = "gameasset_tex_4b_lora_comfy.safetensors"
TEX_DECODER = "gameasset_tex_4b_decoder.pt"
TEX_EMPTY = "empty_pos_4b.pt"
TEXTURE_RES_CHOICES = (1024, 2048)
DEFAULT_TEXTURE_RES = 2048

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
DEFAULT_HEIGHTS_M = {
    "prop": 0.8,
    "personaje": 1.7,
    "edificio": 4.0,
    "vehiculo": 2.2,
    "arma": 1.0,
}


@dataclass(frozen=True)
class PipelineStatus:
    hunyuan_ready: bool
    hunyuan_v20_ready: bool
    hunyuan_v21_ready: bool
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


def find_godot() -> Path | None:
    env = os.environ.get("GODOT_BIN")
    if env:
        candidate = Path(env)
        if candidate.is_file():
            return candidate
    which = shutil.which("godot") or shutil.which("godot4")
    return Path(which) if which else None


def resolve_target_height(
    tipo: str,
    altura: float | None,
    *,
    keep_source_scale: bool = False,
) -> float | None:
    if keep_source_scale:
        return None
    if altura is not None:
        return altura
    return DEFAULT_HEIGHTS_M.get(tipo, DEFAULT_HEIGHTS_M["prop"])


def pipeline_status(root: Path | None = None) -> PipelineStatus:
    root = root or project_root()
    comfy = comfy_root(root)
    hunyuan_v20_path = comfy / "models" / "checkpoints" / HY3D_V20_CHECKPOINT
    hunyuan_v21_path = comfy / "models" / "checkpoints" / HY3D_CHECKPOINT
    hunyuan_v20_ready = hunyuan_v20_path.is_file()
    hunyuan_v21_ready = hunyuan_v21_path.is_file()
    hunyuan_checks = {
        "checkpoint Hunyuan3D-2": hunyuan_v20_path,
        "checkpoint Hunyuan3D 2.1": hunyuan_v21_path,
    }
    texture_checks = {
        "nodo ComfyUI-UltraTex": comfy / "custom_nodes" / "ComfyUI-UltraTex" / "__init__.py",
        "nodo GameAsset-Tex-4B": comfy / "custom_nodes" / "GameAsset-Tex-4B" / "__init__.py",
        "compat UltraTex/ComfyUI 0.35.2": comfy / "custom_nodes" / "zz_generador_3d_compat" / "__init__.py",
        "FLUX.2 Klein 4B": comfy / "models" / "diffusion_models" / FLUX_UNET,
        "VAE FLUX.2": comfy / "models" / "vae" / FLUX_VAE,
        "LoRA GameAsset-Tex-4B": comfy / "models" / "loras" / TEX_LORA,
        "decoder GameAsset-Tex-4B": comfy / "models" / "ultratex" / TEX_DECODER,
        "empty conditioning 4B": comfy / "models" / "ultratex" / TEX_EMPTY,
    }
    missing_h = tuple(name for name, path in hunyuan_checks.items() if not path.is_file())
    missing_t = tuple(name for name, path in texture_checks.items() if not path.is_file())
    return PipelineStatus(
        hunyuan_ready=hunyuan_v20_ready or hunyuan_v21_ready,
        hunyuan_v20_ready=hunyuan_v20_ready,
        hunyuan_v21_ready=hunyuan_v21_ready,
        texture_ready=not missing_t,
        blender_path=find_blender(),
        missing_hunyuan=missing_h,
        missing_texture=missing_t,
    )


def format_status(status: PipelineStatus) -> str:
    lines = [
        f"Hunyuan3D-2: {'listo' if status.hunyuan_v20_ready else 'falta instalar'}",
        f"Hunyuan3D 2.1: {'listo' if status.hunyuan_v21_ready else 'falta instalar'}",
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


def resolve_hy3d_model(requested: str | None, status: PipelineStatus) -> str:
    choice = (requested or "auto").strip().lower()
    if choice in {"2", "v2", "hy3d2", "hunyuan3d-2"}:
        choice = "2.0"
    if choice in {"v2.1", "hy3d21", "hunyuan3d-2.1"}:
        choice = "2.1"
    if choice == "auto":
        if status.hunyuan_v21_ready:
            return "2.1"
        if status.hunyuan_v20_ready:
            return "2.0"
        return "2.1"
    if choice not in HY3D_MODELS:
        raise ValueError("Modelo de malla no valido. Usa --modelo 2.0, 2.1 o auto.")
    return choice


def hy3d_model_ready(modelo: str, status: PipelineStatus) -> bool:
    if modelo == "2.0":
        return status.hunyuan_v20_ready
    return status.hunyuan_v21_ready


def hy3d_workflow_path(modelo: str, root: Path | None = None) -> Path:
    spec = HY3D_MODELS[modelo]
    return (root or project_root()) / str(spec["workflow"])


def hy3d_default_steps(modelo: str) -> int:
    return int(HY3D_MODELS[modelo]["steps"])


def build_concept_prompt(sujeto: str, tipo: str, extra: str = "") -> tuple[str, str]:
    hint = TIPO_HINTS.get(tipo, TIPO_HINTS["prop"])
    parts = [
        f"game-ready 3D asset concept of {sujeto.strip()}",
        hint,
        "plain solid white background, isolated product shot, studio lighting, highly detailed, no text",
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


def make_white_background_transparent(source: Path, dest: Path, *, threshold: int = 245) -> Path:
    from collections import deque

    from PIL import Image

    image = Image.open(source).convert("RGBA")
    loaded = image.load()
    width, height = image.size
    corners = (
        loaded[0, 0],
        loaded[width - 1, 0],
        loaded[0, height - 1],
        loaded[width - 1, height - 1],
    )
    bg = tuple(sum(channel[i] for channel in corners) // 4 for i in range(3))

    def near_white(red: int, green: int, blue: int) -> bool:
        return red >= threshold and green >= threshold and blue >= threshold

    def close(a: tuple[int, int, int], b: tuple[int, int, int], tol: int) -> bool:
        return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol and abs(a[2] - b[2]) <= tol

    seen = bytearray(width * height)
    queue: deque[tuple[int, int, tuple[int, int, int]]] = deque()
    for x in range(width):
        queue.append((x, 0, bg))
        queue.append((x, height - 1, bg))
    for y in range(height):
        queue.append((0, y, bg))
        queue.append((width - 1, y, bg))

    while queue:
        x, y, ref = queue.popleft()
        index = y * width + x
        if seen[index]:
            continue
        seen[index] = 1
        red, green, blue, _alpha = loaded[x, y]
        color = (red, green, blue)
        if not (near_white(red, green, blue) or close(color, bg, 48) or close(color, ref, 14)):
            continue
        loaded[x, y] = (red, green, blue, 0)
        if x > 0:
            queue.append((x - 1, y, color))
        if x + 1 < width:
            queue.append((x + 1, y, color))
        if y > 0:
            queue.append((x, y - 1, color))
        if y + 1 < height:
            queue.append((x, y + 1, color))

    dest.parent.mkdir(parents=True, exist_ok=True)
    image.save(dest)
    return dest


def copy_to_comfy_input(source: Path, dest_name: str, root: Path | None = None) -> Path:
    dest_dir = comfy_root(root) / "input"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / dest_name
    if dest.suffix.lower() != ".png":
        dest = dest.with_suffix(".png")
    make_white_background_transparent(source, dest)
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
    stem = "hy3d-v20-run" if "v20" in template.name else "hy3d-run"
    out_path = generated / f"{stem}-{seed}.json"
    out_path.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
    return out_path


def prepare_texture_workflow(
    template: Path,
    *,
    mesh_path: Path,
    image_name: str,
    seed: int,
    prefix: str,
    texture_res: int = DEFAULT_TEXTURE_RES,
    out_dir: Path | None = None,
) -> Path:
    if texture_res not in TEXTURE_RES_CHOICES:
        raise ValueError("Resolucion de textura no valida. Usa 1024 o 2048.")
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
        elif node_type == "UTXUnwrapMeshUVV25" and widgets:
            widgets[0] = texture_res
        elif node_type == "UTXPrepareTextureV25" and len(widgets) >= 4:
            widgets[3] = texture_res
        elif node_type == "UTXFastSurfaceTextureBaker" and widgets:
            widgets[0] = texture_res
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


COMPAT_NODE_NAME = "zz_generador_3d_compat"


def install_compat_node(root: Path | None = None) -> Path:
    root = root or project_root()
    source = root / "comfy_nodes" / COMPAT_NODE_NAME
    dest = comfy_root(root) / "custom_nodes" / COMPAT_NODE_NAME
    if not source.is_dir():
        raise FileNotFoundError(f"Falta el nodo de compatibilidad: {source}")
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / "__init__.py", dest / "__init__.py")
    return dest


def optimize_with_blender(
    source_glb: Path,
    dest_glb: Path,
    *,
    blender: Path,
    target_faces: int = 12000,
    remesh: bool = False,
    target_height_m: float | None = None,
) -> Path:
    root = project_root()
    script = root / "blender" / "optimize_game_asset.py"
    dest_glb.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(blender),
        "--background",
        "--factory-startup",
        "--python",
        str(script),
        "--",
        str(source_glb.resolve()),
        str(dest_glb.resolve()),
        str(target_faces),
        "remesh" if remesh else "keep",
        str(target_height_m if target_height_m is not None else 0),
    ]
    completed = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if completed.returncode != 0 or not dest_glb.is_file():
        detail = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(f"Blender no pudo optimizar el GLB.\n{detail}")
    if completed.stdout:
        for line in completed.stdout.splitlines():
            if any(token in line for token in ("caras", "GLB optimizado", "islas de suelo", "suelo:")):
                print(line)
    return dest_glb


PREVIEW_VIEWS = ("front", "rear", "side", "perspective")


def preview_with_blender(
    source_glb: Path,
    dest_dir: Path,
    *,
    blender: Path,
    size: int = 768,
) -> list[Path]:
    root = project_root()
    script = root / "blender" / "preview_game_asset.py"
    dest_dir.mkdir(parents=True, exist_ok=True)
    for stale in dest_dir.glob("*.png"):
        if stale.name not in {f"{name}.png" for name in PREVIEW_VIEWS}:
            stale.unlink()
    cmd = [
        str(blender),
        "--background",
        "--factory-startup",
        "--python",
        str(script),
        "--",
        str(source_glb.resolve()),
        str(dest_dir.resolve()),
        str(size),
    ]
    completed = subprocess.run(cmd, check=False, capture_output=True, text=True)
    written = [dest_dir / f"{name}.png" for name in PREVIEW_VIEWS]
    missing = [path for path in written if not path.is_file()]
    if completed.returncode != 0 or missing:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(f"Blender no pudo renderizar el preview.\n{detail}")
    if completed.stdout:
        for line in completed.stdout.splitlines():
            if line.startswith("preview:"):
                print(line)
    return written


def game_sidecar_paths(glb_path: Path) -> dict[str, Path]:
    stem = glb_path.stem
    parent = glb_path.parent
    return {
        "lod1": parent / f"{stem}_lod1.glb",
        "lod2": parent / f"{stem}_lod2.glb",
        "collision_box": parent / f"{stem}_collision_box.glb",
        "collision_convex": parent / f"{stem}_collision_convex.glb",
    }


def export_game_sidecars_with_blender(
    source_glb: Path,
    *,
    blender: Path,
    dest_dir: Path | None = None,
) -> dict[str, Path]:
    root = project_root()
    script = root / "blender" / "export_game_sidecars.py"
    out_dir = dest_dir or source_glb.parent
    cmd = [
        str(blender),
        "--background",
        "--factory-startup",
        "--python",
        str(script),
        "--",
        str(source_glb.resolve()),
        str(out_dir.resolve()),
    ]
    completed = subprocess.run(cmd, check=False, capture_output=True, text=True)
    paths = game_sidecar_paths(source_glb)
    missing = [path for path in paths.values() if not path.is_file()]
    if completed.returncode != 0 or missing:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(f"Blender no pudo exportar LOD/colision.\n{detail}")
    if completed.stdout:
        for line in completed.stdout.splitlines():
            if line.startswith("sidecar:") or "caras" in line:
                print(line)
    return paths


def validate_with_godot(
    source_glb: Path,
    *,
    godot: Path,
    project_dir: Path,
) -> dict[str, object]:
    assets = project_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    dest = assets / "qa_asset.glb"
    shutil.copy2(source_glb, dest)
    import_cmd = [str(godot), "--headless", "--path", str(project_dir), "--import"]
    imported = subprocess.run(import_cmd, check=False, capture_output=True, text=True)
    check_cmd = [
        str(godot),
        "--headless",
        "--path",
        str(project_dir),
        "--script",
        "res://qa_check.gd",
    ]
    checked = subprocess.run(check_cmd, check=False, capture_output=True, text=True)
    output = "\n".join(
        part for part in ((imported.stdout or ""), (imported.stderr or ""), (checked.stdout or ""), (checked.stderr or "")) if part
    )
    summary = next((line.strip() for line in output.splitlines() if line.strip().startswith("godot_ok")), "")
    ok = imported.returncode == 0 and checked.returncode == 0 and bool(summary)
    if summary:
        print(summary)
    return {
        "ok": ok,
        "summary": summary or "Godot no confirmo la importacion.",
        "detail": output.strip(),
        "imported_glb": str(dest),
    }
