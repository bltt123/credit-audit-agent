"""Confidence composition and value validation.

Confidence is a product, not a vibe: model-reported confidence is discounted when
the quote could not be grounded and when the value fails its own format check,
then nudged by cross-source agreement. Keeping the formula in one place means the
threshold in settings has a single, explainable meaning.
"""

from __future__ import annotations

import re
from typing import Any

from credit_audit.extraction.schema import FieldSpec

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _to_float(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = re.sub(r"[^\d.\-]", "", value)
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def coerce(spec: FieldSpec, value: Any) -> Any:
    if value is None:
        return None
    if spec.kind == "money":
        return _to_float(value)
    if spec.kind == "int":
        number = _to_float(value)
        return int(number) if number is not None else None
    if spec.kind == "enum":
        text = str(value).strip().upper()
        return text if text in spec.enum else value
    return str(value).strip()


def assess_value(spec: FieldSpec, value: Any) -> tuple[bool, str | None]:
    """Return (format_ok, note). Structural checks only - no business rules."""
    if value is None:
        return False, "missing"
    if spec.kind == "money":
        number = _to_float(value)
        if number is None:
            return False, "not_numeric"
        if spec.minimum is not None and number < spec.minimum:
            return False, "below_minimum"
        if spec.maximum is not None and number > spec.maximum:
            return False, "above_maximum"
        return True, None
    if spec.kind == "int":
        return (True, None) if _to_float(value) is not None else (False, "not_integer")
    if spec.kind == "date":
        return (True, None) if _DATE.match(str(value)) else (False, "not_iso_date")
    if spec.kind == "enum":
        return (True, None) if str(value).strip().upper() in spec.enum else (False, "not_in_enum")
    if spec.kind == "id":
        return (
            (True, None)
            if re.match(r"^[A-Z]{1,2}\d{6}\(?[0-9A]\)?$", str(value).strip().upper())
            else (False, "bad_id_format")
        )
    return (True, None) if str(value).strip() else (False, "empty")


def combine_confidence(
    model_confidence: float,
    *,
    grounded: bool,
    format_ok: bool,
    agreement: float | None = None,
) -> float:
    score = max(0.0, min(1.0, model_confidence))
    if not grounded:
        score *= 0.0
    if not format_ok:
        score *= 0.7
    if agreement is not None:
        score *= 0.7 + 0.3 * max(0.0, min(1.0, agreement))
    return round(score, 4)
