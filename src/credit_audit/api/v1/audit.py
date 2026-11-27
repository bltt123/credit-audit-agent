"""Audit endpoints: synchronous run, asynchronous submit, review resume, history."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from credit_audit.api.deps import get_audit_service, get_job_service
from credit_audit.api.schemas import AuditRequest, AuditRunResponse, ReviewRequest, RunSummary
from credit_audit.domain.decision import AuditReport
from credit_audit.services.audit_service import AuditService
from credit_audit.services.job_service import JobService

router = APIRouter(tags=["audit"])


@router.post("/audit/run", response_model=AuditRunResponse)
def run_audit(
    request: AuditRequest,
    audit: AuditService = Depends(get_audit_service),
) -> AuditRunResponse:
    outcome = audit.run(
        application_id=request.application_id,
        documents=request.documents,
        loan_amount=request.loan_amount,
        tenor_months=request.tenor_months,
    )
    return AuditRunResponse(
        run_id=outcome.run_id,
        engine=outcome.engine,
        awaiting_review=outcome.awaiting_review,
        report=outcome.report,
    )


@router.post("/audit", status_code=202)
def submit_audit(request: AuditRequest, jobs: JobService = Depends(get_job_service)) -> dict[str, str]:
    job = jobs.submit(
        application_id=request.application_id,
        documents=request.documents,
        loan_amount=request.loan_amount,
        tenor_months=request.tenor_months,
    )
    return {"job_id": job.job_id, "status": job.status.value}


@router.get("/audit/{run_id}", response_model=AuditReport)
def get_report(run_id: str, audit: AuditService = Depends(get_audit_service)) -> AuditReport:
    report = audit.get_report(run_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"run {run_id} not found")
    return report


@router.post("/audit/{run_id}/review", response_model=AuditRunResponse)
def review(
    run_id: str,
    request: ReviewRequest,
    audit: AuditService = Depends(get_audit_service),
) -> AuditRunResponse:
    outcome = audit.review(run_id, outcome=request.outcome, approver=request.approver)
    return AuditRunResponse(run_id=outcome.run_id, engine=outcome.engine, report=outcome.report)


@router.get("/runs", response_model=list[RunSummary])
def list_runs(
    limit: int = Query(default=20, ge=1, le=200),
    audit: AuditService = Depends(get_audit_service),
) -> list[RunSummary]:
    return [RunSummary.model_validate(row) for row in audit.list_runs(limit=limit)]
