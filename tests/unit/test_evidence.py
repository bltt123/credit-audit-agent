from __future__ import annotations

from credit_audit.domain.document import Block, DocumentIR, DocumentType, Page
from credit_audit.domain.extraction import ExtractedField
from credit_audit.extraction.evidence import ground_field, ground_quote


def _ir() -> DocumentIR:
    return DocumentIR(
        doc_id="income_proof",
        source_path="income_proof.pdf",
        doc_type=DocumentType.INCOME_PROOF,
        parser="unit-test",
        pages=[
            Page(
                index=0,
                blocks=[
                    Block(id="p0-b0", text="EMPLOYMENT INCOME CERTIFICATE"),
                    Block(id="p0-b1", text="Monthly Income: HKD 60,000.00"),
                ],
            )
        ],
    )


def test_ground_quote_locates_block() -> None:
    evidence = ground_quote(_ir(), "Monthly Income: HKD 60,000.00")
    assert evidence is not None
    assert evidence.block_id == "p0-b1"
    assert evidence.quote.startswith("Monthly Income")


def test_ground_quote_tolerates_spacing() -> None:
    assert ground_quote(_ir(), "monthly   income：HKD 60,000.00") is not None


def test_ground_quote_rejects_unknown_text() -> None:
    assert ground_quote(_ir(), "Monthly Income: HKD 99,999.00") is None


def test_veto_clears_value_when_quote_not_locatable() -> None:
    field = ExtractedField(name="monthly_income", value=99_999.0, confidence=0.9)
    grounded = ground_field(field, "Monthly Income: HKD 99,999.00", _ir(), veto=True)
    assert grounded.value is None
    assert grounded.confidence == 0.0
    assert "evidence_not_found" in grounded.notes


def test_no_veto_keeps_value_but_flags_it() -> None:
    field = ExtractedField(name="monthly_income", value=99_999.0, confidence=0.9)
    grounded = ground_field(field, "fabricated", _ir(), veto=False)
    assert grounded.value == 99_999.0
    assert not grounded.accepted
