from __future__ import annotations

import importlib.util

import pytest

from credit_audit.core.config import Settings
from credit_audit.core.lifecycle import Runtime
from credit_audit.services.audit_service import AuditService
from credit_audit.testing.synth import Case

pytestmark = [
    pytest.mark.langgraph,
    pytest.mark.skipif(importlib.util.find_spec("langgraph.graph") is None, reason="langgraph not installed"),
]


def _service(runtime: Runtime) -> AuditService:
    from langgraph.checkpoint.memory import InMemorySaver

    return AuditService(runtime, checkpointer=InMemorySaver())


def test_graph_clean_run_completes(runtime: Runtime, settings: Settings, clean_case: Case) -> None:
    service = _service(runtime)
    outcome = service.run(
        application_id=clean_case.case_id,
        documents=clean_case.documents,
        loan_amount=clean_case.loan_amount,
        tenor_months=clean_case.tenor_months,
        engine="langgraph",
    )
    assert outcome.report is not None
    assert outcome.report.decision.value == "auto_approve"


def test_graph_interrupt_then_resume(runtime: Runtime, conflict_case: Case) -> None:
    service = _service(runtime)
    outcome = service.run(
        application_id=conflict_case.case_id,
        documents=conflict_case.documents,
        loan_amount=conflict_case.loan_amount,
        tenor_months=conflict_case.tenor_months,
        engine="langgraph",
    )
    assert outcome.awaiting_review, "conflicting income must pause for a reviewer"

    resumed = service.review(outcome.run_id, outcome="approve", approver="unit-test")
    assert resumed.report is not None
    assert resumed.report.decision.value == "auto_approve"
    assert any(reason.code.value == "manual_override" for reason in resumed.report.reasons)
