import os
from pathlib import Path


project_root = Path(__file__).resolve().parent
scripts_dir = project_root / ".venv" / "Scripts"
os.environ["PATH"] = str(scripts_dir) + os.pathsep + os.environ.get("PATH", "")

try:
    from comfy_mcp.server import main  # noqa: E402
except ImportError:
    raise SystemExit(
        "comfy_mcp no instalado. Ejecuta .\\setup.cmd o activa .venv\\Scripts\\activate"
    ) from None


if __name__ == "__main__":
    main()
