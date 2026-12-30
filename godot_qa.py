"""Importa un GLB en el proyecto QA de Godot y comprueba malla y AABB."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mcp_utils import project_root, resolve_project_path
from mesh_pipeline import find_godot, validate_with_godot


def main() -> None:
    parser = argparse.ArgumentParser(prog="godot-qa", description="QA headless de un GLB en Godot 4.")
    parser.add_argument("--malla", type=Path, required=True, help="GLB a importar")
    args = parser.parse_args()
    root = project_root()
    glb = resolve_project_path(args.malla, root)
    if not glb.is_file():
        raise SystemExit(f"No existe la malla: {glb}")
    godot = find_godot()
    if godot is None:
        raise SystemExit("Godot no encontrado. Instala Godot 4 o define GODOT_BIN.")
    report = validate_with_godot(glb, godot=godot, project_dir=root / "godot_qa")
    print(report["summary"])
    if not report["ok"]:
        raise SystemExit(report.get("detail") or "QA de Godot fallida")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
