"""Job handlers.

A handler must be idempotent-ish and always leave the job in a terminal or retryable
state. The `audit` handler maps the service outcome onto job semantics: a run that
is waiting for a reviewer is *not* a failure.
"""

from __future__ import annotations

from typing import Any

from credit_audit.core.errors import AppError
from credit_audit.core.logging import get_logger
from credit_audit.domain.job import TERMINAL, Job, JobStatus
from credit_audit.services.audit_service import AuditService
from credit_audit.services.job_service import JobService

log = get_logger(__name__)


def handle_audit_job(job: Job, *, audit: AuditService, jobs: JobService) -> Job:
    payload: dict[str, Any] = job.payload or {}
    try:
        outcome = audit.run(
            application_id=str(payload["application_id"]),
            documents=list(payload["documents"]),
            loan_amount=payload.get("loan_amount"),
            tenor_months=payload.get("tenor_months"),
        )
    except AppError as exc:
        retry_at = job.next_attempt_or_dead()
        log.error("job %s failed attempt=%s code=%s", job.job_id, job.attempts, exc.code.value)
        return jobs.mark(job, retry_at, error=f"{exc.code.value}: {exc.message}")
    except Exception as exc:  # noqa: BLE001 - the job must not vanish
        log.exception("job %s crashed", job.job_id)
        return jobs.mark(job, job.next_attempt_or_dead(), error=f"unhandled: {exc}")

    if outcome.awaiting_review:
        return jobs.mark(
            job,
            JobStatus.AWAITING_REVIEW,
            result={"run_id": outcome.run_id, "decision": "human_review"},
        )
    return jobs.mark(
        job,
        JobStatus.SUCCEEDED,
        result={"run_id": outcome.run_id, "decision": outcome.decision},
    )


def finalise_if_terminal(job: Job) -> bool:
    return job.status in TERMINAL
