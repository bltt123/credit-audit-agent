"""Tool-level permissions (default deny).

Model-facing capability is a security boundary, not a coding convenience: a node
only gets the tools listed for its role. This is the runtime half of
`docs/threat-model.md`; the other half is grounding evidence to the parsed IR.
"""

from __future__ import annotations

from collections.abc import Iterable

from credit_audit.core.errors import AppError, ErrorCode

Role = str

# Tool name -> roles allowed to call it. Anything absent is denied.
TOOL_POLICY: dict[str, frozenset[Role]] = {
    "calculator": frozenset({"supervisor", "risk_rules"}),
    "policy_search": frozenset({"policy_rag", "report"}),
    "document_ocr": frozenset({"supervisor"}),
    "run_read": frozenset({"supervisor", "report", "reviewer"}),
    "run_write": frozenset({"report", "reviewer"}),
    "mcp.company_registry": frozenset({"risk_rules"}),
}


def ensure_tool_allowed(tool: str, role: Role) -> None:
    roles = TOOL_POLICY.get(tool, frozenset())
    if role not in roles:
        raise AppError(
            ErrorCode.PERMISSION_DENIED,
            f"role '{role}' may not call tool '{tool}'",
            details={"tool": tool, "role": role, "allowed_roles": sorted(roles)},
        )


def allowed_tools(role: Role) -> list[str]:
    return sorted(tool for tool, roles in TOOL_POLICY.items() if role in roles)


def describe_policy() -> dict[str, Iterable[str]]:
    return {tool: sorted(roles) for tool, roles in TOOL_POLICY.items()}
