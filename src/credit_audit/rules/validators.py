"""Pure validators: identity checks and dates.

The HKID check-digit routine is shared with the synthetic corpus generator, so a
fixture that "looks valid" is actually valid - and a typo in a test fixture fails
the same way a typo in a real document would.
"""

from __future__ import annotations

import re
from datetime import date

_ID_RE = re.compile(r"^([A-Z]{1,2})(\d{6})\(?([0-9A])\)?$")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def normalize_id(value: str) -> str:
    return re.sub(r"[\s()]", "", str(value).strip().upper())


def _weights(count: int) -> list[int]:
    return list(range(9, 9 - count, -1))


def hkid_check_digit(prefix: str) -> str:
    """Compute the check character for a 1-2 letter + 6 digit prefix."""
    normalized = normalize_id(prefix)
    letters = [10 + ord(char) - ord("A") for char in re.match(r"^[A-Z]{1,2}", normalized).group(0)]
    digits = [int(char) for char in normalized[len(letters) :]]
    values = letters + digits
    total = sum(value * weight for value, weight in zip(values, _weights(len(values)), strict=True))
    remainder = total % 11
    check = 11 - remainder
    if check == 11:
        return "0"
    if check == 10:
        return "A"
    return str(check)


def hkid_checksum_ok(value: str) -> bool:
    normalized = normalize_id(value)
    match = _ID_RE.match(normalized)
    if not match:
        return False
    letters, digits, check = match.groups()
    return hkid_check_digit(f"{letters}{digits}") == check


def is_iso_date(value: str) -> bool:
    if not _ISO.match(str(value)):
        return False
    try:
        date.fromisoformat(str(value))
    except ValueError:
        return False
    return True


def age_from_dob(value: str, today: date | None = None) -> int | None:
    if not is_iso_date(value):
        return None
    born = date.fromisoformat(str(value))
    today = today or date.today()
    years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return years if 0 <= years <= 120 else None
