"""Pure domain models. No I/O, no framework imports.

Anything in this package can be built in a unit test without a database, a model
provider or a file on disk. Verifiers in `evals/` reuse these same models, which
is what keeps offline evaluation and the online path from drifting apart.
"""

from credit_audit.domain.audit import AuditEvent, AuditEventKind
from credit_audit.domain.decision import AuditReport, Decision, FieldConflict, Reason, ReasonCode, RuleResult
from credit_audit.domain.document import BBox, Block, BlockKind, DocumentIR, DocumentType, Page
from credit_audit.domain.extraction import (
    Evidence,
    ExtractedField,
    ExtractionResult,
    FieldCandidate,
    FieldName,
)
from credit_audit.domain.job import Job, JobStatus
from credit_audit.domain.policy import PolicyClause

__all__ = [
    "AuditEvent",
    "AuditEventKind",
    "AuditReport",
    "BBox",
    "Block",
    "BlockKind",
    "Decision",
    "DocumentIR",
    "DocumentType",
    "Evidence",
    "ExtractedField",
    "ExtractionResult",
    "FieldCandidate",
    "FieldConflict",
    "FieldName",
    "Job",
    "JobStatus",
    "Page",
    "PolicyClause",
    "Reason",
    "ReasonCode",
    "RuleResult",
]
