"""Loan calculator tool.

Arithmetic is exactly the kind of thing a model must not do. The tool wrapper is
the only path to it, and the permission table decides who may call it.
"""

from __future__ import annotations

from typing import Any

from credit_audit.core.permissions import ensure_tool_allowed
from credit_audit.rules.metrics import monthly_payment

SCHEMA: dict[str, Any] = {
    "name": "calculator.payment",
    "description": "Annuity monthly payment for a principal, tenor and annual rate.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "principal": {"type": "number"},
            "tenor_months": {"type": "integer"},
            "annual_rate": {"type": "number", "default": 0.06},
        },
        "required": ["principal", "tenor_months"],
    },
}


def payment(
    principal: float, tenor_months: int, annual_rate: float = 0.06, *, role: str = "risk_rules"
) -> dict[str, Any]:
    ensure_tool_allowed("calculator", role)
    return {
        "monthly_payment": round(monthly_payment(float(principal), int(tenor_months), float(annual_rate)), 2),
        "principal": principal,
        "tenor_months": tenor_months,
        "annual_rate": annual_rate,
    }
