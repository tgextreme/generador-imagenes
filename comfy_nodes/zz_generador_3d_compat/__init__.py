"""Compatibilidad UltraTex + GameAsset-Tex-4B con ComfyUI 0.35.2.

UltraTex 2.3.16 espera APIs de Flux posteriores a ComfyUI 0.35.2:
`modulated_norm`, `preferred_attention` y `AttentionTensorContainer` en
`flux.math.attention`. Este nodo aplica el parche al cargar los custom nodes.
"""

from __future__ import annotations

import contextlib
from typing import Any

class Generador3DCompatPatch:
    """Aplica el parche UltraTex/ComfyUI 0.35.2 justo antes del muestreo."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"model": ("MODEL",)}}

    RETURN_TYPES = ("MODEL",)
    FUNCTION = "patch"
    CATEGORY = "generador-imagenes"

    def patch(self, model):
        install()
        return (model,)


NODE_CLASS_MAPPINGS: dict[str, Any] = {
    "Generador3DCompatPatch": Generador3DCompatPatch,
}
NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "Generador3DCompatPatch": "Compat UltraTex ComfyUI 0.35.2",
}


def _patch_flux_layers() -> None:
    try:
        from comfy.ldm.flux import layers as flux_layers
    except Exception:
        return
    if hasattr(flux_layers, "modulated_norm"):
        return

    def modulated_norm(x, norm, scale, shift, modulation_dims=None):
        return flux_layers.apply_mod(norm(x), 1 + scale, shift, modulation_dims)

    flux_layers.modulated_norm = modulated_norm


def _unwrap_attention_tensor(value: Any) -> Any:
    take = getattr(value, "take", None)
    if callable(take) and hasattr(value, "tensor"):
        return take()
    return value


def _patch_flux_attention() -> None:
    try:
        from comfy.ldm.flux import math as flux_math
    except Exception:
        return
    original = getattr(flux_math, "attention", None)
    if original is None or getattr(original, "_generador_3d_compat", False):
        return

    def attention(*args: Any, preferred_attention: Any = None, **kwargs: Any):
        if args:
            args = tuple(
                _unwrap_attention_tensor(item) if index < 3 else item
                for index, item in enumerate(args)
            )
        for key in ("q", "k", "v"):
            if key in kwargs:
                kwargs[key] = _unwrap_attention_tensor(kwargs[key])
        return original(*args, **kwargs)

    attention._generador_3d_compat = True  # type: ignore[attr-defined]
    flux_math.attention = attention


def _ensure_block_attention(dm: Any) -> None:
    for block in getattr(dm, "single_blocks", ()) or ():
        if not hasattr(block, "comfy_attention"):
            block.comfy_attention = None


def _ultratex_package_name() -> str | None:
    import sys
    from pathlib import Path

    for name, module in list(sys.modules.items()):
        if module is None:
            continue
        file = getattr(module, "__file__", None)
        if not file:
            continue
        path = Path(file)
        if path.name == "__init__.py" and path.parent.name == "ComfyUI-UltraTex":
            return name
    return None


def _load_ultratex_optim():
    import importlib
    import sys

    package = _ultratex_package_name()
    if package:
        return importlib.import_module(f"{package}.vendor.optim")
    for module_name, module in list(sys.modules.items()):
        if module is None:
            continue
        if module_name.endswith(".vendor.optim") and hasattr(module, "chunked_model"):
            return module
        file = getattr(module, "__file__", "") or ""
        if file.replace("\\", "/").endswith("ComfyUI-UltraTex/vendor/optim.py"):
            return module
    return None


def _patch_ultratex() -> None:
    optim = _load_ultratex_optim()
    if optim is None or getattr(optim, "_generador_3d_compat", False):
        return

    attrs = tuple(getattr(optim, "_SINGLE_ATTRS", ()))
    if "comfy_attention" in attrs:
        optim._SINGLE_ATTRS = tuple(item for item in attrs if item != "comfy_attention")

    original_chunked = optim.chunked_model

    @contextlib.contextmanager
    def chunked_model(dm, transformer_options, chunk):
        _ensure_block_attention(dm)
        with original_chunked(dm, transformer_options, chunk) as topts:
            yield topts

    optim.chunked_model = chunked_model
    optim._generador_3d_compat = True
    print("[generador-3d] Parche UltraTex aplicado para ComfyUI 0.35.2", flush=True)


def install() -> None:
    _patch_flux_layers()
    _patch_flux_attention()
    _patch_ultratex()


def _retry_install() -> None:
    import threading
    import time

    def worker() -> None:
        for _ in range(80):
            install()
            time.sleep(0.15)

    threading.Thread(target=worker, daemon=True).start()


install()
_retry_install()
