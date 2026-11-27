"""Runtime wiring: build one object graph at startup, inject it downward.

Deliberately import-light: heavy adapters (LLM clients, DB engine) are created
here so that `domain/` and `services/` never import an integration directly.
"""

from __future__ import annotations

from dataclasses import dataclass

from credit_audit.core.config import Settings, get_settings
from credit_audit.core.logging import configure_logging, get_logger

log = get_logger(__name__)


@dataclass(slots=True)
class Runtime:
    settings: Settings
    llm: object
    judge: object
    repo: object
    tracer: object

    @property
    def engine(self) -> str:
        return self.settings.resolve_engine()


def build_runtime(settings: Settings | None = None) -> Runtime:
    from credit_audit.integrations.db.repo import RunRepository
    from credit_audit.integrations.llm.factory import build_judge, build_llm
    from credit_audit.observability.tracing import Tracer

    settings = settings or get_settings()
    configure_logging()
    tracer = Tracer(settings.artifacts_dir)
    runtime = Runtime(
        settings=settings,
        llm=build_llm(settings),
        judge=build_judge(settings),
        repo=RunRepository(settings.database_url),
        tracer=tracer,
    )
    log.info(
        "runtime ready env=%s engine=%s provider=%s judge=%s",
        settings.env,
        runtime.engine,
        settings.llm_provider,
        settings.judge_provider,
    )
    return runtime
