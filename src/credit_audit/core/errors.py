"""Semantic error codes.

Tool and parse failures must be *readable by the agent* (ADR: errors are part of
the observation space). A single opaque exception string forces the model to
guess; a code plus a retryable flag lets the graph decide whether to retry,
degrade, or escalate to a human.
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    PARSE_UNSUPPORTED = "parse_unsupported"
    PARSE_FAILED = "parse_failed"
    OCR_UNAVAILABLE = "ocr_unavailable"
    LLM_TIMEOUT = "llm_timeout"
    LLM_BAD_OUTPUT = "llm_bad_output"
    LLM_UNAVAILABLE = "llm_unavailable"
    TOOL_FAILED = "tool_failed"
    EVIDENCE_NOT_FOUND = "evidence_not_found"
    PERMISSION_DENIED = "permission_denied"
    JOB_NOT_FOUND = "job_not_found"
    INVALID_STATE = "invalid_state"


_RETRYABLE = {
    ErrorCode.LLM_TIMEOUT,
    ErrorCode.LLM_BAD_OUTPUT,
    ErrorCode.LLM_UNAVAILABLE,
    ErrorCode.TOOL_FAILED,
}


class AppError(Exception):
    """Domain exception carrying a machine-readable code."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        details: dict[str, Any] | None = None,
        retryable: bool | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
        self.retryable = (code in _RETRYABLE) if retryable is None else retryable

    def to_payload(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "message": self.message,
            "retryable": self.retryable,
            "details": self.details,
        }

    def __str__(self) -> str:
        return f"[{self.code.value}] {self.message}"
