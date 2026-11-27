"""MCP client: in-process lookup for the pipeline, stdio client for the demo."""

from __future__ import annotations

import json
import subprocess
import sys
from typing import Any

from credit_audit.integrations.mcp import server


def lookup_company(name: str) -> dict[str, Any]:
    """In-process call used by the risk node (no subprocess in tests)."""
    result = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "company_registry.lookup", "arguments": {"name": name}},
        }
    )
    if "error" in result:
        return {"error": result["error"]["message"]}
    text = result["result"]["content"][0]["text"]
    return json.loads(text)


class StdioMcpClient:
    """Child-process client, used by `python -m credit_audit.cli mcp-demo`."""

    def __init__(
        self, command: tuple[str, ...] = (sys.executable, "-m", "credit_audit.integrations.mcp.server")
    ) -> None:
        self._process = subprocess.Popen(  # noqa: S603 - fixed argv, no shell
            list(command),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        assert self._process.stdin and self._process.stdout
        message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
        self._process.stdin.write(json.dumps(message) + "\n")
        self._process.stdin.flush()
        line = self._process.stdout.readline()
        return json.loads(line)

    def close(self) -> None:
        if self._process.stdin:
            self._process.stdin.close()
        self._process.terminate()
        self._process.wait(timeout=5)
