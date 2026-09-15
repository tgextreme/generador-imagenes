import argparse
import asyncio
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from mcp_utils import ensure_venv, mcp_server_params, project_root, tool_text


async def main(args: argparse.Namespace) -> None:
    root = project_root()
    ensure_venv(root)

    async with stdio_client(mcp_server_params(root)) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            response = await session.list_tools()
            tool_names = sorted(tool.name for tool in response.tools)
            print(f"MCP conectado: {len(tool_names)} herramientas")
            print(", ".join(tool_names))

            if "server_info" not in tool_names:
                raise RuntimeError("El MCP no publico la herramienta server_info")

            info = await session.call_tool("server_info", {})
            if info.is_error:
                raise RuntimeError(f"server_info fallo: {tool_text(info)}")
            print(tool_text(info))

            if args.launch:
                launched = await session.call_tool(
                    "launch_comfyui",
                    {"extra_args": ["--disable-auto-launch"]},
                )
                if launched.is_error:
                    raise RuntimeError(f"El arranque MCP fallo: {tool_text(launched)}")
                print("ComfyUI arrancado en segundo plano por Comfy MCP.")

                running = await session.call_tool("server_info", {})
                if running.is_error:
                    raise RuntimeError(f"server_info tras arrancar fallo: {tool_text(running)}")
                print(tool_text(running))

            if args.generate:
                workflow = root / "workflows" / "sdxl-smoke-test.json"
                if not workflow.is_file():
                    raise SystemExit(f"No existe: {workflow}")

                validation = await session.call_tool(
                    "validate_workflow",
                    {"workflow_path": str(workflow.resolve())},
                )
                if validation.is_error:
                    raise RuntimeError(f"La validacion fallo: {tool_text(validation)}")
                print("Workflow validado por Comfy MCP.")

                result = await session.call_tool(
                    "run_workflow",
                    {
                        "workflow_path": str(workflow.resolve()),
                        "wait": True,
                        "timeout_seconds": 600,
                    },
                )
                if result.is_error:
                    raise RuntimeError(f"La generacion fallo: {tool_text(result)}")
                print("Generacion completada por Comfy MCP:")
                print(tool_text(result))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prueba de extremo a extremo de Comfy MCP")
    parser.add_argument("--launch", action="store_true", help="Prueba launch_comfyui")
    parser.add_argument("--generate", action="store_true", help="Ejecuta smoke SDXL")
    return parser.parse_args()


if __name__ == "__main__":
    try:
        asyncio.run(main(parse_args()))
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except (RuntimeError, SystemExit) as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1) from None
