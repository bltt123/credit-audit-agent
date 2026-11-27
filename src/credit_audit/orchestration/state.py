"""Shared graph state.

Every value is JSON-serialisable on purpose: interrupts are resumed from a
checkpoint, so the state must round-trip through the checkpointer unchanged.
Parallel branches write through the two reducers below (`merge_dicts`,
`merge_lists`) instead of overwriting each other.
"""

from __future__ import annotations

from typing import Annotated, Any, TypedDict

from credit_audit.core.logging import current_trace_id


def merge_dicts(left: dict[str, Any] | None, right: dict[str, Any] | None) -> dict[str, Any]:
    merged = dict(left or {})
    merged.update(right or {})
    return merged


def merge_lists(left: list[Any] | None, right: list[Any] | None) -> list[Any]:
    return [*(left or []), *(right or [])]


class AuditState(TypedDict, total=False):
    run_id: str
    trace_id: str
    application_id: str
    documents: list[str]
    loan_amount: float | None
    tenor_months: int | None

    irs: Annotated[dict[str, Any], merge_dicts]
    doc_types: list[str]
    extractions: Annotated[dict[str, Any], merge_dicts]

    field_values: dict[str, Any]
    income_sources: list[float]
    conflicts: list[dict[str, Any]]
    rules: list[dict[str, Any]]
    policy_hits: list[dict[str, Any]]
    company_profile: dict[str, Any] | None

    missing_documents: list[str]
    missing_fields: list[str]
    low_confidence_fields: list[str]

    decision: str
    reasons: list[dict[str, Any]]
    review: dict[str, Any] | None
    report: dict[str, Any] | None

    errors: Annotated[list[dict[str, Any]], merge_lists]


def new_state(
    *,
    run_id: str,
    application_id: str,
    documents: list[str],
    loan_amount: float | None = None,
    tenor_months: int | None = None,
) -> AuditState:
    return AuditState(
        run_id=run_id,
        trace_id=current_trace_id(),
        application_id=application_id,
        documents=documents,
        loan_amount=loan_amount,
        tenor_months=tenor_months,
        irs={},
        doc_types=[],
        extractions={},
        field_values={},
        income_sources=[],
        conflicts=[],
        rules=[],
        policy_hits=[],
        company_profile=None,
        missing_documents=[],
        missing_fields=[],
        low_confidence_fields=[],
        reasons=[],
        review=None,
        report=None,
        errors=[],
    )
