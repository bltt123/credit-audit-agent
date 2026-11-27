"""Hand-written control flow - the same nodes, a different scheduler.

Purpose (ADR-001): be able to answer "so what does LangGraph actually buy you?"
with code rather than an opinion. This module must stay readable in one sitting
and must never import a graph framework.

What it reproduces: sequential nodes, document-level parallelism, reducers,
retry via the extractor, review resolution.
What it does not: durable checkpoints, mid-graph resume, streaming, time travel.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.nodes.financial_extract import financial_extract
from credit_audit.orchestration.nodes.gate import gate
from credit_audit.orchestration.nodes.merge import merge
from credit_audit.orchestration.nodes.plan import plan
from credit_audit.orchestration.nodes.policy_rag import policy_rag
from credit_audit.orchestration.nodes.report import report
from credit_audit.orchestration.nodes.risk_rules import risk_rules
from credit_audit.orchestration.state import AuditState

_DICT_REDUCERS = {"irs", "extractions"}
_APPROVALS = {"approve", "approved", "pass", "ok"}


def apply_update(state: AuditState, update: dict[str, Any] | None) -> AuditState:
    if not update:
        return state
    for key, value in update.items():
        if value is None and key != "review":
            continue
        if key in _DICT_REDUCERS:
            state[key] = {**(state.get(key) or {}), **value}  # type: ignore[misc]
        elif key == "errors":
            state[key] = [*(state.get(key) or []), *(value or [])]  # type: ignore[misc]
        else:
            state[key] = value  # type: ignore[literal-required]
    return state


def resolve_review(state: AuditState) -> dict[str, Any]:
    from credit_audit.domain.decision import Reason, ReasonCode

    review = state.get("review") or {}
    outcome = str(review.get("outcome", "")).lower()
    decision = "auto_approve" if outcome in _APPROVALS else "reject"
    reasons = list(state.get("reasons") or [])
    reasons.append(
        Reason(
            code=ReasonCode.MANUAL_OVERRIDE,
            message=f"人工复核结论：{outcome or 'unresolved'}",
            severity="info",
        ).model_dump(mode="json")
    )
    return {"decision": decision, "reasons": reasons}


def run_minimal(ctx: RunContext, state: AuditState) -> tuple[AuditState, bool]:
    """Run the pipeline. Returns (state, awaiting_review)."""
    state = apply_update(state, plan(ctx, state))

    doc_ids = list((state.get("irs") or {}).keys())
    if doc_ids:
        with ThreadPoolExecutor(max_workers=min(4, len(doc_ids))) as pool:
            futures = [pool.submit(financial_extract, ctx, {**state, "doc_id": doc_id}) for doc_id in doc_ids]
            for future in futures:
                state = apply_update(state, future.result())

    state = apply_update(state, merge(ctx, state))

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(risk_rules, ctx, state), pool.submit(policy_rag, ctx, state)]
        for future in futures:
            state = apply_update(state, future.result())

    state = apply_update(state, gate(ctx, state))

    if state.get("decision") == "human_review" and not state.get("review"):
        return state, True
    if state.get("review"):
        state = apply_update(state, resolve_review(state))

    state = apply_update(state, report(ctx, state))
    return state, False


def resume_minimal(ctx: RunContext, state: AuditState, review: dict[str, Any]) -> tuple[AuditState, bool]:
    """Resume from the pending state.

    The state is held by the caller, not by a checkpointer - which is precisely
    the limitation that motivates ADR-003.
    """
    state = apply_update(state, {"review": review})
    state = apply_update(state, resolve_review(state))
    state = apply_update(state, report(ctx, state))
    return state, False
