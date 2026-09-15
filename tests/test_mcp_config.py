from __future__ import annotations

import json
from pathlib import Path

import pytest

from mcp_config import load_config, register_server, write_codex_config


def test_register_merges_env_and_preserves_other_servers(tmp_path: Path) -> None:
    config_path = tmp_path / "mcp.json"
    config_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "other-server": {"command": "echo"},
                    "comfy-mcp": {
                        "env": {"COMFY_BIN": "old.exe", "CUSTOM": "keep-me"},
                    },
                }
            }
        ),
        encoding="utf-8",
    )

    entry = {
        "type": "stdio",
        "command": "python.exe",
        "args": ["run-comfy-mcp.py"],
        "cwd": str(tmp_path),
        "env": {"COMFY_BIN": "new.exe"},
    }

    register_server(config_path, entry)
    config = json.loads(config_path.read_text(encoding="utf-8"))

    assert "other-server" in config["mcpServers"]
    comfy = config["mcpServers"]["comfy-mcp"]
    assert comfy["command"] == "python.exe"
    assert comfy["env"]["COMFY_BIN"] == "new.exe"
    assert comfy["env"]["CUSTOM"] == "keep-me"


def test_load_config_rejects_invalid_json(tmp_path: Path) -> None:
    bad = tmp_path / "mcp.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(SystemExit, match="mcp.json invalido"):
        load_config(bad)


def test_write_codex_config(tmp_path: Path) -> None:
    entry = {
        "command": r"C:\proj\.venv\Scripts\python.exe",
        "args": [r"C:\proj\run-comfy-mcp.py"],
        "cwd": r"C:\proj",
        "env": {"COMFY_BIN": r"C:\proj\.venv\Scripts\comfy.exe"},
    }
    target = tmp_path / ".codex" / "config.toml"
    write_codex_config(target, entry)
    text = target.read_text(encoding="utf-8")
    assert "mcp_servers.comfy-mcp" in text
    assert "COMFY_BIN" in text
    assert "startup_timeout_sec = 30" in text
