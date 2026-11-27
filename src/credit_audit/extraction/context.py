"""Context assembly for the extraction call.

Blocks are rendered with an explicit `[p{page}:{block_id}]` prefix so the model
can quote-and-cite a block id. That id is what makes grounding possible later: a
quote without a locatable block is worthless, so the context format teaches the
model the citation shape it must return.
"""

from __future__ import annotations

from credit_audit.domain.document import DocumentIR

DEFAULT_MAX_CHARS = 6000


def render_block(page: int, block_id: str, text: str) -> str:
    body = " ".join(line.strip() for line in text.splitlines() if line.strip())
    return f"[p{page}:{block_id}] {body}"


def build_context(ir: DocumentIR, *, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    rendered = [render_block(page, block.id, block.text) for page, block in ir.blocks() if block.text.strip()]
    body = "\n".join(rendered)
    header = f"DOC_ID={ir.doc_id} DOC_TYPE={ir.doc_type.value} PARSER={ir.parser}\n"
    if len(body) <= max_chars:
        return header + body

    keep = max_chars // 2
    truncated = f"{body[:keep]}\n...[{len(body) - 2 * keep} chars elided]...\n{body[-keep:]}"
    return header + truncated
