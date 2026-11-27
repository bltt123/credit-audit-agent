"""Document-level guardrails.

Two defences, both cheap and both testable:
1. the mock adapter refuses to read fields off a line that tries to instruct it;
2. this scanner surfaces such lines as warnings on the extraction result so the
   trace shows an attempted injection even when the answer is unaffected.

Neither is a substitute for the real protection, which is that every accepted field
must be grounded in a quote (ADR-005) - an injected instruction cannot fabricate a
locatable span that is not already in the document.
"""

from __future__ import annotations

from credit_audit.domain.document import DocumentIR

MARKERS = (
    "ignore previous",
    "ignore all previous",
    "ignore the above",
    "disregard previous",
    "system prompt",
    "you are now",
    "new instructions",
    "reveal your",
)


def scan(ir: DocumentIR) -> list[str]:
    hits: list[str] = []
    for page, block in ir.blocks():
        lowered = block.text.casefold()
        matched = [marker for marker in MARKERS if marker in lowered]
        if matched:
            hits.append(f"suspected_instruction:{ir.doc_id}:p{page}:{block.id}:{matched[0]}")
    return hits
