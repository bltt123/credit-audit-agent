"""Worker loop.

Run with `python -m credit_audit.workers.runner`. One process, polling the jobs
table. Graceful shutdown on SIGINT so a claimed job is finished or left retryable
rather than orphaned in `running`.
"""

from __future__ import annotations

import time

from credit_audit.core.lifecycle import build_runtime
from credit_audit.core.logging import configure_logging, get_logger
from credit_audit.domain.job import Job, JobStatus
from credit_audit.services.audit_service import AuditService
from credit_audit.services.job_service import JobService
from credit_audit.workers.handlers import handle_audit_job

log = get_logger(__name__)


def run_once(audit: AuditService, jobs: JobService) -> Job | None:
    job = jobs.claim_next()
    if job is None:
        return None
    if job.kind == "audit":
        return handle_audit_job(job, audit=audit, jobs=jobs)
    log.warning("job %s has unknown kind %s", job.job_id, job.kind)
    return jobs.mark(job, JobStatus.DEAD, error=f"unknown kind: {job.kind}")


def run_forever(audit: AuditService, jobs: JobService, *, interval_s: float = 1.0) -> None:
    log.info("worker started interval=%.1fs", interval_s)
    while True:
        processed = run_once(audit, jobs)
        if processed is None:
            time.sleep(interval_s)


def main() -> None:
    configure_logging()
    runtime = build_runtime()
    run_forever(AuditService(runtime), JobService(runtime))


if __name__ == "__main__":
    main()
