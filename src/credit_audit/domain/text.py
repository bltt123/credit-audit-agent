"""Text normalisation shared by evidence grounding and the mock extractor.

Grounding must survive the small differences that PDF/OCR extraction introduces:
full-width digits, soft hyphens, ideographic spaces, zero-width characters and
arbitrary whitespace. If the normalisation lives in exactly one place, a quote
that matches in one parser matches in all of them.
"""

from __future__ import annotations

import re
import unicodedata

_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"))
_WHITESPACE = re.compile(r"\s+")
_PUNCT = re.compile(r"[\s\u3000,，.。;；:：\-—_·()（）\[\]【】/、]+")


def normalize(text: str) -> str:
    """Case-fold, fold width, drop invisibles, collapse whitespace."""
    folded = unicodedata.normalize("NFKC", text.translate(_INVISIBLE))
    return _WHITESPACE.sub(" ", folded).strip().casefold()


def compact(text: str) -> str:
    """Normalise and drop punctuation/spacing, for tolerant quote matching."""
    return _PUNCT.sub("", normalize(text))


def contains(haystack: str, needle: str) -> bool:
    needle_norm = compact(needle)
    return bool(needle_norm) and needle_norm in compact(haystack)


def amount_digits(text: str) -> str:
    """Digits only, keeping a leading sign and one decimal point."""
    cleaned = re.sub(r"[^\d.\-]", "", unicodedata.normalize("NFKC", text))
    return cleaned.strip(".")
