"""Policy branch: retrieve the clauses that justify (or limit) the decision.

The query is assembled from the facts that actually fired, not from the raw
document - retrieving policy for a clean application is noise, and noise is what
makes a report unreadable.
"""

from __future__ import annotations

from typing import Any

from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.state import AuditState
from credit_audit.retrieval.index import get_active_index


def _build_query(state: AuditState) -> tuple[str, set[str]]:
    values = state.get("field_values") or {}
    parts: list[str] = []
    tags: set[str] = set()
    if values.get("pls_grade"):
        parts.append(f"PLS 等级 {values['pls_grade']}")
        tags.update({"tu", "pls"})
    if values.get("delinquencies_12m") is not None:
        parts.append(f"逾期 {values['delinquencies_12m']} 次")
        tags.add("delinquency")
    if values.get("monthly_income"):
        parts.append("债务收入比 DSR 月收入")
        tags.update({"dsr", "income"})
    if state.get("conflicts"):
        parts.append("收入来源差异 一致性 人工复核")
        tags.update({"consistency", "review"})
    if state.get("missing_documents"):
        parts.append("材料完整性 补件")
        tags.add("completeness")
    if values.get("id_number") or values.get("date_of_birth"):
        parts.extend(["身份证明 HKID 校验", "年龄 18 70"])
        tags.update({"identity", "age"})
    return "；".join(parts) or "审批材料", tags


def policy_rag(ctx: RunContext, state: AuditState) -> dict[str, Any]:
    if not ctx.settings.enable_policy_rag:
        return {"policy_hits": []}
    with ctx.tracer.span("node.policy_rag") as span:
        query, tags = _build_query(state)
        hits = get_active_index(ctx.settings).search(query, k=3, tags=tags)
        span.attributes.update({"query": query, "hits": [hit.clause_id for hit in hits]})
        return {"policy_hits": [hit.model_dump(mode="json") for hit in hits]}
