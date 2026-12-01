"""Test the staged marimo package (sdist ships no tests).

Checks that the bundled GitHub Copilot language server keeps only the macOS
binaries for this architecture, single-architecture and validly signed, and
that its ripgrep runs. marimo imports zmq, the MCP SDK and httpx2 only when
they are used, so this also renders markdown with the pymdown-extensions marimo enables, binds the zmq
sockets of an app host (used to run several apps), sets up both MCP servers,
lists the notebook server's tools through an in-process MCP client, and
connects marimo's MCP client transports, which fails on a missing or broken
dependency.

Run with PYTHONPATH set to the destroot site-packages.
"""

import os
import platform
import subprocess
import sys
import tempfile

SERVE = "--serve-stdio"

if len(sys.argv) > 1 and sys.argv[1] == SERVE:
    from mcp.server import MCPServer

    server = MCPServer("MacPorts test")

    @server.tool()
    def echo(text: str) -> str:
        """Return the text."""
        return text

    server.run("stdio")
    sys.exit(0)


import anyio
from starlette.applications import Starlette

import marimo
from marimo._config.config_schema import (
    MCPServerStdioConfig,
    MCPServerStreamableHttpConfig,
)
from marimo._mcp.code_server.main import setup_code_mcp_server
from marimo._mcp.dependencies import require_mcp_dependencies
from marimo._mcp.server.main import setup_mcp_server
from marimo._server.ai.mcp.config import MCPServerDefinitionFactory
from marimo._server.ai.mcp.transport import (
    StdioTransportConnector,
    StreamableHTTPTransportConnector,
)
from marimo._session.app_host.connection import AppHostConnection


def check(condition, message):
    if not condition:
        sys.exit(f"FAIL: {message}")
    print(f"ok: {message}")


async def main():
    from mcp import Client

    app = Starlette()
    setup_mcp_server(app)
    check(app.routes[0].path == "/mcp", "the notebook MCP server is mounted")
    async with Client(app.state.mcp) as client:
        tools = await client.list_tools()
    check(len(tools.tools) > 0,
          f"the notebook MCP server lists {len(tools.tools)} tools")

    code_app = Starlette()
    setup_code_mcp_server(code_app)
    check(code_app.routes[0].path == "/mcp",
          "the Code Mode MCP server is mounted")

    stdio = MCPServerDefinitionFactory.from_config("test", MCPServerStdioConfig(
        command=sys.executable,
        args=[os.path.abspath(__file__), SERVE],
        env={"PYTHONPATH": os.environ["PYTHONPATH"], "PYTHONNOUSERSITE": "1"},
    ))
    async with Client(StdioTransportConnector().create(stdio)) as client:
        result = await client.call_tool("echo", {"text": "MacPorts"})
    check(result.structured_content == {"result": "MacPorts"},
          "the stdio MCP client transport calls a tool")

    http = MCPServerDefinitionFactory.from_config(
        "test", MCPServerStreamableHttpConfig(url="http://127.0.0.1:9/mcp"))
    check(StreamableHTTPTransportConnector().create(http) is not None,
          "the streamable HTTP MCP client transport is created")


staged = os.path.realpath(os.environ.get("PYTHONPATH", "").split(os.pathsep)[0])
check(os.path.realpath(marimo.__file__).startswith(staged + os.sep),
      f"marimo {marimo.__version__} imported from {staged}")

machine = platform.machine()
keep = {"arm64": "arm64", "x86_64": "x64"}[machine]
copilot = os.path.join(os.path.dirname(marimo.__file__), "_lsp", "copilot")
for kind in ("bin", "compiled"):
    kept = [(name, sorted(os.listdir(os.path.join(copilot, kind, name))))
            for name in sorted(os.listdir(os.path.join(copilot, kind)))]
    check(kept == [("darwin", [keep])],
          f"copilot {kind}/ keeps only darwin/{keep}")
binaries = [os.path.join(copilot, "bin", "darwin", keep, "rg")] + sorted(
    entry.path for entry in os.scandir(
        os.path.join(copilot, "compiled", "darwin", keep)))
for binary in binaries:
    archs = subprocess.run(["/usr/bin/lipo", "-archs", binary], check=True,
                           capture_output=True, text=True).stdout.split()
    signed = subprocess.run(["/usr/bin/codesign", "-v", binary],
                            capture_output=True).returncode == 0
    check(archs == [machine] and signed,
          f"{os.path.basename(binary)} is {machine} only and validly signed")
rg = subprocess.run([binaries[0], "--version"], check=True,
                    capture_output=True, text=True).stdout
check(rg.startswith("ripgrep "), f"bundled {rg.splitlines()[0]} runs")

html = marimo.md(
    "~~old~~ ++ctrl+c++\n\n- [x] done\n\n"
    "```python\nprint(1)\n```\n\n/// details | More\nbody\n///\n").text
for fragment in ("<del>old</del>", "<kbd", "task-list", 'class="nb"', "<details"):
    check(fragment in html, f"markdown renders {fragment}")

with tempfile.TemporaryDirectory() as tmp:
    notebook = os.path.join(tmp, "notebook.py")
    with open(notebook, "w", encoding="utf-8") as handle:
        handle.write("import marimo\napp = marimo.App()\n")
    connection, _ = AppHostConnection.create(notebook)
    connection.close()
check(True, "an app host binds and closes its zmq sockets")

require_mcp_dependencies()
check(True, "the MCP SDK has a version marimo supports")

anyio.run(main)
