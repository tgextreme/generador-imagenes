"""Utilidades compartidas para scripts del proyecto."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from mcp import StdioServerParameters


def project_root() -> Path:
    return Path(__file__).resolve().parent


def venv_python(root: Path | None = None) -> Path:
    root = root or project_root()
    return root / ".venv" / "Scripts" / "python.exe"


def comfy_bin(root: Path | None = None) -> Path:
    root = root or project_root()
    return root / ".venv" / "Scripts" / "comfy.exe"


def ensure_venv(root: Path | None = None) -> Path:
    root = root or project_root()
    python = venv_python(root)
    if not python.is_file():
        raise SystemExit(
            f"No existe el entorno virtual: {python}\nEjecuta .\\setup.cmd primero."
        )
    return python


def mcp_server_params(root: Path | None = None) -> StdioServerParameters:
    root = root or project_root()
    ensure_venv(root)
    return StdioServerParameters(
        command=str(venv_python(root)),
        args=[str(root / "run-comfy-mcp.py")],
        cwd=root,
        env={
            **os.environ,
            "COMFY_BIN": str(comfy_bin(root)),
        },
    )


def tool_text(result) -> str:
    chunks: list[str] = []
    for item in result.content:
        if getattr(item, "type", None) == "text":
            chunks.append(item.text)
    return "\n".join(chunks)


def resolve_project_path(path: Path, root: Path | None = None) -> Path:
    root = root or project_root()
    return path if path.is_absolute() else root / path


def build_mcp_entry(root: Path | None = None) -> dict:
    root = root or project_root()
    return {
        "type": "stdio",
        "command": str(venv_python(root)),
        "args": [str(root / "run-comfy-mcp.py")],
        "cwd": str(root),
        "env": {
            "COMFY_BIN": str(comfy_bin(root)),
        },
    }
