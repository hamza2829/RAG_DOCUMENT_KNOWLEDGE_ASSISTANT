from __future__ import annotations

import logging
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator, Optional

import psycopg
from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Database:
    pool: ConnectionPool

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection]:
        with self.pool.connection() as conn:
            yield conn

    def close(self) -> None:
        self.pool.close()


_db: Optional[Database] = None


def _configure_connection(conn: psycopg.Connection) -> None:
    register_vector(conn)


def get_db() -> Database:
    global _db
    if _db is not None:
        return _db

    dsn = settings.postgres_dsn()
    logger.info("Creating Postgres connection pool")
    pool = ConnectionPool(
        conninfo=dsn,
        min_size=1,
        max_size=10,
        kwargs={"autocommit": True},
        configure=_configure_connection,
    )
    _db = Database(pool=pool)
    return _db


def row_to_dict(row: Any) -> dict[str, Any]:
    # psycopg returns Row objects that are mapping-like
    try:
        return dict(row)
    except Exception:
        return {k: getattr(row, k) for k in dir(row) if not k.startswith("_")}
