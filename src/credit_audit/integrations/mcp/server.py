"""Minimal MCP-style server over stdio (line-delimited JSON-RPC 2.0).

Implements the three methods a client actually needs to exercise a tool:
`initialize`, `tools/list`, `tools/call`. Transport is stdio; swapping in
Streamable HTTP means replacing `main()` only - the handler is transport-free.

Run: python -m credit_audit.integrations.mcp.server
"""

from __future__ import annotations

import json
import sys
from typing import Any

from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.core.permissions import ensure_tool_allowed

PROTOCOL_VERSION = "2025-06-18"
SERVER_INFO = {"name": "credit-audit-registry", "version": "0.1.0"}

_REGISTRY: dict[str, dict[str, Any]] = {
    "WELAB LIMITED": {"status": "active", "incorporation": "2013-06-11", "sector": "fintech", "risk": "low"},
    "WELEND DIGITAL LIMITED": {
        "status": "active",
        "incorporation": "2016-02-04",
        "sector": "fintech",
        "risk": "low",
    },
    "KOWLOON TRADING CO": {
        "status": "dissolved",
        "incorporation": "2009-01-20",
        "sector": "wholesale",
        "risk": "high",
    },
    "NORTH POINT LOGISTICS": {
        "status": "active",
        "incorporation": "2018-09-30",
        "sector": "logistics",
        "risk": "medium",
    },
}

TOOLS = [
    {
        "name": "company_registry.lookup",
        "description": "Look up an incorporated company by its registered name. Read-only.",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "registered company name"}},
            "required": ["name"],
        },
    }
]


def _lookup(name: str) -> dict[str, Any]:
    record = _REGISTRY.get(name.strip().upper())
    if record is None:
        raise AppError(ErrorCode.TOOL_FAILED, f"company not found: {name}", details={"name": name})
    return {"name": name.strip().upper(), **record}


def handle(request: dict[str, Any], *, role: str = "risk_rules") -> dict[str, Any]:
    method = request.get("method")
    request_id = request.get("id")

    def ok(result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def error(code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok(
            {"protocolVersion": PROTOCOL_VERSION, "serverInfo": SERVER_INFO, "capabilities": {"tools": {}}}
        )
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        params = request.get("params") or {}
        tool = params.get("name", "")
        if tool != "company_registry.lookup":
            return error(-32601, f"unknown tool: {tool}")
        ensure_tool_allowed("mcp.company_registry", role)
        try:
            payload = _lookup(str((params.get("arguments") or {}).get("name", "")))
        except AppError as exc:
            return error(-32000, f"{exc.code.value}: {exc.message}")
        return ok(
            {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}], "isError": False}
        )
    return error(-32601, f"unknown method: {method}")


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            response = handle(json.loads(line))
        except json.JSONDecodeError as exc:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
        sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
