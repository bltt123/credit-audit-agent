"""Policy search tool - the model-facing view of `retrieval/`."""

from __future__ import annotations

from typing import Any

from credit_audit.core.permissions import ensure_tool_allowed
from credit_audit.retrieval.index import get_policy_index

SCHEMA: dict[str, Any] = {
    "name": "policy.search",
    "description": "Search underwriting policy clauses by free text.",
    "inputSchema": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "k": {"type": "integer", "default": 3}},
        "required": ["query"],
    },
}


def search_policy(query: str, k: int = 3, *, role: str = "policy_rag") -> list[dict[str, Any]]:
    ensure_tool_allowed("policy_search", role)
    return [clause.model_dump(mode="json") for clause in get_policy_index().search(query, k=k)]
