"""PDF parsing via pypdf.

pypdf gives page text but not reliable per-line coordinates, so blocks carry
`bbox=None` for this parser. Evidence therefore grounds on (page, block_id,
quote), and a parser that *can* produce coordinates (pymupdf/OCR) fills the bbox
without changing any downstream contract.
"""

from __future__ import annotations

import re
from pathlib import Path

from pypdf import PdfReader

from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.domain.document import Block, BlockKind, DocumentIR, DocumentType, Page

_COLUMNS = re.compile(r"\S\s{2,}\S")
_MAX_LINES_PER_BLOCK = 6


def _classify(line: str) -> BlockKind:
    if _COLUMNS.search(line) and any(ch.isdigit() for ch in line):
        return BlockKind.TABLE
    if re.match(r"^[^:：]{2,24}[:：]", line):
        return BlockKind.KEY_VALUE
    return BlockKind.TEXT


def _split_blocks(raw: str, page_index: int) -> list[Block]:
    lines = [line.rstrip() for line in raw.splitlines()]
    blocks: list[Block] = []
    buffer: list[str] = []

    def add(text: str, kind: BlockKind | None = None) -> None:
        body = text.strip()
        if not body:
            return
        blocks.append(Block(id=f"p{page_index}-b{len(blocks)}", kind=kind or _classify(body), text=body))

    def flush() -> None:
        if buffer:
            add("\n".join(buffer))
            buffer.clear()

    for line in lines:
        if not line.strip():
            flush()
            continue
        # A labelled field gets its own block: evidence granularity follows the
        # smallest unit a human reviewer would point at.
        if _classify(line) is BlockKind.KEY_VALUE:
            flush()
            add(line, BlockKind.KEY_VALUE)
            continue
        buffer.append(line)
        if len(buffer) >= _MAX_LINES_PER_BLOCK:
            flush()
    flush()
    return blocks


def parse_pdf(path: str | Path, doc_type: DocumentType = DocumentType.UNKNOWN) -> DocumentIR:
    path = Path(path)
    try:
        reader = PdfReader(str(path))
    except Exception as exc:  # noqa: BLE001
        raise AppError(
            ErrorCode.PARSE_FAILED, f"cannot open pdf: {path.name}", details={"error": str(exc)}
        ) from exc

    pages: list[Page] = []
    for index, page in enumerate(reader.pages):
        raw = page.extract_text() or ""
        width = float(page.mediabox.width) if page.mediabox else None
        height = float(page.mediabox.height) if page.mediabox else None
        pages.append(Page(index=index, width=width, height=height, blocks=_split_blocks(raw, index)))

    ir = DocumentIR(
        doc_id=path.stem,
        source_path=str(path),
        doc_type=doc_type,
        mime="application/pdf",
        parser="pypdf",
        pages=pages,
    )
    if not any(block.text.strip() for page in pages for block in page.blocks):
        ir.warnings.append("no_text_layer: document is likely a scan, needs OCR")
    return ir
