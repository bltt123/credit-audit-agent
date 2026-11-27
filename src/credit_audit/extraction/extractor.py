"""Deterministic field extraction node logic.

The extractor owns three things: call the model with a typed contract, coerce and
validate each value against its spec, and ground every quote. Everything else
(policy, rules, decision) consumes `ExtractionResult` and never sees raw text.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from credit_audit.core.config import Settings
from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.core.logging import get_logger
from credit_audit.domain.document import DocumentIR
from credit_audit.domain.extraction import ExtractedField, ExtractionResult
from credit_audit.domain.llm import FieldRequest, LLMClient, Usage
from credit_audit.extraction.confidence import assess_value, coerce, combine_confidence
from credit_audit.extraction.context import build_context
from credit_audit.extraction.evidence import ground_field
from credit_audit.extraction.guardrails import scan
from credit_audit.extraction.schema import contract_for, hints_for, specs_for
from credit_audit.prompts import load

log = get_logger(__name__)
UsageHook = Callable[[Usage, str], None]


class FieldExtractor:
    def __init__(self, llm: LLMClient, settings: Settings, *, on_usage: UsageHook | None = None) -> None:
        self._llm = llm
        self._settings = settings
        self._on_usage = on_usage
        self._instructions = load("extract_fields").strip()

    def extract(self, ir: DocumentIR) -> ExtractionResult:
        specs = specs_for(ir.doc_type)
        if not specs:
            return ExtractionResult(
                doc_id=ir.doc_id, doc_type=ir.doc_type.value, warnings=["unknown_doc_type"]
            )

        request = FieldRequest(
            schema_name=f"extraction.{ir.doc_type.value}",
            doc_type=ir.doc_type.value,
            instructions=self._instructions,
            context=build_context(ir),
            field_names=[spec.name.value for spec in specs],
            hints=hints_for(ir.doc_type),
        )
        payload = self._call_with_retry(request)
        raw_fields = payload.get("fields")
        if not isinstance(raw_fields, dict):
            raise AppError(
                ErrorCode.LLM_BAD_OUTPUT,
                "extraction payload missing 'fields'",
                details={"keys": list(payload)},
            )

        result = ExtractionResult(doc_id=ir.doc_id, doc_type=ir.doc_type.value)
        result.warnings.extend(scan(ir))
        for spec in specs:
            candidate = raw_fields.get(spec.name.value) or {}
            if not isinstance(candidate, dict):
                candidate = {"value": candidate}
            value = coerce(spec, candidate.get("value"))
            field = ExtractedField(
                name=spec.name.value,
                value=value,
                confidence=float(candidate.get("confidence") or 0.0),
            )
            format_ok, note = assess_value(spec, value)
            if note:
                field.notes.append(f"format:{note}")
            field = ground_field(field, candidate.get("quote"), ir, veto=self._settings.enable_evidence_veto)
            field.confidence = combine_confidence(
                field.confidence, grounded=bool(field.evidence), format_ok=format_ok
            )
            result.fields[spec.name.value] = field

            if spec.required and field.value is None:
                result.warnings.append(f"missing_required_field:{spec.name.value}")
            elif field.evidence and field.confidence < self._settings.confidence_threshold:
                result.warnings.append(f"low_confidence:{spec.name.value}")
        return result

    def _call_with_retry(self, request: FieldRequest) -> dict:
        attempts = self._settings.max_llm_retries + 1
        last_error: AppError | None = None
        for attempt in range(attempts):
            started = time.perf_counter()
            try:
                response = self._llm.structured(request)
            except AppError as exc:
                last_error = exc
                if not exc.retryable or attempt == attempts - 1:
                    raise
                log.warning("llm retryable error attempt=%s code=%s", attempt + 1, exc.code.value)
                time.sleep(min(0.2 * 2**attempt, 2.0))
                continue
            response.latency_ms = (time.perf_counter() - started) * 1000
            if self._on_usage is not None:
                self._on_usage(response.usage, request.schema_name)
            return response.payload
        raise last_error or AppError(ErrorCode.LLM_UNAVAILABLE, "extraction failed without a specific error")

    @property
    def contract(self) -> dict[str, list[dict]]:
        from credit_audit.domain.document import DocumentType

        return {doc_type.value: contract_for(doc_type) for doc_type in DocumentType}
