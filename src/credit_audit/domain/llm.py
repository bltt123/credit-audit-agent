"""LLM port.

The protocol lives in `domain/` so that `extraction/`, `retrieval/` and
`evals/` depend on a contract, never on a provider SDK. Adapters in
`integrations/llm/` implement it; `integrations/llm/mock.py` is a deterministic
implementation used by tests, CI and the offline demo.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = "unknown"

    def total(self) -> int:
        return self.input_tokens + self.output_tokens


class FieldRequest(BaseModel):
    schema_name: str
    doc_type: str
    instructions: str
    context: str
    field_names: list[str]
    hints: dict[str, str] = Field(default_factory=dict)


class TextRequest(BaseModel):
    system: str
    user: str
    temperature: float = 0.1
    max_tokens: int = 800


class LLMResponse(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)
    text: str | None = None
    usage: Usage = Field(default_factory=Usage)
    latency_ms: float = 0.0


@runtime_checkable
class LLMClient(Protocol):
    name: str

    def structured(self, request: FieldRequest) -> LLMResponse: ...

    def text(self, request: TextRequest) -> LLMResponse: ...
