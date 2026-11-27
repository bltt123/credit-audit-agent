"""Request/response contract.

Separate from `domain/` on purpose: the API may keep a field stable for clients
while the domain model evolves, and the domain must never grow a `response_model`
for the sake of HTTP.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from credit_audit.domain.decision import AuditReport
from credit_audit.domain.job import JobStatus
from credit_audit.domain.policy import PolicyClause


class AuditRequest(BaseModel):
    application_id: str = Field(min_length=1, max_length=64)
    documents: list[str] = Field(min_length=1)
    loan_amount: float | None = Field(default=None, gt=0)
    tenor_months: int | None = Field(default=None, gt=0, le=360)


class AuditRunResponse(BaseModel):
    run_id: str
    engine: str
    awaiting_review: bool = False
    report: AuditReport | None = None


class ReviewRequest(BaseModel):
    outcome: Literal["approve", "reject"]
    approver: str = "reviewer"


class JobResponse(BaseModel):
    job_id: str
    kind: str
    status: JobStatus
    attempts: int = 0
    result: dict[str, Any] | None = None
    last_error: str | None = None


class RunSummary(BaseModel):
    run_id: str
    application_id: str
    engine: str
    decision: str
    cost_usd: float
    latency_ms: float
    created_at: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    retryable: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class PolicySearchResponse(BaseModel):
    query: str
    hits: list[PolicyClause]
