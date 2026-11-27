"""Background job state machine.

Kept in the domain (not in workers/) because the transition rules are business
rules: an approval can only be resumed from `awaiting_review`, and a run that
exhausted its retries becomes `dead` rather than being silently dropped.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_REVIEW = "awaiting_review"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    DEAD = "dead"


TERMINAL = {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.DEAD}


class Job(BaseModel):
    job_id: str
    kind: str
    payload: dict[str, Any] = Field(default_factory=dict)
    status: JobStatus = JobStatus.QUEUED
    attempts: int = 0
    max_attempts: int = 3
    last_error: str | None = None
    result: dict[str, Any] | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

    def can_resume(self) -> bool:
        return self.status is JobStatus.AWAITING_REVIEW

    def next_attempt_or_dead(self) -> JobStatus:
        if self.attempts >= self.max_attempts:
            return JobStatus.DEAD
        return JobStatus.QUEUED
