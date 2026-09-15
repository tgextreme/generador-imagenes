"""Lectura y escritura de configuracion MCP para Cursor."""

from __future__ import annotations

import json
from pathlib import Path


def load_config(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"mcp.json invalido ({path}): {exc}") from exc
    if not isinstance(config, dict):
        raise SystemExit(f"mcp.json debe ser un objeto JSON, no {type(config).__name__}")
    return config


def write_config(path: Path, config: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def register_server(path: Path, entry: dict, server_name: str = "comfy-mcp") -> None:
    config = load_config(path)
    servers = config.setdefault("mcpServers", {})
    existing = servers.get(server_name, {})
    merged = {**entry, "env": {**existing.get("env", {}), **entry["env"]}}
    servers[server_name] = merged
    write_config(path, config)


def write_codex_config(path: Path, entry: dict) -> None:
    command = entry["command"].replace("\\", "\\\\")
    args = ", ".join(f"'{arg.replace(chr(92), chr(92)*2)}'" for arg in entry["args"])
    cwd = entry["cwd"].replace("\\", "\\\\")
    comfy_bin = entry["env"]["COMFY_BIN"].replace("\\", "\\\\")
    content = f"""[mcp_servers.comfy-mcp]
command = '{command}'
args = [{args}]
cwd = '{cwd}'
startup_timeout_sec = 30
tool_timeout_sec = 600

[mcp_servers.comfy-mcp.env]
COMFY_BIN = '{comfy_bin}'
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
