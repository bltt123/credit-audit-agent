"""Audit events.

Append-only. One event per state transition or irreversible action, so a run can
be replayed and an approval can be attributed to a human and a timestamp.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class AuditEventKind(str, Enum):
    RUN_STARTED = "run_started"
    DOCUMENT_PARSED = "document_parsed"
    FIELD_EXTRACTED = "field_extracted"
    RULE_EVALUATED = "rule_evaluated"
    POLICY_RETRIEVED = "policy_retrieved"
    DECISION_MADE = "decision_made"
    HUMAN_REVIEWED = "human_reviewed"
    RUN_FINISHED = "run_finished"
    ERROR = "error"


class AuditEvent(BaseModel):
    kind: AuditEventKind
    application_id: str
    actor: str = "system"
    payload: dict[str, Any] = Field(default_factory=dict)
    at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
