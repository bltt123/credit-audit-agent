"""Job use case: the queue is a table, and the transitions are checked here.

A real broker would give at-least-once delivery; with `claim_next()` the guarantee
is "single worker, at-most-once". ADR-006 states the scale at which that stops
being acceptable instead of pretending it never does.
"""

from __future__ import annotations

import uuid
from typing import Any

from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.core.lifecycle import Runtime
from credit_audit.domain.job import Job, JobStatus


class JobService:
    def __init__(self, runtime: Runtime) -> None:
        self._repo = runtime.repo

    def submit(
        self,
        *,
        application_id: str,
        documents: list[str],
        loan_amount: float | None = None,
        tenor_months: int | None = None,
    ) -> Job:
        job = Job(
            job_id=f"JOB-{uuid.uuid4().hex[:10]}",
            kind="audit",
            payload={
                "application_id": application_id,
                "documents": documents,
                "loan_amount": loan_amount,
                "tenor_months": tenor_months,
            },
            status=JobStatus.QUEUED,
        )
        self._repo.save_job(job)
        return job

    def get(self, job_id: str) -> Job:
        job = self._repo.get_job(job_id)
        if job is None:
            raise AppError(ErrorCode.JOB_NOT_FOUND, f"job {job_id} not found", details={"job_id": job_id})
        return job

    def list(self, *, status: JobStatus | None = None, limit: int = 50) -> list[Job]:
        return self._repo.list_jobs(status=status, limit=limit)

    def claim_next(self) -> Job | None:
        return self._repo.claim_next()

    def mark(
        self, job: Job, status: JobStatus, *, result: dict[str, Any] | None = None, error: str | None = None
    ) -> Job:
        updated = job.model_copy(
            update={"status": status, "result": result or job.result, "last_error": error}
        )
        self._repo.save_job(updated)
        return updated
