"""Image/scan parsing.

OCR is an optional dependency on purpose. When it is missing the request fails
with `ocr_unavailable`, which the gate turns into `request_more_info` (send a
readable copy) instead of guessing. ADR-004: no VLM fallback.
"""

from __future__ import annotations

from pathlib import Path

from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.domain.document import Block, BlockKind, DocumentIR, DocumentType, Page

_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}


def supported(path: str | Path) -> bool:
    return Path(path).suffix.lower() in _SUFFIXES


def _ocr_lines(path: Path) -> list[str]:
    try:
        from paddleocr import PaddleOCR  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001
        raise AppError(
            ErrorCode.OCR_UNAVAILABLE,
            "OCR engine not installed; install the 'ocr' extra or request a text-layer document",
            details={"suffix": path.suffix},
        ) from exc

    engine = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
    result = engine.ocr(str(path), cls=True)
    lines: list[str] = []
    for page in result or []:
        for item in page or []:
            text = item[1][0] if isinstance(item, (list, tuple)) and len(item) > 1 else ""
            if text:
                lines.append(str(text))
    return lines


def parse_image(path: str | Path, doc_type: DocumentType = DocumentType.UNKNOWN) -> DocumentIR:
    path = Path(path)
    lines = _ocr_lines(path)
    blocks = [
        Block(id=f"p0-b{i}", kind=BlockKind.TEXT, text=line) for i, line in enumerate(lines) if line.strip()
    ]
    if not blocks:
        raise AppError(ErrorCode.PARSE_FAILED, "OCR produced no text", details={"file": path.name})
    return DocumentIR(
        doc_id=path.stem,
        source_path=str(path),
        doc_type=doc_type,
        mime="image/*",
        parser="paddleocr",
        pages=[Page(index=0, blocks=blocks)],
    )
