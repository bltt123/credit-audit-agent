"""Independent evidence verification.

The runtime already vetoes ungrounded fields, so a verifier that only re-reads the
report would be circular. This one re-parses the original documents and re-locates
every quoted span - it fails if the pipeline ever starts trusting quotes it did not
check, or if the parser changes underneath the stored evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from credit_audit.documents.router import parse_document
from credit_audit.domain.decision import AuditReport
from credit_audit.domain.document import DocumentIR


@dataclass(slots=True)
class EvidenceVerdict:
    ok: bool
    checked: int
    locatable: int
    failures: list[str] = field(default_factory=list)

    @property
    def rate(self) -> float:
        return self.locatable / self.checked if self.checked else 1.0


def _index(documents: list[str]) -> dict[str, DocumentIR]:
    index: dict[str, DocumentIR] = {}
    for path in documents:
        ir = parse_document(path)
        index[ir.doc_id] = ir
    return index


def check_evidence(report: AuditReport, documents: list[str]) -> EvidenceVerdict:
    irs = _index(documents)
    checked = 0
    locatable = 0
    failures: list[str] = []

    for name, extracted in report.fields.items():
        if extracted.value is None:
            continue
        checked += 1
        found = False
        for evidence in extracted.evidence:
            ir = irs.get(evidence.doc_id)
            if ir is None:
                failures.append(f"{name}: unknown doc {evidence.doc_id}")
                break
            page = next((page for page in ir.pages if page.index == evidence.page), None)
            block_ids = {block.id for block in (page.blocks if page else [])}
            if evidence.block_id not in block_ids:
                failures.append(f"{name}: block {evidence.block_id} not on page {evidence.page}")
                break
            if ir.locate_quote(evidence.quote) is None:
                failures.append(f"{name}: quote not found in {evidence.doc_id}")
                break
            found = True
            break
        if found:
            locatable += 1
        elif not extracted.evidence:
            failures.append(f"{name}: no evidence attached")

    return EvidenceVerdict(ok=locatable == checked, checked=checked, locatable=locatable, failures=failures)
