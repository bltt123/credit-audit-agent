"""Decision domain: the four outcomes, their reasons, and the report contract.

`Reason` is the audit trail. A decision without reasons is not auditable, and an
auditable decision is the product here - not a chat reply.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field

from credit_audit.domain.extraction import Evidence, ExtractedField
from credit_audit.domain.policy import PolicyClause


class Decision(str, Enum):
    AUTO_APPROVE = "auto_approve"
    REQUEST_MORE_INFO = "request_more_info"
    HUMAN_REVIEW = "human_review"
    REJECT = "reject"


class ReasonCode(str, Enum):
    NO_DOCUMENTS = "no_documents"
    MISSING_DOCUMENT = "missing_document"
    MISSING_FIELD = "missing_field"
    LOW_CONFIDENCE = "low_confidence"
    FIELD_CONFLICT = "field_conflict"
    RULE_HARD_FAIL = "rule_hard_fail"
    RULE_WARN = "rule_warn"
    POLICY_EXCEPTION = "policy_exception"
    MANUAL_OVERRIDE = "manual_override"
    ALL_CHECKS_PASSED = "all_checks_passed"
    EVIDENCE_UNAVAILABLE = "evidence_unavailable"


Severity = Literal["info", "warn", "block"]


class Reason(BaseModel):
    code: ReasonCode
    message: str
    severity: Severity = "info"
    fields: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)


class RuleResult(BaseModel):
    rule_id: str
    passed: bool
    severity: Literal["warn", "block"] = "warn"
    message: str = ""
    observed: Any = None
    limit: Any = None
    citation: str | None = None


class FieldConflict(BaseModel):
    field_name: str
    values: dict[str, Any]
    sources: list[str] = Field(default_factory=list)


class AuditReport(BaseModel):
    application_id: str
    decision: Decision = Decision.HUMAN_REVIEW
    reasons: list[Reason] = Field(default_factory=list)
    conflicts: list[FieldConflict] = Field(default_factory=list)
    fields: dict[str, ExtractedField] = Field(default_factory=dict)
    rules: list[RuleResult] = Field(default_factory=list)
    policy_hits: list[PolicyClause] = Field(default_factory=list)
    missing_documents: list[str] = Field(default_factory=list)
    engine: str = "unknown"
    summary: str = ""
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    generated_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

    def blocking_reasons(self) -> list[Reason]:
        return [reason for reason in self.reasons if reason.severity == "block"]
