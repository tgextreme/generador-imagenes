"""Registra comfy-mcp en Cursor (global y proyecto)."""

from __future__ import annotations

import sys
from pathlib import Path

from mcp_config import register_server, write_codex_config
from mcp_utils import build_mcp_entry, ensure_venv, project_root


def main() -> None:
    root = project_root()
    ensure_venv(root)

    mcp_entry = root / "run-comfy-mcp.py"
    if not mcp_entry.is_file():
        raise SystemExit(f"No existe el launcher MCP: {mcp_entry}")

    entry = build_mcp_entry(root)
    targets = [
        Path.home() / ".cursor" / "mcp.json",
        root / ".cursor" / "mcp.json",
        root / ".mcp.json",
    ]

    for target in targets:
        register_server(target, entry)
        print(f"Registrado comfy-mcp en {target}")

    codex_config = root / ".codex" / "config.toml"
    write_codex_config(codex_config, entry)
    print(f"Registrado comfy-mcp en {codex_config}")

    print("Recarga MCP en Cursor: Settings -> MCP -> Reload, o reinicia Cursor.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as exc:
        if exc.code:
            sys.exit(exc.code)
