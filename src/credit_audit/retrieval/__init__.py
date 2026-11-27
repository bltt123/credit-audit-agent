"""Policy knowledge base retrieval.

The default corpus is a handful of clauses, so a lexical index with CJK bigrams
and tag boosting is enough - deterministic, offline and testable. Embeddings are
an opt-in re-rank (`retrieval/embedding.py`); `build_policy_index` /
`get_active_index` are the seam where a vector store or embedding provider plugs
in.
"""

from credit_audit.retrieval.embedding import Embedder, build_embedder
from credit_audit.retrieval.index import (
    PolicyIndex,
    build_policy_index,
    get_active_index,
    get_policy_index,
)

__all__ = [
    "Embedder",
    "PolicyIndex",
    "build_embedder",
    "build_policy_index",
    "get_active_index",
    "get_policy_index",
]
