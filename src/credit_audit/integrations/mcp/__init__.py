"""MCP tool layer (optional).

A real, minimal MCP server over stdio plus an in-process client. The point is to
demonstrate the tool boundary - typed schema, explicit permission, audit-able
calls - not to reimplement the protocol.
"""

from credit_audit.integrations.mcp.client import StdioMcpClient, lookup_company

__all__ = ["StdioMcpClient", "lookup_company"]
