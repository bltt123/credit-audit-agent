"""Merge node: one value per field, plus every disagreement made explicit.

This is where the project earns "auditable": conflicting sources are never
silently resolved by the model. The winner is chosen by confidence with a fixed
source-priority tie-break, and the conflict itself is carried into the decision.
"""

from __future__ import annotations

from typing import Any

from credit_audit.domain.document import DocumentType
from credit_audit.domain.extraction import ExtractionResult
from credit_audit.domain.text import compact
from credit_audit.extraction.schema import specs_for
from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.state import AuditState
from credit_audit.rules.metrics import relative_gap

_SOURCE_PRIORITY = {
    DocumentType.ID_CARD.value: 0,
    DocumentType.TU_REPORT.value: 1,
    DocumentType.INCOME_PROOF.value: 2,
    DocumentType.BANK_STATEMENT.value: 3,
    DocumentType.LOAN_APPLICATION.value: 4,
}


def _priority(doc_id: str, doc_types: dict[str, str]) -> int:
    return _SOURCE_PRIORITY.get(doc_types.get(doc_id, ""), 9)


def _disagrees(left: Any, right: Any) -> bool:
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return relative_gap(float(left), float(right)) > 0.05
    return compact(str(left)) != compact(str(right))


def merge(ctx: RunContext, state: AuditState) -> dict[str, Any]:
    with ctx.tracer.span("node.merge") as span:
        doc_types: dict[str, str] = {}
        for doc_id, raw in (state.get("irs") or {}).items():
            doc_types[doc_id] = raw.get("doc_type", "unknown")

        collected: dict[str, list[tuple[str, Any, float]]] = {}
        for doc_id, raw in (state.get("extractions") or {}).items():
            result = ExtractionResult.model_validate(raw)
            for name, field in result.fields.items():
                if field.value is None:
                    continue
                collected.setdefault(name, []).append((doc_id, field.value, field.confidence))

        values: dict[str, Any] = {}
        conflicts: list[dict[str, Any]] = []
        for name, entries in collected.items():
            entries.sort(key=lambda item: (-item[2], _priority(item[0], doc_types)))
            values[name] = entries[0][1]
            if len(entries) < 2:
                continue
            distinct = {compact(str(value)) for _, value, _ in entries}
            if len(distinct) > 1 and ctx.settings.enable_conflict_check:
                conflicts.append(
                    {
                        "field_name": name,
                        "values": {doc_id: value for doc_id, value, _ in entries},
                        "sources": [doc_id for doc_id, _, _ in entries],
                    }
                )

        # Income arrives under two field names (declared/proven income and the
        # bank's salary credit); consistency has to span both, otherwise the
        # conflict case is invisible to the rule layer.
        income_entries = [
            (doc_id, value)
            for name in ("monthly_income", "salary_credit")
            for doc_id, value, _ in collected.get(name, [])
        ]
        income_sources = [float(value) for _, value in income_entries]
        if len(income_sources) >= 2 and ctx.settings.enable_conflict_check:
            spread = relative_gap(max(income_sources), min(income_sources))
            if spread > 0.05:
                conflicts.append(
                    {
                        "field_name": "income_sources",
                        "values": dict(income_entries),
                        "sources": [doc_id for doc_id, _ in income_entries],
                    }
                )

        missing_fields: list[str] = []
        for doc_type in set(doc_types.values()):
            for spec in specs_for(doc_type):
                if spec.required and spec.name.value not in values and spec.name.value not in missing_fields:
                    missing_fields.append(spec.name.value)

        threshold = ctx.settings.confidence_threshold
        low_confidence = [
            name
            for name, entries in collected.items()
            if max(confidence for _, _, confidence in entries) < threshold
        ]

        span.attributes.update(
            {"fields": len(values), "conflicts": len(conflicts), "missing_fields": len(missing_fields)}
        )
        return {
            "field_values": values,
            "income_sources": income_sources,
            "conflicts": conflicts,
            "missing_fields": missing_fields,
            "low_confidence_fields": low_confidence,
        }
