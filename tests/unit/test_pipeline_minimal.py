from __future__ import annotations

from credit_audit.core.lifecycle import Runtime
from credit_audit.retrieval.index import get_policy_index, tokenize
from credit_audit.services.audit_service import AuditService
from credit_audit.testing.synth import Case


def test_tokenize_emits_cjk_bigrams() -> None:
    assert "逾期" in tokenize("逾期记录")
    assert "dsr" in tokenize("DSR limit")


def test_policy_index_prefers_tagged_clause() -> None:
    index = get_policy_index()
    hits = index.search("逾期次数 政策", k=3, tags={"delinquency"})
    assert hits and hits[0].clause_id == "P-003"


def test_clean_application_is_auto_approved_with_evidence(runtime: Runtime, clean_case: Case) -> None:
    outcome = AuditService(runtime).run(
        application_id=clean_case.case_id,
        documents=clean_case.documents,
        loan_amount=clean_case.loan_amount,
        tenor_months=clean_case.tenor_months,
    )
    assert outcome.report is not None, "clean application must not stop for review"
    assert outcome.report.decision.value == "auto_approve"
    assert outcome.report.fields, "report must carry extracted fields"
    for field in outcome.report.fields.values():
        assert field.evidence, f"{field.name} has no evidence"
    assert outcome.report.policy_hits, "clean applications still cite the policy they satisfied"


def test_conflicting_income_goes_to_human_review(runtime: Runtime, conflict_case: Case) -> None:
    outcome = AuditService(runtime).run(
        application_id=conflict_case.case_id,
        documents=conflict_case.documents,
        loan_amount=conflict_case.loan_amount,
        tenor_months=conflict_case.tenor_months,
    )
    assert outcome.awaiting_review or (outcome.report and outcome.report.decision.value == "human_review")
    if outcome.report is not None:
        assert outcome.report.conflicts, "conflict must be recorded, not silently resolved"
