"""Evidence grounding - the project's one non-negotiable rule.

A field is accepted only if its quote can be located in the parsed IR. When it
cannot, the field keeps a note but loses its value (ADR-005). This converts the
classic "model quoted something from nowhere" failure into a measurable event
instead of a silent wrong number.
"""

from __future__ import annotations

from credit_audit.domain.document import DocumentIR
from credit_audit.domain.extraction import Evidence, ExtractedField


def ground_quote(ir: DocumentIR, quote: str | None) -> Evidence | None:
    if not quote or not quote.strip():
        return None
    located = ir.locate_quote(quote)
    if located is None:
        return None
    page, block = located
    return Evidence(doc_id=ir.doc_id, page=page, block_id=block.id, quote=quote.strip(), bbox=block.bbox)


def ground_field(
    field: ExtractedField,
    quote: str | None,
    ir: DocumentIR,
    *,
    veto: bool = True,
) -> ExtractedField:
    if field.value is None:
        return field
    evidence = ground_quote(ir, quote)
    if evidence is None:
        field.notes.append("evidence_not_found")
        if veto:
            field.value = None
            field.confidence = 0.0
        return field
    field.evidence.append(evidence)
    field.sources.append(ir.doc_id)
    return field
