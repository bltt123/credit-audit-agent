"""Report node: assemble the single object a reviewer (or an API client) reads.

Fields are rebuilt from the per-document extractions so that every value keeps its
evidence list. The narrative is templated, not generated - a report that changes
wording on every run is not auditable (ADR-005).
"""

from __future__ import annotations

from typing import Any

from credit_audit.domain.decision import AuditReport, Decision, FieldConflict, Reason, RuleResult
from credit_audit.domain.extraction import ExtractedField, ExtractionResult
from credit_audit.domain.policy import PolicyClause
from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.state import AuditState

_DECISION_TEXT = {
    Decision.AUTO_APPROVE: "通过自动审批",
    Decision.REQUEST_MORE_INFO: "需要补充材料",
    Decision.HUMAN_REVIEW: "转人工复核",
    Decision.REJECT: "拒绝",
}


def _rebuild_fields(state: AuditState) -> dict[str, ExtractedField]:
    merged: dict[str, ExtractedField] = {}
    for raw in (state.get("extractions") or {}).values():
        result = ExtractionResult.model_validate(raw)
        for name, field in result.fields.items():
            if field.value is None:
                continue
            existing = merged.get(name)
            if existing is None:
                merged[name] = field.model_copy(deep=True)
                continue
            existing.evidence.extend(field.evidence)
            existing.sources.extend(source for source in field.sources if source not in existing.sources)
            existing.confidence = max(existing.confidence, field.confidence)
    return merged


def _summary(report: AuditReport) -> str:
    head = f"{report.application_id}: {_DECISION_TEXT.get(report.decision, report.decision.value)}"
    if not report.reasons:
        return head
    bullets = "；".join(reason.message for reason in report.reasons[:3])
    return f"{head} —— {bullets}"


def report(ctx: RunContext, state: AuditState) -> dict[str, Any]:
    with ctx.tracer.span("node.report") as span:
        report_obj = AuditReport(
            application_id=state.get("application_id", "unknown"),
            decision=Decision(state.get("decision", Decision.HUMAN_REVIEW.value)),
            reasons=[Reason.model_validate(raw) for raw in state.get("reasons") or []],
            conflicts=[FieldConflict.model_validate(raw) for raw in state.get("conflicts") or []],
            fields=_rebuild_fields(state),
            rules=[RuleResult.model_validate(raw) for raw in state.get("rules") or []],
            policy_hits=[PolicyClause.model_validate(raw) for raw in state.get("policy_hits") or []],
            missing_documents=list(state.get("missing_documents") or []),
            engine=ctx.engine,
            cost_usd=ctx.cost.total_usd,
        )
        report_obj.summary = _summary(report_obj)
        span.attributes.update(
            {
                "decision": report_obj.decision.value,
                "fields": len(report_obj.fields),
                "cost_usd": report_obj.cost_usd,
            }
        )
        return {"report": report_obj.model_dump(mode="json")}
