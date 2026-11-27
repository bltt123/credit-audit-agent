"""Human review node (LangGraph only).

`interrupt()` persists the graph at this point and returns whatever the reviewer
sends back through `Command(resume=...)`. This is the only framework-specific node;
the minimal engine has no interrupt, so it surfaces the same state as
`awaiting_review` and stops (see ADR-001).
"""

from __future__ import annotations

from typing import Any

from credit_audit.domain.decision import Decision, Reason, ReasonCode
from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.state import AuditState

_APPROVALS = {"approve", "approved", "pass", "ok"}
_REJECTIONS = {"reject", "rejected", "decline", "declined"}


def human_review(ctx: RunContext, state: AuditState) -> dict[str, Any]:
    from langgraph.types import interrupt

    payload = {
        "application_id": state.get("application_id"),
        "run_id": state.get("run_id"),
        "reasons": state.get("reasons") or [],
        "conflicts": state.get("conflicts") or [],
        "field_values": state.get("field_values") or {},
        "question": "approve or reject",
    }
    with ctx.tracer.span("node.human_review") as span:
        resume = interrupt(payload)
        review: dict[str, Any] = resume if isinstance(resume, dict) else {"outcome": str(resume)}
        outcome = str(review.get("outcome", "")).lower()
        if outcome in _APPROVALS:
            decision = Decision.AUTO_APPROVE
        elif outcome in _REJECTIONS:
            decision = Decision.REJECT
        else:
            decision = Decision.HUMAN_REVIEW
        span.attributes.update({"outcome": outcome, "decision": decision.value})

    reasons = list(state.get("reasons") or [])
    reasons.append(
        Reason(
            code=ReasonCode.MANUAL_OVERRIDE,
            message=f"人工复核结论：{outcome or 'unresolved'}",
            severity="info",
        ).model_dump(mode="json")
    )
    return {"review": review, "decision": decision.value, "reasons": reasons}
