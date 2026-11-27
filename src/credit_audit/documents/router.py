"""Parser router.

Two decisions live here and nowhere else: which parser handles a file, and what
document type it is. Filename hints are used for synthetic/labelled corpora; for
real uploads the type is inferred downstream from the extracted content, so a
wrong hint fails loudly instead of silently mislabelling a field set.

An optional ``vlm_reader`` (see ``documents/vlm.py``) is tried *first* for images
and only accepted if it yields text+bbox blocks; otherwise the OCR path is used.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.core.logging import get_logger
from credit_audit.documents import image, pdf
from credit_audit.domain.document import DocumentIR, DocumentType

if TYPE_CHECKING:
    from credit_audit.documents.vlm import VLMReader

log = get_logger(__name__)

_TYPE_HINTS: tuple[tuple[str, DocumentType], ...] = (
    ("application", DocumentType.LOAN_APPLICATION),
    ("id_card", DocumentType.ID_CARD),
    ("identity", DocumentType.ID_CARD),
    ("income", DocumentType.INCOME_PROOF),
    ("salary", DocumentType.INCOME_PROOF),
    ("bank", DocumentType.BANK_STATEMENT),
    ("statement", DocumentType.BANK_STATEMENT),
    ("tu_report", DocumentType.TU_REPORT),
    ("credit_report", DocumentType.TU_REPORT),
    ("business_license", DocumentType.BUSINESS_LICENSE),
    ("tax_return", DocumentType.TAX_RETURN),
)


def infer_doc_type(path: str | Path) -> DocumentType:
    stem = Path(path).stem.casefold()
    for hint, doc_type in _TYPE_HINTS:
        if hint in stem:
            return doc_type
    return DocumentType.UNKNOWN


def parse_document(
    path: str | Path,
    doc_type: DocumentType | None = None,
    *,
    vlm_reader: "VLMReader | None" = None,
) -> DocumentIR:
    path = Path(path)
    if not path.exists():
        raise AppError(ErrorCode.PARSE_FAILED, f"file not found: {path}", details={"path": str(path)})

    resolved_type = doc_type or infer_doc_type(path)
    suffix = path.suffix.lower()

    if suffix == ".json":
        ir = DocumentIR.model_validate(json.loads(path.read_text(encoding="utf-8")))
        ir.doc_id = path.stem
        ir.source_path = str(path)
        if doc_type is not None:
            ir.doc_type = resolved_type
        return ir
    if suffix == ".pdf":
        return pdf.parse_pdf(path, resolved_type)
    if image.supported(path):
        if vlm_reader is not None:
            from credit_audit.documents.vlm import parse_image_with_vlm

            try:
                return parse_image_with_vlm(path, resolved_type, vlm_reader)
            except AppError:
                log.warning("vlm parse failed; falling back to OCR file=%s", path.name)
        return image.parse_image(path, resolved_type)

    raise AppError(
        ErrorCode.PARSE_UNSUPPORTED,
        f"unsupported file type '{suffix}'",
        details={"suffix": suffix, "supported": [".pdf", ".json", ".png", ".jpg", ".jpeg", ".tif"]},
    )


def parse_documents(
    paths: list[str | Path], *, vlm_reader: "VLMReader | None" = None
) -> list[DocumentIR]:
    return [parse_document(path, vlm_reader=vlm_reader) for path in paths]
