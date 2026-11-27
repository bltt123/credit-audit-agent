"""Deterministic rule layer. No model calls, by design (ADR-002)."""

from credit_audit.rules.engine import Facts, evaluate
from credit_audit.rules.metrics import debt_service_ratio, income_consistency, monthly_payment
from credit_audit.rules.validators import (
    age_from_dob,
    hkid_check_digit,
    hkid_checksum_ok,
    is_iso_date,
    normalize_id,
)

__all__ = [
    "Facts",
    "age_from_dob",
    "debt_service_ratio",
    "evaluate",
    "hkid_check_digit",
    "hkid_checksum_ok",
    "income_consistency",
    "is_iso_date",
    "monthly_payment",
    "normalize_id",
]
