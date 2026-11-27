"""Rule branch: deterministic evaluation plus an optional registry lookup.

The registry call goes through the MCP tool boundary and the permission table, so
the node cannot reach a tool its role is not granted. A failed lookup is recorded
as an error and does not change the decision - external data is advisory here.
"""

from __future__ import annotations

from typing import Any

from credit_audit.core.errors import AppError
from credit_audit.core.permissions import ensure_tool_allowed
from credit_audit.integrations.mcp.client import lookup_company
from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.state import AuditState
from credit_audit.rules.engine import Facts, evaluate, headline_metrics


def risk_rules(ctx: RunContext, state: AuditState) -> dict[str, Any]:
    with ctx.tracer.span("node.risk_rules") as span:
        values = state.get("field_values") or {}
        facts = Facts(
            fields=values,
            loan_amount=state.get("loan_amount"),
            tenor_months=state.get("tenor_months"),
            income_sources=list(state.get("income_sources") or []),
            missing_documents=list(state.get("missing_documents") or []),
        )
        results = evaluate(facts)
        metrics = headline_metrics(facts)
        span.attributes.update(
            {
                "rules": len(results),
                "failed": sum(1 for result in results if not result.passed),
                **{f"metric.{key}": value for key, value in metrics.items()},
            }
        )

        company_profile: dict[str, Any] | None = None
        errors: list[dict[str, Any]] = []
        employer = values.get("employer")
        if employer:
            try:
                ensure_tool_allowed("mcp.company_registry", "risk_rules")
                company_profile = lookup_company(str(employer))
            except AppError as exc:
                errors.append({**exc.to_payload(), "stage": "company_registry"})

        return {
            "rules": [result.model_dump(mode="json") for result in results],
            "company_profile": company_profile,
            "errors": errors,
        }
