"""Field-level exact/relative comparison.

Values are compared after coercion, with a relative tolerance for money (float
formatting must not decide whether a run passes). Missing expected fields count as
failures; extra predicted fields are ignored - precision on unrequested fields is a
separate metric we do not claim.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

TOLERANCE = 1e-6


@dataclass(slots=True)
class FieldVerdict:
    ok: bool
    matched: int
    total: int
    failures: dict[str, tuple[Any, Any]] = field(default_factory=dict)

    @property
    def score(self) -> float:
        return self.matched / self.total if self.total else 1.0


def _equal(expected: Any, actual: Any) -> bool:
    if expected is None and actual is None:
        return True
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return abs(float(expected) - float(actual)) <= TOLERANCE * max(abs(float(expected)), 1.0)
    return str(expected).strip().casefold() == str(actual).strip().casefold()


def check_fields(expected: dict[str, Any], actual: dict[str, Any]) -> FieldVerdict:
    failures: dict[str, tuple[Any, Any]] = {}
    matched = 0
    for name, expected_value in expected.items():
        actual_value = actual.get(name)
        if _equal(expected_value, actual_value):
            matched += 1
        else:
            failures[name] = (expected_value, actual_value)
    total = len(expected)
    return FieldVerdict(ok=not failures, matched=matched, total=total, failures=failures)
