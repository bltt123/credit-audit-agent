"""Rule-level assertions.

Decision labels are coarse; this verifier checks that the *specific* rule fired (or
did not) so a case that happens to land on the right label for the wrong reason is
still counted as a failure.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from credit_audit.domain.decision import AuditReport


@dataclass(slots=True)
class RuleVerdict:
    ok: bool
    notes: list[str] = field(default_factory=list)


def check_rules(report: AuditReport, expectation: dict[str, Any] | None) -> RuleVerdict:
    if not expectation:
        return RuleVerdict(ok=True)

    fired = {rule.rule_id for rule in report.rules if not rule.passed}
    evaluated = {rule.rule_id for rule in report.rules}
    notes: list[str] = []

    for rule_id in expectation.get("must_fail", []):
        if rule_id not in fired:
            notes.append(f"{rule_id} should have failed (evaluated={rule_id in evaluated})")
    for rule_id in expectation.get("must_pass", []):
        if rule_id in fired:
            notes.append(f"{rule_id} should have passed")
        elif rule_id not in evaluated:
            notes.append(f"{rule_id} was never evaluated")
    return RuleVerdict(ok=not notes, notes=notes)
