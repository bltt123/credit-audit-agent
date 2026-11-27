"""Optional LLM judge - qualitative only, never part of the pass/fail gate.

Rules of use:
- the judge must be a different model family from the audit provider;
- with the mock provider this returns `None` (no synthetic judge scores);
- its score is reported separately and never overrides a deterministic verdict.
"""

from __future__ import annotations

from typing import Any

from credit_audit.domain.decision import AuditReport
from credit_audit.domain.llm import LLMClient, TextRequest

_RUBRIC = (
    "You are grading an audit report. Score 1-5 on: (a) does every claim cite a document, "
    "(b) is the decision consistent with the stated reasons, (c) would a reviewer need to re-read the "
    'raw documents to understand it. Reply as JSON: {"score": <1-5>, "rationale": "..."}.'
)


def judge_report(judge: LLMClient, report: AuditReport) -> dict[str, Any] | None:
    if getattr(judge, "name", "mock") == "mock":
        return None
    user = (
        f"application: {report.application_id}\ndecision: {report.decision.value}\n"
        f"reasons: {[reason.message for reason in report.reasons]}\n"
        f"summary: {report.summary}\n"
    )
    response = judge.text(TextRequest(system=_RUBRIC, user=user, temperature=0.0, max_tokens=300))
    return {"raw": response.text, "model": response.usage.model}
