"""Repositories.

`create_all` is used at construction so a fresh checkout works with no migration
step. Alembic is wired for schema evolution (migrations/), which is the path a
real deployment takes; the two coexist because both read the same models.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from credit_audit.domain.audit import AuditEvent
from credit_audit.domain.decision import AuditReport
from credit_audit.domain.job import Job, JobStatus
from credit_audit.integrations.db.engine import get_engine
from credit_audit.integrations.db.models import AuditEventRow, Base, JobRow, RunRow


class RunRepository:
    def __init__(self, database_url: str) -> None:
        self._engine = get_engine(database_url)
        Base.metadata.create_all(self._engine)
        self._session = sessionmaker(bind=self._engine, expire_on_commit=False, future=True)

    # -- runs ---------------------------------------------------------------
    def save_report(self, run_id: str, report: AuditReport) -> None:
        with self._session() as session:
            session.merge(
                RunRow(
                    run_id=run_id,
                    application_id=report.application_id,
                    engine=report.engine,
                    decision=report.decision.value,
                    cost_usd=report.cost_usd,
                    latency_ms=report.latency_ms,
                    report=report.model_dump(mode="json"),
                    created_at=datetime.now(tz=timezone.utc),
                )
            )
            session.commit()

    def get_report(self, run_id: str) -> AuditReport | None:
        with self._session() as session:
            row = session.get(RunRow, run_id)
            return AuditReport.model_validate(row.report) if row else None

    def list_runs(self, *, limit: int = 20) -> list[dict[str, Any]]:
        with self._session() as session:
            rows = session.execute(select(RunRow).order_by(RunRow.created_at.desc()).limit(limit)).scalars()
            return [
                {
                    "run_id": row.run_id,
                    "application_id": row.application_id,
                    "engine": row.engine,
                    "decision": row.decision,
                    "cost_usd": row.cost_usd,
                    "latency_ms": row.latency_ms,
                    "created_at": row.created_at.isoformat(),
                }
                for row in rows
            ]

    # -- audit events -------------------------------------------------------
    def append_events(self, run_id: str, events: list[AuditEvent]) -> None:
        if not events:
            return
        with self._session() as session:
            session.add_all(
                AuditEventRow(
                    run_id=run_id,
                    application_id=event.application_id,
                    kind=event.kind.value,
                    actor=event.actor,
                    payload=event.payload,
                    at=event.at,
                )
                for event in events
            )
            session.commit()

    def list_events(self, run_id: str) -> list[dict[str, Any]]:
        with self._session() as session:
            rows = session.execute(
                select(AuditEventRow).where(AuditEventRow.run_id == run_id).order_by(AuditEventRow.id)
            ).scalars()
            return [
                {
                    "kind": row.kind,
                    "actor": row.actor,
                    "payload": row.payload,
                    "at": row.at.isoformat(),
                }
                for row in rows
            ]

    # -- jobs ---------------------------------------------------------------
    def save_job(self, job: Job) -> None:
        with self._session() as session:
            session.merge(
                JobRow(
                    job_id=job.job_id,
                    kind=job.kind,
                    status=job.status.value,
                    payload=job.payload,
                    result=job.result,
                    attempts=job.attempts,
                    max_attempts=job.max_attempts,
                    last_error=job.last_error,
                    created_at=job.created_at,
                    updated_at=datetime.now(tz=timezone.utc),
                )
            )
            session.commit()

    def get_job(self, job_id: str) -> Job | None:
        with self._session() as session:
            row = session.get(JobRow, job_id)
            return self._to_job(row) if row else None

    def list_jobs(self, *, status: JobStatus | None = None, limit: int = 50) -> list[Job]:
        with self._session() as session:
            statement = select(JobRow).order_by(JobRow.created_at.desc()).limit(limit)
            if status is not None:
                statement = statement.where(JobRow.status == status.value)
            return [self._to_job(row) for row in session.execute(statement).scalars()]

    def claim_next(self) -> Job | None:
        """Naive single-worker claim. A second worker would need SELECT ... FOR UPDATE SKIP LOCKED."""
        with self._session() as session:
            row = (
                session.execute(select(JobRow).where(JobRow.status == JobStatus.QUEUED.value).limit(1))
                .scalars()
                .first()
            )
            if row is None:
                return None
            row.status = JobStatus.RUNNING.value
            row.attempts += 1
            row.updated_at = datetime.now(tz=timezone.utc)
            session.commit()
            session.refresh(row)
            return self._to_job(row)

    @staticmethod
    def _to_job(row: JobRow) -> Job:
        return Job(
            job_id=row.job_id,
            kind=row.kind,
            payload=row.payload or {},
            status=JobStatus(row.status),
            attempts=row.attempts,
            max_attempts=row.max_attempts,
            last_error=row.last_error,
            result=row.result,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def close(self) -> None:
        with Session(self._engine) as session:  # pragma: no cover - explicit cleanup
            session.close()
