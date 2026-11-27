"""Engine factory.

SQLite is the default so the project has zero infrastructure dependencies; the
same factory accepts a Postgres URL, which is what docker-compose points at.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine


def _prepare_sqlite(url: str) -> None:
    prefix = "sqlite+pysqlite:///"
    if url.startswith(prefix):
        raw = url[len(prefix) :]
        if raw and raw != ":memory:":
            Path(raw).parent.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=4)
def get_engine(database_url: str) -> Engine:
    _prepare_sqlite(database_url)
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, future=True, pool_pre_ping=True, connect_args=connect_args)
