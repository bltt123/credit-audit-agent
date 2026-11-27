"""Decision verifier: label match plus internal consistency.

A `reject` with no blocking reason, or an `auto_approve` carrying a warning, is a
bug even when the label happens to match - so both are checked.
"""

from __future__ import annotations

from dataclasses import dataclass

from credit_audit.domain.decision import AuditReport, Decision


@dataclass(slots=True)
class DecisionVerdict:
    ok: bool
    expected: str
    actual: str
    notes: list[str]


def check_decision(report: AuditReport, expected: str) -> DecisionVerdict:
    notes: list[str] = []
    actual = report.decision.value
    if actual != expected:
        notes.append(f"expected {expected}, got {actual}")

    blocking = report.blocking_reasons()
    if report.decision is Decision.REJECT and not blocking:
        notes.append("reject without a blocking reason")
    if report.decision is Decision.AUTO_APPROVE and blocking:
        notes.append("auto_approve with a blocking reason")
    if any(reason.code.value == "evidence_unavailable" for reason in report.reasons):
        notes.append("decision mentions unavailable evidence")

    return DecisionVerdict(ok=not notes, expected=expected, actual=actual, notes=notes)
