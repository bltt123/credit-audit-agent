"""LangGraph checkpointer selection.

Postgres is the production target (ADR-003): interrupt/resume needs the graph
state to outlive the process so a reviewer can approve hours later. SQLite and
in-memory are the local fallbacks; the fallback is logged rather than silent so
nobody mistakes an in-memory demo for durable review.
"""

from __future__ import annotations

import importlib.util

from credit_audit.core.logging import get_logger

log = get_logger(__name__)


def build_checkpointer(database_url: str) -> object | None:
    if (
        database_url.startswith("postgres")
        and importlib.util.find_spec("langgraph.checkpoint.postgres") is not None
    ):
        from langgraph.checkpoint.postgres import PostgresSaver  # type: ignore[import-not-found]

        log.info("checkpointer=postgres (durable human review enabled)")
        return PostgresSaver.from_conn_string(database_url)

    if importlib.util.find_spec("langgraph.checkpoint.sqlite") is not None:
        from langgraph.checkpoint.sqlite import SqliteSaver  # type: ignore[import-not-found]

        log.info("checkpointer=sqlite (local only, single process)")
        return SqliteSaver.from_conn_string("artifacts/checkpoints.sqlite")

    from langgraph.checkpoint.memory import InMemorySaver

    log.warning("checkpointer=memory: human review state will not survive a restart")
    return InMemorySaver()
