"""Deterministic policy retrieval (lexical + tag boost), with optional embeddings.

Scoring is IDF-weighted token overlap. CJK text has no spaces, so bigrams are
emitted alongside ASCII words; that is enough to separate "逾期" from "期限"
without a tokenizer dependency.

Embeddings are an *optional* re-rank: when an embedder is supplied, a cosine
similarity term is blended into the lexical score. The default path stays
lexical so evaluation remains deterministic and offline; see
`retrieval/embedding.py`.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from credit_audit.core.logging import get_logger
from credit_audit.domain.policy import PolicyClause

if TYPE_CHECKING:
    from credit_audit.core.config import Settings
    from credit_audit.retrieval.embedding import Embedder

log = get_logger(__name__)
_ASCII = re.compile(r"[a-z0-9_]{2,}")
_CJK = re.compile(r"[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    lowered = text.casefold()
    tokens = _ASCII.findall(lowered)
    cjk = _CJK.findall(lowered)
    tokens.extend("".join(cjk[i : i + 2]) for i in range(len(cjk) - 1))
    tokens.extend(cjk)
    return tokens


def _clause_text(clause: PolicyClause) -> str:
    return f"{clause.title} {clause.text} " + " ".join(clause.tags)


@dataclass(slots=True)
class _Entry:
    clause: PolicyClause
    term_freq: Counter[str]


class PolicyIndex:
    def __init__(
        self,
        clauses: list[PolicyClause],
        *,
        embedder: "Embedder | None" = None,
        alpha: float = 0.5,
    ) -> None:
        self._entries = [
            _Entry(clause=clause, term_freq=Counter(tokenize(_clause_text(clause))))
            for clause in clauses
        ]
        self._df = Counter(term for entry in self._entries for term in entry.term_freq)
        self._size = max(len(self._entries), 1)
        self._embedder = embedder
        self._alpha = alpha
        self._vectors = (
            [embedder.embed(_clause_text(entry.clause)) for entry in self._entries] if embedder else []
        )

    def __len__(self) -> int:
        return len(self._entries)

    def _idf(self, term: str) -> float:
        return math.log((1 + self._size) / (1 + self._df.get(term, 0))) + 1.0

    def search(self, query: str, *, k: int = 3, tags: set[str] | None = None) -> list[PolicyClause]:
        query_terms = Counter(tokenize(query))
        if not query_terms:
            return []

        query_vec: list[float] | None = None
        if self._embedder is not None:
            from credit_audit.retrieval.embedding import cosine

            query_vec = self._embedder.embed(query)

        scored: list[PolicyClause] = []
        for i, entry in enumerate(self._entries):
            if tags and not tags.intersection(entry.clause.tags):
                continue
            score = sum(
                query_terms[term] * self._idf(term) * entry.term_freq.get(term, 0) for term in query_terms
            )
            if query_vec is not None:
                score += self._alpha * cosine(query_vec, self._vectors[i])
            tag_bonus = 0.5 * len(tags.intersection(entry.clause.tags)) if tags else 0.0
            if score > 0:
                scored.append(entry.clause.model_copy(update={"score": round(score + tag_bonus, 4)}))
        scored.sort(key=lambda clause: clause.score, reverse=True)
        return scored[:k]


def _default_path() -> Path:
    return Path(__file__).with_name("data") / "policy_clauses.json"


@lru_cache(maxsize=8)
def _load_clauses(path: str | None) -> tuple[PolicyClause, ...]:
    corpus = Path(path) if path else _default_path()
    raw = json.loads(corpus.read_text(encoding="utf-8"))
    clauses = tuple(PolicyClause.model_validate(item) for item in raw["clauses"])
    log.info("policy index loaded clauses=%s source=%s", len(clauses), corpus.name)
    return clauses


@lru_cache(maxsize=8)
def get_policy_index(path: str | None = None) -> PolicyIndex:
    """Lexical index (default, deterministic, offline)."""
    return PolicyIndex(list(_load_clauses(path)))


def build_policy_index(
    *,
    embedder: "Embedder | None" = None,
    alpha: float = 0.5,
    path: str | None = None,
) -> PolicyIndex:
    return PolicyIndex(list(_load_clauses(path)), embedder=embedder, alpha=alpha)


_EMBED_INDEX_CACHE: dict[tuple[str, float], PolicyIndex] = {}


def get_active_index(settings: "Settings") -> PolicyIndex:
    """Return the lexical index, or a cached embedding index when enabled."""
    from credit_audit.retrieval.embedding import build_embedder

    embedder = build_embedder(settings)
    if embedder is None:
        return get_policy_index()
    key = (embedder.name, settings.embedding_alpha)
    cached = _EMBED_INDEX_CACHE.get(key)
    if cached is None:
        cached = build_policy_index(embedder=embedder, alpha=settings.embedding_alpha)
        _EMBED_INDEX_CACHE[key] = cached
        log.info("embedding policy index built embedder=%s", embedder.name)
    return cached
