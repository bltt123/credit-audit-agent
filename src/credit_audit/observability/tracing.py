"""Span tree plus run records on disk.

Deliberately OpenTelemetry-shaped (name / start / duration / attributes / parent)
without the collector: when a team already runs OTel, `span()` is the only place
that changes.
"""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from credit_audit.core.logging import current_trace_id


@dataclass(slots=True)
class Span:
    span_id: str
    parent_id: str | None
    name: str
    started_at: float
    duration_ms: float = 0.0
    attributes: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "span_id": self.span_id,
            "parent_id": self.parent_id,
            "name": self.name,
            "duration_ms": round(self.duration_ms, 3),
            "attributes": self.attributes,
            "error": self.error,
        }


class Tracer:
    def __init__(self, artifacts_dir: Path) -> None:
        self._traces_dir = Path(artifacts_dir) / "traces"
        self._traces_dir.mkdir(parents=True, exist_ok=True)
        self._spans: list[Span] = []
        self._stack: list[str] = []

    @contextmanager
    def span(self, name: str, **attributes: Any) -> Iterator[Span]:
        span = Span(
            span_id=uuid.uuid4().hex[:12],
            parent_id=self._stack[-1] if self._stack else None,
            name=name,
            started_at=time.perf_counter(),
            attributes=dict(attributes),
        )
        self._stack.append(span.span_id)
        started = time.perf_counter()
        try:
            yield span
        except Exception as exc:  # noqa: BLE001 - re-raised; recorded for the trace
            span.error = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            span.duration_ms = (time.perf_counter() - started) * 1000
            self._stack.pop()
            self._spans.append(span)

    def record_run(self, record: dict[str, Any]) -> Path:
        record.setdefault("trace_id", current_trace_id())
        record.setdefault("spans", [span.as_dict() for span in self._spans])
        path = self._traces_dir / "runs.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        self._spans.clear()
        return path
