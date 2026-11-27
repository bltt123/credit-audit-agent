from __future__ import annotations

from datetime import date

from credit_audit.domain.text import compact, contains, normalize
from credit_audit.rules.engine import Facts, evaluate
from credit_audit.rules.metrics import debt_service_ratio, monthly_payment
from credit_audit.rules.validators import age_from_dob, hkid_check_digit, hkid_checksum_ok


def test_normalize_folds_width_and_invisibles() -> None:
    assert normalize("ＨＫＩＤ：　Ａ１２３４５６(3)\u200b") == "hkid: a123456(3)"


def test_contains_ignores_punctuation_and_spacing() -> None:
    assert contains("HKID: A123456(A)", "hkid a123456a")
    assert not contains("Monthly Income: 60000", "70000")


def test_compact_strips_separators() -> None:
    assert compact("HKD 60,000.00") == "hkd6000000"


def test_hkid_check_digit_and_checksum() -> None:
    assert hkid_check_digit("A123456") == "A"
    assert hkid_checksum_ok("A123456(A)")
    assert not hkid_checksum_ok("A123456(3)")


def test_age_from_dob() -> None:
    assert age_from_dob("1988-03-15", date(2026, 3, 14)) == 37
    assert age_from_dob("1988-03-15", date(2026, 3, 15)) == 38
    assert age_from_dob("not-a-date") is None


def test_monthly_payment_and_dsr() -> None:
    payment = monthly_payment(500_000, 36)
    assert 15_000 < payment < 15_500
    ratio = debt_service_ratio(3_000, payment, 60_000)
    assert ratio is not None and 0.29 < ratio < 0.31
    assert debt_service_ratio(0, payment, 0) is None


def test_dsr_block_rule_fires_above_eighty_percent() -> None:
    facts = Facts(
        fields={"monthly_income": 20_000.0, "existing_debt_monthly": 2_000.0},
        loan_amount=800_000.0,
        tenor_months=60,
    )
    fired = {rule.rule_id for rule in evaluate(facts) if not rule.passed}
    assert "R-010" in fired


def test_pls_grade_h_blocks() -> None:
    facts = Facts(fields={"pls_grade": "H"})
    fired = {rule.rule_id for rule in evaluate(facts) if not rule.passed}
    assert "R-030" in fired


def test_rule_skips_when_inputs_absent() -> None:
    assert evaluate(Facts()) == []
