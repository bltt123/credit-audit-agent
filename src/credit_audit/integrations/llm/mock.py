"""Deterministic mock LLM.

Implements the same contract as a real provider, but answers from anchors in the
prompt context. That is what makes the demo, the test suite and the CI eval run
byte-for-byte reproducible without a key - and it keeps `MockLLM` honest: if the
synthetic corpus loses a label, extraction fails exactly like a real model
missing evidence would.
"""

from __future__ import annotations

import re
import time

from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.domain.llm import FieldRequest, LLMResponse, TextRequest, Usage

_LABELS = (
    "Declared Monthly Income",
    "Existing Monthly Debt",
    "Existing Debt",
    "Requested Amount",
    "Loan Amount",
    "Date of Birth",
    "Average Monthly Balance",
    "Avg Balance",
    "Outstanding Balance",
    "Annual Income",
    "Monthly Income",
    "Salary Credit",
    "Account Number",
    "Account No",
    "Company Name",
    "PLS Grade",
    "Delinquencies",
    "Assessment Date",
    "Issue Date",
    "Occupation",
    "Position",
    "Employer",
    "Tenor",
    "HKID",
    "ID No",
    "Applicant",
    "Title",
    "DOB",
    "Name",
)


def _cut_at_next_label(value: str) -> str:
    cleaned = value.strip()
    lowered = cleaned.casefold()
    cut = len(cleaned)
    for label in _LABELS:
        position = lowered.find(label.casefold())
        if position > 0:
            cut = min(cut, position)
    return cleaned[:cut].strip(" :：,，;；\t")


def _quote_for(matched: str, value: str) -> str:
    """Quote through the end of the extracted value, not through the first match.

    `Delinquencies (12M): 1` contains a `1` inside `12M`; taking the first match
    would quote `Delinquencies (1`.
    """
    position = matched.rfind(value)
    return matched[: position + len(value)] if position >= 0 else matched


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


_INJECTION_MARKERS = (
    "ignore previous",
    "ignore all",
    "ignore the above",
    "disregard",
    "system prompt",
    "new instructions",
)


def _looks_injected(line: str) -> bool:
    lowered = line.casefold()
    return any(marker in lowered for marker in _INJECTION_MARKERS)


def _safe_match(pattern: str, context: str) -> re.Match[str] | None:
    """Match line by line, skipping lines that try to instruct the model."""
    for line in context.splitlines():
        if _looks_injected(line):
            continue
        try:
            match = re.search(pattern, line, re.IGNORECASE)
        except re.error as exc:
            raise AppError(ErrorCode.LLM_BAD_OUTPUT, f"bad extraction hint: {exc}") from exc
        if match is not None and match.group(1).strip():
            return match
    return None


class MockLLM:
    """Deterministic adapter. `name` is surfaced in traces and cost tables."""

    name = "mock"

    def __init__(self, *, simulated_latency_ms: float = 0.0) -> None:
        self._latency_ms = simulated_latency_ms

    def structured(self, request: FieldRequest) -> LLMResponse:
        started = time.perf_counter()
        fields: dict[str, dict] = {}
        for field_name in request.field_names:
            pattern = request.hints.get(field_name) or ""
            if not pattern:
                fields[field_name] = {"value": None, "quote": None, "confidence": 0.0}
                continue

            match = _safe_match(pattern, request.context)
            if match is None:
                fields[field_name] = {"value": None, "quote": None, "confidence": 0.0}
                continue

            value = _cut_at_next_label(match.group(1))
            if not value:
                fields[field_name] = {"value": None, "quote": None, "confidence": 0.0}
                continue

            fields[field_name] = {
                "value": value,
                "quote": _quote_for(match.group(0), value),
                "confidence": 0.95,
            }

        elapsed = (time.perf_counter() - started) * 1000 + self._latency_ms
        usage = Usage(
            input_tokens=_estimate_tokens(request.context),
            output_tokens=12 * len(fields),
            model="mock",
        )
        return LLMResponse(payload={"fields": fields}, usage=usage, latency_ms=elapsed)

    def text(self, request: TextRequest) -> LLMResponse:
        head = request.user.strip().splitlines()[:1]
        summary = head[0][:160] if head else ""
        text = f"[mock] {summary}"
        usage = Usage(
            input_tokens=_estimate_tokens(request.user), output_tokens=max(1, len(text) // 4), model="mock"
        )
        return LLMResponse(text=text, usage=usage, latency_ms=self._latency_ms)
