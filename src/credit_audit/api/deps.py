"""FastAPI dependencies.

Services are process-level singletons: `AuditService` holds the pending state used
by the minimal engine and the checkpointer used by LangGraph. Building one per
request would silently break review resume.
"""

from __future__ import annotations

from functools import lru_cache

from credit_audit.core.lifecycle import Runtime, build_runtime
from credit_audit.services.audit_service import AuditService
from credit_audit.services.job_service import JobService

_audit: AuditService | None = None
_jobs: JobService | None = None


@lru_cache(maxsize=1)
def get_runtime() -> Runtime:
    return build_runtime()


def get_audit_service() -> AuditService:
    global _audit
    if _audit is None:
        _audit = AuditService(get_runtime())
    return _audit


def get_job_service() -> JobService:
    global _jobs
    if _jobs is None:
        _jobs = JobService(get_runtime())
    return _jobs


def reset_services() -> None:
    """Test hook: drop singletons and the cached runtime."""
    global _audit, _jobs
    _audit = None
    _jobs = None
    get_runtime.cache_clear()
