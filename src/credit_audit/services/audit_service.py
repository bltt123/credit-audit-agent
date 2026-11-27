"""Audit use case: one run in, one auditable report out.

Responsibilities kept here on purpose: id/trace creation, engine dispatch, timing,
persistence and the audit trail. Nodes stay pure, and the engine stays swappable.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from credit_audit.core.config import Settings
from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.core.lifecycle import Runtime
from credit_audit.core.logging import get_logger, reset_trace_id, set_trace_id
from credit_audit.domain.audit import AuditEvent, AuditEventKind
from credit_audit.domain.decision import AuditReport
from credit_audit.domain.job import Job, JobStatus
from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.graph import resume_graph, run_graph
from credit_audit.orchestration.minimal import resume_minimal, run_minimal
from credit_audit.orchestration.state import AuditState, new_state

log = get_logger(__name__)


@dataclass(slots=True)
class AuditOutcome:
    run_id: str
    application_id: str
    engine: str
    report: AuditReport | None = None
    awaiting_review: bool = False
    events: list[AuditEvent] = field(default_factory=list)

    @property
    def decision(self) -> str:
        return self.report.decision.value if self.report else "human_review"


class AuditService:
    def __init__(self, runtime: Runtime, *, checkpointer: object | None = None) -> None:
        self._runtime = runtime
        self._settings: Settings = runtime.settings
        self._repo = runtime.repo
        self._tracer = runtime.tracer
        if checkpointer is None:
            from credit_audit.integrations.db.checkpointer import build_checkpointer

            checkpointer = build_checkpointer(self._settings.database_url)
        self._checkpointer = checkpointer
        self._pending: dict[str, AuditState] = {}

    # -- run ----------------------------------------------------------------
    def run(
        self,
        *,
        application_id: str,
        documents: list[str],
        loan_amount: float | None = None,
        tenor_months: int | None = None,
        engine: str | None = None,
    ) -> AuditOutcome:
        run_id = f"RUN-{uuid.uuid4().hex[:10]}"
        token = set_trace_id(run_id)
        try:
            return self._run(run_id, application_id, documents, loan_amount, tenor_months, engine)
        finally:
            reset_trace_id(token)

    def _run(
        self,
        run_id: str,
        application_id: str,
        documents: list[str],
        loan_amount: float | None,
        tenor_months: int | None,
        engine: str | None,
    ) -> AuditOutcome:
        resolved_engine = engine or self._settings.resolve_engine()
        ctx = RunContext.create(
            settings=self._settings,
            llm=self._runtime.llm,
            judge=self._runtime.judge,
            repo=self._repo,
            tracer=self._tracer,
            engine=resolved_engine,
        )
        state = new_state(
            run_id=run_id,
            application_id=application_id,
            documents=documents,
            loan_amount=loan_amount,
            tenor_months=tenor_months,
        )
        events = [
            AuditEvent(
                kind=AuditEventKind.RUN_STARTED,
                application_id=application_id,
                payload={"documents": documents, "engine": resolved_engine},
            )
        ]
        started = time.perf_counter()

        try:
            with self._tracer.span("audit.run", application_id=application_id, engine=resolved_engine):
                if resolved_engine == "langgraph":
                    final_state, awaiting = run_graph(ctx, state, self._checkpointer)
                else:
                    final_state, awaiting = run_minimal(ctx, state)
        except AppError as exc:
            events.append(
                AuditEvent(kind=AuditEventKind.ERROR, application_id=application_id, payload=exc.to_payload())
            )
            self._repo.append_events(run_id, events)
            raise

        latency_ms = (time.perf_counter() - started) * 1000
        events.extend(self._parse_events(application_id, final_state))

        if awaiting:
            self._pending[run_id] = final_state
            self._repo.save_job(
                Job(
                    job_id=run_id,
                    kind="audit_review",
                    payload={"run_id": run_id, "application_id": application_id, "documents": documents},
                    status=JobStatus.AWAITING_REVIEW,
                    result={"decision": "human_review", "reasons": final_state.get("reasons")},
                )
            )
            self._repo.append_events(run_id, events)
            log.info("run %s awaiting human review", run_id)
            return AuditOutcome(
                run_id=run_id,
                application_id=application_id,
                engine=resolved_engine,
                awaiting_review=True,
                events=events,
            )

        return self._finish(run_id, application_id, final_state, ctx, latency_ms, events)

    # -- review -------------------------------------------------------------
    def review(self, run_id: str, *, outcome: str, approver: str = "reviewer") -> AuditOutcome:
        token = set_trace_id(run_id)
        try:
            return self._review(run_id, outcome, approver)
        finally:
            reset_trace_id(token)

    def _review(self, run_id: str, outcome: str, approver: str) -> AuditOutcome:
        job = self._repo.get_job(run_id)
        application_id = (job.payload.get("application_id") if job else None) or "unknown"
        engine = self._settings.resolve_engine()
        ctx = RunContext.create(
            settings=self._settings,
            llm=self._runtime.llm,
            judge=self._runtime.judge,
            repo=self._repo,
            tracer=self._tracer,
            engine=engine,
        )
        review = {"outcome": outcome, "approver": approver, "at": datetime.now(tz=timezone.utc).isoformat()}
        events = [
            AuditEvent(
                kind=AuditEventKind.HUMAN_REVIEWED,
                application_id=application_id,
                actor=approver,
                payload=review,
            )
        ]

        if engine == "langgraph":
            final_state, awaiting = resume_graph(ctx, run_id, review, self._checkpointer)
        else:
            pending = self._pending.pop(run_id, None)
            if pending is None:
                raise AppError(
                    ErrorCode.INVALID_STATE,
                    f"no pending state for run {run_id} (minimal engine)",
                    details={"run_id": run_id},
                )
            final_state, awaiting = resume_minimal(ctx, pending, review)

        if awaiting:
            raise AppError(
                ErrorCode.INVALID_STATE, "review did not resolve the interrupt", details={"run_id": run_id}
            )

        if job is not None:
            self._repo.save_job(
                job.model_copy(update={"status": JobStatus.SUCCEEDED, "result": {"decision": outcome}})
            )
        return self._finish(run_id, application_id, final_state, ctx, 0.0, events)

    # -- helpers ------------------------------------------------------------
    def _parse_events(self, application_id: str, state: AuditState) -> list[AuditEvent]:
        events: list[AuditEvent] = []
        for doc_id, raw in (state.get("irs") or {}).items():
            events.append(
                AuditEvent(
                    kind=AuditEventKind.DOCUMENT_PARSED,
                    application_id=application_id,
                    payload={"doc_id": doc_id, "doc_type": raw.get("doc_type"), "parser": raw.get("parser")},
                )
            )
        if state.get("decision"):
            events.append(
                AuditEvent(
                    kind=AuditEventKind.DECISION_MADE,
                    application_id=application_id,
                    payload={"decision": state["decision"], "reasons": state.get("reasons")},
                )
            )
        return events

    def _finish(
        self,
        run_id: str,
        application_id: str,
        state: AuditState,
        ctx: RunContext,
        latency_ms: float,
        events: list[AuditEvent],
    ) -> AuditOutcome:
        raw_report = state.get("report")
        if not raw_report:
            raise AppError(
                ErrorCode.INVALID_STATE, "graph finished without a report", details={"run_id": run_id}
            )
        report = AuditReport.model_validate(raw_report)
        report.latency_ms = round(latency_ms, 2)
        report.cost_usd = ctx.cost.total_usd

        self._repo.save_report(run_id, report)
        events.append(
            AuditEvent(
                kind=AuditEventKind.RUN_FINISHED,
                application_id=application_id,
                payload={
                    "decision": report.decision.value,
                    "latency_ms": report.latency_ms,
                    "cost_usd": report.cost_usd,
                },
            )
        )
        self._repo.append_events(run_id, events)
        self._tracer.record_run(
            {
                "run_id": run_id,
                "application_id": application_id,
                "engine": ctx.engine,
                "decision": report.decision.value,
                "latency_ms": report.latency_ms,
                "cost": ctx.cost.as_dict(),
                "cost_by_stage": ctx.cost.by_stage(),
                "errors": state.get("errors") or [],
            }
        )
        log.info("run %s finished decision=%s cost_usd=%s", run_id, report.decision.value, report.cost_usd)
        return AuditOutcome(
            run_id=run_id, application_id=application_id, engine=ctx.engine, report=report, events=events
        )

    def get_report(self, run_id: str) -> AuditReport | None:
        return self._repo.get_report(run_id)

    def list_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        return self._repo.list_runs(limit=limit)
