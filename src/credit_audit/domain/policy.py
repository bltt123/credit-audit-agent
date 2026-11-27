"""Policy clauses retrieved from the local knowledge base."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PolicyClause(BaseModel):
    clause_id: str
    title: str
    text: str
    tags: list[str] = Field(default_factory=list)
    score: float = 0.0

    def citation(self) -> str:
        return f"{self.clause_id} {self.title}"
