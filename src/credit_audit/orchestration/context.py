"""Per-run context.

Nodes receive this instead of reaching for global state, which is what lets the
same node functions run under both engines, and what makes a node trivial to unit
test with a fake LLM and a no-op tracer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from credit_audit.core.config import Settings
from credit_audit.domain.llm import LLMClient, Usage
from credit_audit.extraction.extractor import FieldExtractor
from credit_audit.observability.cost import CostMeter
from credit_audit.observability.tracing import Tracer


@dataclass(slots=True)
class RunContext:
    settings: Settings
    llm: LLMClient
    judge: LLMClient
    repo: Any
    tracer: Tracer
    cost: CostMeter
    extractor: FieldExtractor
    engine: str = "minimal"

    @classmethod
    def create(
        cls,
        *,
        settings: Settings,
        llm: LLMClient,
        judge: LLMClient,
        repo: Any,
        tracer: Tracer,
        engine: str = "minimal",
    ) -> RunContext:
        cost = CostMeter()

        def on_usage(usage: Usage, stage: str) -> None:
            cost.add(usage, stage)

        return cls(
            settings=settings,
            llm=llm,
            judge=judge,
            repo=repo,
            tracer=tracer,
            cost=cost,
            extractor=FieldExtractor(llm, settings, on_usage=on_usage),
            engine=engine,
        )
