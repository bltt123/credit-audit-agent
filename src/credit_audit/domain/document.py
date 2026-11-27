"""Document intermediate representation (IR).

Every parser converges on this shape: pages -> blocks -> text + bbox. The rest of
the system (extraction, evidence grounding, eval verifiers) only ever sees an IR,
never a raw PDF or image. That is what lets the same verifier grade a synthetic
fixture and a real scan.
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field

from credit_audit.domain import text as text_ops


class BlockKind(str, Enum):
    TEXT = "text"
    TABLE = "table"
    KEY_VALUE = "key_value"
    HEADER = "header"
    FOOTER = "footer"
    IMAGE = "image"


class DocumentType(str, Enum):
    ID_CARD = "id_card"
    LOAN_APPLICATION = "loan_application"
    INCOME_PROOF = "income_proof"
    BANK_STATEMENT = "bank_statement"
    TU_REPORT = "tu_report"
    BUSINESS_LICENSE = "business_license"
    TAX_RETURN = "tax_return"
    UNKNOWN = "unknown"


class BBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float


class Block(BaseModel):
    id: str
    kind: BlockKind = BlockKind.TEXT
    text: str
    bbox: BBox | None = None


class Page(BaseModel):
    index: int
    width: float | None = None
    height: float | None = None
    blocks: list[Block] = Field(default_factory=list)


class DocumentIR(BaseModel):
    doc_id: str
    source_path: str
    doc_type: DocumentType = DocumentType.UNKNOWN
    mime: str = "application/octet-stream"
    parser: str = "unknown"
    pages: list[Page] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @property
    def stem(self) -> str:
        return Path(self.source_path).stem

    def full_text(self) -> str:
        return "\n".join(block.text for page in self.pages for block in page.blocks)

    def blocks(self) -> list[tuple[int, Block]]:
        return [(page.index, block) for page in self.pages for block in page.blocks]

    def locate_quote(self, quote: str, *, min_chars: int = 2) -> tuple[int, Block] | None:
        """Return the (page, block) that literally contains `quote`.

        This is the single primitive behind evidence grounding: a quote that is
        not locatable here must never become an accepted field.
        """
        needle = text_ops.compact(quote)
        if len(needle) < min_chars:
            return None
        for page_index, block in self.blocks():
            if text_ops.contains(block.text, quote):
                return page_index, block
        return None
