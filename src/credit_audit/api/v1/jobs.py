"""Job endpoints: polling surface for the async path."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from credit_audit.api.deps import get_job_service
from credit_audit.api.schemas import JobResponse
from credit_audit.domain.job import JobStatus
from credit_audit.services.job_service import JobService

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=list[JobResponse])
def list_jobs(
    status: JobStatus | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    jobs: JobService = Depends(get_job_service),
) -> list[JobResponse]:
    return [JobResponse.model_validate(job.model_dump()) for job in jobs.list(status=status, limit=limit)]


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: str, jobs: JobService = Depends(get_job_service)) -> JobResponse:
    return JobResponse.model_validate(jobs.get(job_id).model_dump())
