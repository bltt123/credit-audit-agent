"""Pluggable text embeddings for policy retrieval.

The default retrieval path is lexical and offline on purpose (deterministic, no
model download, reproducible evals). This module is the *opt-in* seam: when
``settings.embedding_provider`` is not ``"off"``, ``build_embedder`` returns an
``Embedder`` that ``PolicyIndex`` blends into its lexical score.

Backends:

- ``hashing``: pure-Python feature hashing. Deterministic and offline; a
  dependency-free placeholder that keeps the pipeline runnable in CI/air-gapped
  environments. It is *not* a semantic model - use a real provider for that.
- ``openai``: any OpenAI-compatible ``/embeddings`` endpoint via httpx. Only built
  when explicitly selected; never touched by the default offline path.
"""

from __future__ import annotations

import hashlib
import math
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from credit_audit.core.logging import get_logger

if TYPE_CHECKING:
    from credit_audit.core.config import Settings

log = get_logger(__name__)


@runtime_checkable
class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, text: str) -> list[float]:
        ...


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    if norm == 0.0:
        return vec
    return [x / norm for x in vec]


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def _stable_hash(token: str) -> int:
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big")


class HashingEmbedder:
    """Deterministic, offline feature-hashing embedder (no model, no network)."""

    def __init__(self, dim: int = 256) -> None:
        if dim <= 0:
            raise ValueError("dim must be positive")
        self.dim = dim
        self.name = f"hashing:{dim}"

    def embed(self, text: str) -> list[float]:
        from credit_audit.retrieval.index import tokenize

        vec = [0.0] * self.dim
        for token in tokenize(text):
            vec[_stable_hash(token) % self.dim] += 1.0
        return _normalize(vec)


class OpenAICompatibleEmbedder:
    """Calls an OpenAI-compatible ``/embeddings`` endpoint. Opt-in only."""

    def __init__(
        self,
        *,
        model: str,
        base_url: str,
        api_key: str,
        dim: int = 1536,
        timeout_s: float = 30.0,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.dim = dim
        self.timeout_s = timeout_s
        self.name = f"openai:{model}"

    def embed(self, text: str) -> list[float]:
        import httpx

        response = httpx.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": text},
            timeout=self.timeout_s,
        )
        response.raise_for_status()
        data = response.json()["data"][0]["embedding"]
        return _normalize([float(x) for x in data])


def build_embedder(settings: "Settings") -> Embedder | None:
    """Return an embedder when enabled, else ``None`` (pure lexical path)."""
    provider = getattr(settings, "embedding_provider", "off")
    if provider == "off":
        return None
    if provider == "hashing":
        return HashingEmbedder(dim=getattr(settings, "embedding_dim", 256))
    if provider == "openai":
        return OpenAICompatibleEmbedder(
            model=settings.embedding_model,
            base_url=settings.embedding_base_url,
            api_key=settings.embedding_api_key,
            dim=settings.embedding_dim,
        )
    raise ValueError(f"unknown embedding provider: {provider!r}")
