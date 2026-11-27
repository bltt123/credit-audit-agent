"""Policy knowledge base endpoints - makes the retrieval layer inspectable."""

from __future__ import annotations

from fastapi import APIRouter, Query

from credit_audit.api.schemas import PolicySearchResponse
from credit_audit.retrieval.index import get_policy_index

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("/search", response_model=PolicySearchResponse)
def search(
    q: str = Query(min_length=1),
    k: int = Query(default=3, ge=1, le=10),
) -> PolicySearchResponse:
    return PolicySearchResponse(query=q, hits=get_policy_index().search(q, k=k))
