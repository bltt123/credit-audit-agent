from __future__ import annotations

import math

from credit_audit.core.config import Settings
from credit_audit.retrieval.embedding import HashingEmbedder, build_embedder, cosine
from credit_audit.retrieval.index import build_policy_index, get_active_index, get_policy_index


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "env": "test",
        "engine": "minimal",
        "llm_provider": "mock",
        "judge_provider": "mock",
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def test_hashing_embedder_is_deterministic_and_normalized() -> None:
    embedder = HashingEmbedder(dim=64)
    a = embedder.embed("逾期 逾期 次数 PLS 等级")
    b = embedder.embed("逾期 逾期 次数 PLS 等级")
    assert a == b
    assert len(a) == 64
    norm = math.sqrt(sum(x * x for x in a))
    assert abs(norm - 1.0) < 1e-9


def test_hashing_embedder_empty_text_is_zero_vector() -> None:
    vec = HashingEmbedder(dim=16).embed("")
    assert len(vec) == 16
    assert all(x == 0.0 for x in vec)


def test_cosine_bounds() -> None:
    assert cosine([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert cosine([1.0, 0.0], [0.0, 1.0]) == 0.0
    assert cosine([], [1.0]) == 0.0
    assert cosine([1.0], [1.0, 2.0]) == 0.0


def test_build_embedder_off_by_default() -> None:
    assert build_embedder(_settings()) is None


def test_build_embedder_hashing_when_enabled() -> None:
    embedder = build_embedder(_settings(embedding_provider="hashing", embedding_dim=32))
    assert isinstance(embedder, HashingEmbedder)
    assert embedder.dim == 32


def test_policy_index_with_embedder_returns_ranked_clauses() -> None:
    index = build_policy_index(embedder=HashingEmbedder(dim=64))
    hits = index.search("逾期 次数 PLS 等级", k=3)
    assert hits, "expected at least one clause"
    scores = [hit.score for hit in hits]
    assert scores == sorted(scores, reverse=True)
    assert all(hit.clause_id for hit in hits)


def test_get_active_index_off_is_lexical() -> None:
    index = get_active_index(_settings())
    assert index is get_policy_index()
    assert index.search("逾期", k=1)


def test_get_active_index_enabled_builds_embedding_index() -> None:
    index = get_active_index(_settings(embedding_provider="hashing", embedding_dim=32))
    assert index is not get_policy_index()
    assert index.search("逾期 次数", k=2)
