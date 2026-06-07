"""Postgres + pgvector engine and session factory.

Introduced in Commit 3 of the Postgres+pgvector+G6+SAG modernization
cycle (see .scientifix/plan_20260606T131226.md and
docs/plans/sqlite-schema-inventory.md).

This module is intentionally thin — its job is to:

1. Resolve DATABASE_URL from the environment (4-file load_dotenv chain
   that backend/main.py already establishes; see CLAUDE.md
   "Environment loading order").
2. Build a SQLAlchemy 2.0 engine using the psycopg 3 driver.
3. Register pgvector type adapters on each new connection.
4. Expose a SessionLocal factory + get_session() context manager for
   call sites in repository_pg.py / sag_repository_pg.py (Commits 4–5).

The module is import-safe even when DATABASE_URL is unset — it only
constructs the engine lazily on first call to get_engine(). This means
the sqlite-backend path (KG_PERSISTENCE_BACKEND=sqlite) doesn't pay
import cost or fail on a missing Postgres.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_DATABASE_URL = "postgresql+psycopg://postgres@127.0.0.1:5433/kgf_test"


def resolve_database_url(override: Optional[str] = None) -> str:
    """Resolve the Postgres connection URL.

    Precedence: explicit override > DATABASE_URL env > DEFAULT_DATABASE_URL.

    The DEFAULT_DATABASE_URL targets the Ubuntu (proot-distro) cluster
    documented in docs/plans/termux-postgres-install.md. Hardcoded default
    is intentional: it makes Commit 3 verification (`alembic upgrade head`)
    work without env setup, which matters for the kill-signal gate.

    SQLAlchemy requires the `postgresql+psycopg://` scheme to select the
    psycopg 3 driver explicitly (psycopg 2 would be the default). If the
    caller passes a plain `postgresql://` URL, we rewrite it.
    """
    url = override or os.getenv("DATABASE_URL") or DEFAULT_DATABASE_URL
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker[Session]] = None


def get_engine(database_url: Optional[str] = None) -> Engine:
    """Return a module-level engine, building it on first call.

    Pgvector type adapters are wired via a `connect` event hook so every
    raw connection in the pool registers `vector` before any caller can
    query an embeddings row. Without this, psycopg would deserialize
    vector columns as strings.
    """
    global _engine, _SessionLocal
    if _engine is not None and database_url is None:
        return _engine

    url = resolve_database_url(database_url)
    # Pool capped tight for Termux: SQLAlchemy defaults (5 + 10 overflow = 15
    # conns per process) × N uvicorn workers saturates proot-distro PG fast.
    # pool_recycle=300 evicts conns the proot wrapper may have lost during
    # an Android background pause. pool_pre_ping survives wrapper restarts.
    engine = create_engine(
        url,
        pool_size=2,
        max_overflow=2,
        pool_recycle=300,
        pool_pre_ping=True,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _register_vector(dbapi_conn, _connection_record):
        from pgvector.psycopg import register_vector
        register_vector(dbapi_conn)

    if database_url is None:
        _engine = engine
        _SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the module-level SessionLocal factory, building it lazily."""
    if _SessionLocal is None:
        get_engine()
    assert _SessionLocal is not None  # for mypy
    return _SessionLocal


@contextmanager
def get_session() -> Iterator[Session]:
    """Context-managed SQLAlchemy session.

    Commits on clean exit; rolls back on exception. Always closes.
    Prefer this over manual sessionmaker() calls in repository code.
    """
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def dispose_engine() -> None:
    """Tear down the module-level engine. Used by tests + the dual-read
    router (Commit 6) when KG_PERSISTENCE_BACKEND flips at runtime.
    """
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None
