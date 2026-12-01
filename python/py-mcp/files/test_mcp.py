"""Test the staged mcp package with its installed dependencies.

The sdist's own test suite needs pytest plugins and libraries that have no
port (blockbuster, logfire, inline-snapshot), so this checks instead that
every module imports, which fails on any missing dependency, and that a
client and a server exchange requests in-process, over stdio and over
streamable HTTP.

Run with PYTHONPATH set to the destroot site-packages.
"""

import importlib
import os
import pkgutil
import sys

SERVE = "--serve-stdio"


def make_server():
    from mcp.server import MCPServer

    server = MCPServer("MacPorts test")

    @server.tool()
    def add(a: int, b: int) -> int:
        """Add two numbers."""
        return a + b

    @server.resource("greeting://{name}")
    def greeting(name: str) -> str:
        """Greet someone by name."""
        return f"Hello, {name}!"

    @server.prompt()
    def summarize(text: str) -> str:
        """Summarize a piece of text."""
        return f"Summarize: {text}"

    return server


if len(sys.argv) > 1 and sys.argv[1] == SERVE:
    make_server().run("stdio")
    sys.exit(0)


import anyio
import httpx2

import mcp
from mcp import Client, StdioServerParameters
from mcp.client.streamable_http import streamable_http_client


def check(condition, message):
    if not condition:
        sys.exit(f"FAIL: {message}")
    print(f"ok: {message}")


async def exchange(client, label):
    tools = await client.list_tools()
    check([tool.name for tool in tools.tools] == ["add"],
          f"{label}: tools/list returns the tool")

    result = await client.call_tool("add", {"a": 2, "b": 3})
    check(not result.is_error and result.structured_content == {"result": 5},
          f"{label}: tools/call returns 2 + 3 = 5")

    resource = await client.read_resource("greeting://MacPorts")
    check(resource.contents[0].text == "Hello, MacPorts!",
          f"{label}: resources/read fills in the template")

    prompt = await client.get_prompt("summarize", {"text": "ports"})
    check(prompt.messages[0].content.text == "Summarize: ports",
          f"{label}: prompts/get renders the prompt")


async def main():
    for mode in ("auto", "legacy"):
        async with Client(make_server(), mode=mode) as client:
            await exchange(client, f"in-process ({mode})")

    stdio = StdioServerParameters(
        command=sys.executable,
        args=[os.path.abspath(__file__), SERVE],
        env={"PYTHONPATH": os.environ["PYTHONPATH"], "PYTHONNOUSERSITE": "1"},
    )
    async with Client(stdio) as client:
        await exchange(client, "stdio")

    server = make_server()
    app = server.streamable_http_app(json_response=True, stateless_http=True)
    async with server.session_manager.run():
        transport = httpx2.ASGITransport(app)
        async with httpx2.AsyncClient(
                transport=transport, base_url="http://127.0.0.1:8000") as http:
            connection = streamable_http_client(
                "http://127.0.0.1:8000/mcp", http_client=http)
            async with Client(connection) as client:
                await exchange(client, "streamable HTTP")


staged = os.path.realpath(os.environ.get("PYTHONPATH", "").split(os.pathsep)[0])
check(os.path.realpath(mcp.__file__).startswith(staged + os.sep),
      f"mcp imported from {staged}")

# mcp.server.fastmcp only raises an ImportError that points to MCPServer.
failed = []
for module in pkgutil.walk_packages(mcp.__path__, "mcp."):
    if module.name.endswith(".__main__") or module.name == "mcp.server.fastmcp":
        continue
    try:
        importlib.import_module(module.name)
    except ImportError as error:
        failed.append(f"{module.name}: {error}")
check(not failed, "every mcp module imports" + "".join(
    f"\n  {line}" for line in failed))

anyio.run(main)
