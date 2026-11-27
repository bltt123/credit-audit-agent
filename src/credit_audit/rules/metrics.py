"""Numeric measures used by the rules: amortised payment, DSR, agreement."""

from __future__ import annotations

from collections.abc import Sequence


def monthly_payment(principal: float, tenor_months: int, annual_rate: float = 0.06) -> float:
    """Annuity payment. Returns principal/tenor if the rate or tenor is degenerate."""
    if principal <= 0 or tenor_months <= 0:
        return 0.0
    monthly_rate = annual_rate / 12
    if monthly_rate <= 0:
        return principal / tenor_months
    factor = (1 + monthly_rate) ** tenor_months
    return principal * monthly_rate * factor / (factor - 1)


def debt_service_ratio(
    existing_debt_monthly: float,
    proposed_payment: float,
    monthly_income: float,
) -> float | None:
    if monthly_income <= 0:
        return None
    return round((max(existing_debt_monthly, 0.0) + max(proposed_payment, 0.0)) / monthly_income, 4)


def income_consistency(values: Sequence[float]) -> float:
    """1.0 when every source agrees; falls back to min/max ratio."""
    numbers = [value for value in values if value and value > 0]
    if len(numbers) < 2:
        return 1.0
    return round(min(numbers) / max(numbers), 4)


def relative_gap(a: float, b: float) -> float:
    denominator = max(abs(a), abs(b), 1e-9)
    return round(abs(a - b) / denominator, 4)
