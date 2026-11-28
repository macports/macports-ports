"""Test the staged mcp_types package (sdist ships no tests).

Run with PYTHONPATH set to the destroot site-packages; checks that the
package imports from there with the installed dependencies, and that it
parses, validates and rejects protocol messages.
"""

import importlib
import os
import pkgutil
import sys

import pydantic

import mcp_types
from mcp_types import jsonrpc, methods, version


def check(condition, message):
    if not condition:
        sys.exit(f"FAIL: {message}")
    print(f"ok: {message}")


staged = os.path.realpath(os.environ.get("PYTHONPATH", "").split(os.pathsep)[0])
check(os.path.realpath(mcp_types.__file__).startswith(staged + os.sep),
      f"mcp_types imported from {staged}")

for module in pkgutil.walk_packages(mcp_types.__path__, "mcp_types."):
    importlib.import_module(module.name)
check(True, "every mcp_types module imports")

message = jsonrpc.jsonrpc_message_adapter.validate_json(
    '{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}')
check(isinstance(message, jsonrpc.JSONRPCRequest)
      and message.method == "tools/list",
      "a JSON-RPC request parses")

handshake = version.LATEST_HANDSHAKE_VERSION
request = methods.parse_client_request(
    "tools/call", handshake, {"name": "add", "arguments": {"a": 1, "b": 2}})
check(isinstance(request, mcp_types.CallToolRequest)
      and request.params.name == "add"
      and request.params.arguments == {"a": 1, "b": 2},
      f"a tools/call request parses for protocol {handshake}")

try:
    methods.parse_client_request("tools/call", handshake, {"arguments": {}})
except pydantic.ValidationError:
    check(True, "a tools/call request without a name is rejected")
else:
    check(False, "a tools/call request without a name is rejected")

try:
    methods.parse_client_request("tools/list", "1999-01-01", None)
except ValueError:
    check(True, "an unknown protocol version is rejected")
else:
    check(False, "an unknown protocol version is rejected")

check(version.LATEST_PROTOCOL_VERSION in version.KNOWN_PROTOCOL_VERSIONS,
      f"latest protocol version is {version.LATEST_PROTOCOL_VERSION}")
