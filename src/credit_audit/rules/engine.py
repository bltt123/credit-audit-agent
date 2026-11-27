"""Rule engine.

Each rule is a small declarative row: id, severity, policy citation, and a pure
predicate over `Facts`. Rules never call a model, never read the clock directly
(`Facts.today` is injected), and skip themselves when their inputs are absent -
missing data is the gate's job, not a rule's.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from credit_audit.domain.decision import RuleResult
from credit_audit.rules.metrics import debt_service_ratio, income_consistency, monthly_payment, relative_gap
from credit_audit.rules.validators import age_from_dob, hkid_checksum_ok

Predicate = Callable[["Facts"], "tuple[bool, str, Any, Any] | None"]


@dataclass(slots=True)
class Facts:
    fields: dict[str, Any] = field(default_factory=dict)
    loan_amount: float | None = None
    tenor_months: int | None = None
    income_sources: list[float] = field(default_factory=list)
    missing_documents: list[str] = field(default_factory=list)
    today: date = field(default_factory=date.today)

    def get(self, name: str) -> Any:
        return self.fields.get(name)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    severity: str
    description: str
    citation: str | None
    predicate: Predicate


def _dsr(facts: Facts) -> tuple[float, float] | None:
    income = facts.get("monthly_income")
    if not income or not facts.loan_amount or not facts.tenor_months:
        return None
    payment = monthly_payment(float(facts.loan_amount), int(facts.tenor_months))
    ratio = debt_service_ratio(float(facts.get("existing_debt_monthly") or 0.0), payment, float(income))
    return (ratio, payment) if ratio is not None else None


def _check_dsr_block(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    computed = _dsr(facts)
    if computed is None:
        return None
    ratio, _ = computed
    return ratio <= 0.80, f"DSR {ratio:.1%} exceeds the hard limit", ratio, 0.80


def _check_dsr_warn(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    computed = _dsr(facts)
    if computed is None:
        return None
    ratio, _ = computed
    if ratio > 0.80:
        return None
    return ratio <= 0.60, f"DSR {ratio:.1%} above the comfort band", ratio, 0.60


def _check_income_gap(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    if len(facts.income_sources) < 2:
        return None
    gap = relative_gap(max(facts.income_sources), min(facts.income_sources))
    return gap <= 0.20, f"income sources differ by {gap:.1%}", gap, 0.20


def _check_pls(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    grade = facts.get("pls_grade")
    if not grade:
        return None
    grade = str(grade).upper()
    return grade not in {"H"}, f"PLS grade {grade} is outside policy", grade, "A-G"


def _check_pls_warn(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    grade = facts.get("pls_grade")
    if not grade or str(grade).upper() == "H":
        return None
    return str(grade).upper() not in {"G"}, f"PLS grade {grade} attracts manual review", grade, "A-F"


def _check_delinquencies(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    count = facts.get("delinquencies_12m")
    if count is None:
        return None
    return int(count) <= 4, f"{count} delinquencies in 12 months", count, 4


def _check_delinquencies_warn(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    count = facts.get("delinquencies_12m")
    if count is None or int(count) > 4:
        return None
    return int(count) <= 2, f"{count} delinquencies in 12 months", count, 2


def _check_age(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    dob = facts.get("date_of_birth")
    if not dob:
        return None
    age = age_from_dob(str(dob), facts.today)
    if age is None:
        return None
    return 18 <= age <= 70, f"age {age} outside 18-70", age, "18-70"


def _check_tenor(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    if not facts.tenor_months:
        return None
    return (
        int(facts.tenor_months) <= 84,
        f"tenor {facts.tenor_months} months exceeds 84",
        facts.tenor_months,
        84,
    )


def _check_hkid(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    value = facts.get("id_number")
    if not value:
        return None
    return hkid_checksum_ok(str(value)), "HKID check digit invalid", value, "valid checksum"


def _check_exposure(facts: Facts) -> tuple[bool, str, Any, Any] | None:
    balance = facts.get("outstanding_balance")
    income = facts.get("monthly_income")
    if balance is None or not income:
        return None
    ratio = float(balance) / float(income)
    return ratio <= 12, f"existing exposure {ratio:.1f}x monthly income", round(ratio, 2), 12


RULES: tuple[Rule, ...] = (
    Rule("R-010", "block", "debt service ratio hard limit", "P-001", _check_dsr_block),
    Rule("R-011", "warn", "debt service ratio comfort band", "P-001", _check_dsr_warn),
    Rule("R-020", "warn", "income sources must agree within 20%", "P-004", _check_income_gap),
    Rule("R-030", "block", "PLS grade H is declined", "P-002", _check_pls),
    Rule("R-031", "warn", "PLS grade G needs review", "P-002", _check_pls_warn),
    Rule("R-040", "block", "more than 4 delinquencies in 12 months", "P-003", _check_delinquencies),
    Rule("R-041", "warn", "3-4 delinquencies in 12 months", "P-003", _check_delinquencies_warn),
    Rule("R-050", "block", "applicant age outside 18-70", "P-006", _check_age),
    Rule("R-060", "block", "tenor above 84 months", "P-005", _check_tenor),
    Rule("R-070", "block", "HKID check digit", "P-006", _check_hkid),
    Rule("R-080", "warn", "existing exposure above 12x monthly income", "P-001", _check_exposure),
)


def evaluate(facts: Facts) -> list[RuleResult]:
    results: list[RuleResult] = []
    for rule in RULES:
        outcome = rule.predicate(facts)
        if outcome is None:
            continue
        passed, message, observed, limit = outcome
        results.append(
            RuleResult(
                rule_id=rule.rule_id,
                passed=passed,
                severity=rule.severity,  # type: ignore[arg-type]
                message="" if passed else message,
                observed=observed,
                limit=limit,
                citation=rule.citation,
            )
        )
    return results


def headline_metrics(facts: Facts) -> dict[str, float]:
    """Cheap summary used by the report and by eval diagnostics."""
    metrics: dict[str, float] = {}
    computed = _dsr(facts)
    if computed is not None:
        metrics["dsr"] = computed[0]
        metrics["proposed_payment"] = round(computed[1], 2)
    if facts.income_sources:
        metrics["income_consistency"] = income_consistency(facts.income_sources)
    return metrics
