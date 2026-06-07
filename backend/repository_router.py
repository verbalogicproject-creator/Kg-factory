"""Persistence-backend read router.

Introduced in Commit 6 of the cycle. Single façade that multiplexes
EVERY user-facing graph + SAG read between SQLite (the legacy backend
via backend/database.py and backend/collaboration.py) and Postgres
(backend/repository_pg.py and backend/sag_repository_pg.py), governed
by the KG_PERSISTENCE_BACKEND env var:

  sqlite   → reads from SQLite only (legacy default)
  postgres → reads from Postgres only
  dual     → reads from BOTH; returns Postgres; logs drift to
             events.kind='read_parity_drift' for forensic review.

Dual-mode precedence (Red Team #7 — closes the silent-200-empty bug):

  +-----------+----------+--------+-------------------------------+
  | SQLite OK | PG OK    | drift  | result                        |
  +-----------+----------+--------+-------------------------------+
  | yes       | yes      | maybe  | PG result; drift logged if any|
  | yes       | RAISES   | logged | SQLite result (graceful)      |
  | RAISES    | yes      | logged | PG result (graceful)          |
  | RAISES    | RAISES   | n/a    | RAISE the SQLite exception    |
  +-----------+----------+--------+-------------------------------+

The 4th row matters: a route MUST NOT return 200-empty just because
both backends are broken. Returning the SQLite exception makes the
500 + traceback observable upstream.

Graph identity in Postgres mode: the legacy SQLite caller has no
concept of `graph_id`. The router defaults to the slug declared by
KG_ACTIVE_GRAPH (default 'web-components' per kg_databases.json).
Callers that genuinely need cross-graph reads pass `graph=` explicitly.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════════
# Mode resolution + parity drift logging
# ════════════════════════════════════════════════════════════════════


def backend_mode() -> str:
    """Resolve KG_PERSISTENCE_BACKEND with smart default detection.

    Resolution order:
      1. Explicit env override → use whatever it says (sqlite|postgres|dual)
      2. DATABASE_PATH points to an existing SQLite file → 'sqlite'
         (preserves legacy single-file deploys that don't set the new var)
      3. Fall back to 'postgres' (the Commit 14 stabilization default —
         intended for fresh deploys, not pre-existing SQLite installs)

    Why detection: Commit 14 originally hard-coded 'postgres' as default,
    which broke any existing deploy whose backend/.env still pointed
    DATABASE_PATH at master-kg.db. Detecting the SQLite file's presence
    means the operator's existing setup keeps working without an env
    rewrite, while fresh deploys still pick up the Postgres default.

    The pytest harness pins 'sqlite' explicitly in conftest.py, so the
    test suite is unaffected by either branch.
    """
    explicit = os.getenv("KG_PERSISTENCE_BACKEND")
    if explicit:
        return explicit.lower()
    db_path = os.getenv("DATABASE_PATH")
    if db_path and os.path.exists(db_path):
        return "sqlite"
    return "postgres"


def active_graph_slug() -> str:
    """Default graph slug for Postgres calls when caller didn't specify.

    Per kg_databases.json, the historical default is 'web-components'.
    Override at deploy time with KG_ACTIVE_GRAPH if a different graph
    should be the implicit target.
    """
    return os.getenv("KG_ACTIVE_GRAPH", "web-components")


def vector_backend() -> str:
    """Which engine handles `fetch_similar()` / RAG retrieval. Separate from
    backend_mode() because vector search and structured-row reads can
    legitimately diverge — e.g., SQLite for graph data + sqlite-vec for
    vectors on Termux, or Postgres for everything on a Linux server.

    Resolution:
      1. Explicit `KG_VECTOR_BACKEND` env override wins (sqlite_vec | pgvector | none)
      2. backend_mode()=='postgres' → 'pgvector' (cycle's HNSW path)
      3. database.vec_extension_available() → 'sqlite_vec'
      4. Fall through → 'none' (RAG guard refuses, caller must populate
         embeddings via cli_embed_corpus or fall back to legacy O(n) loop
         when graph is under the NODE_COUNT_GUARD)
    """
    explicit = os.getenv("KG_VECTOR_BACKEND")
    if explicit:
        return explicit.lower()
    if backend_mode() == "postgres":
        return "pgvector"
    try:
        # Avoid hard import at module load — keeps the router importable
        # in environments that don't ship database.py (tests, doc builds).
        import database  # noqa: WPS433
        if database.vec_extension_available():
            return "sqlite_vec"
    except Exception:  # noqa: BLE001
        pass
    return "none"


# Fields that exist only in the Postgres result shape (not in SQLite).
# Stripped before drift comparison so we don't false-positive on every row.
_PG_ONLY_FIELDS = frozenset({"graph_id"})

# Volatile fields that may differ in microsecond-level ways between
# backends — comparison-stripped to avoid noise.
_VOLATILE_FIELDS = frozenset({"created_at", "updated_at", "timestamp"})


def _strip_pg_only(obj: Any) -> Any:
    """Recursively strip Postgres-only keys + normalize timestamp shape
    so drift comparison only catches genuine semantic divergence.
    """
    if isinstance(obj, dict):
        return {
            k: _strip_pg_only(v)
            for k, v in obj.items()
            if k not in _PG_ONLY_FIELDS and k not in _VOLATILE_FIELDS
        }
    if isinstance(obj, list):
        return [_strip_pg_only(x) for x in obj]
    if isinstance(obj, tuple):
        return tuple(_strip_pg_only(x) for x in obj)
    return obj


def _summarize_diff(a: Any, b: Any) -> Dict[str, Any]:
    """Quick structural summary of two results for the drift log payload.

    We don't dump the full results (could be megabytes for
    web-components 1770×42218); just enough to triage.
    """
    def _size(x: Any) -> int:
        if isinstance(x, tuple) and len(x) == 2 and isinstance(x[0], list):
            return len(x[0])  # (rows, total) shape
        if isinstance(x, (list, dict)):
            return len(x)
        return 0
    return {
        "sqlite_size": _size(a),
        "pg_size": _size(b),
        "type_sqlite": type(a).__name__,
        "type_pg": type(b).__name__,
    }


def _log_parity_drift(
    operation: str,
    sqlite_result: Any,
    pg_result: Any,
    note: Optional[str] = None,
) -> None:
    """Write a read_parity_drift event to the unified events table.

    Best-effort: if the Postgres connection is down or the events
    table isn't migrated, we log to stderr instead of crashing the
    request. Drift logging must never break a working request.
    """
    payload = {
        "operation": operation,
        "summary": _summarize_diff(sqlite_result, pg_result),
    }
    if note is not None:
        payload["note"] = note
    try:
        from sqlalchemy import text
        from db_postgres import get_engine
        with get_engine().begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO events (kind, sequence, payload)
                    VALUES (
                      'read_parity_drift',
                      (SELECT COALESCE(MAX(sequence), 0) + 1
                       FROM events WHERE kind='read_parity_drift'),
                      CAST(:payload AS jsonb)
                    )
                    """
                ),
                {"payload": json.dumps(payload)},
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Failed to log parity drift for %s: %s — payload=%s",
            operation, exc, payload,
        )


def _results_match(a: Any, b: Any) -> bool:
    """Compare two results after stripping Postgres-only fields and
    volatile timestamp fields. Uses JSON-normalized comparison so dict
    key order doesn't matter.
    """
    a_stripped = _strip_pg_only(a)
    b_stripped = _strip_pg_only(b)
    try:
        a_json = json.dumps(a_stripped, sort_keys=True, default=str)
        b_json = json.dumps(b_stripped, sort_keys=True, default=str)
        return a_json == b_json
    except (TypeError, ValueError):
        # JSON-non-serializable structure (shouldn't happen for our
        # repos). Fall back to direct equality.
        return a_stripped == b_stripped


def _dual_call(
    operation: str,
    sqlite_fn: Callable[[], Any],
    pg_fn: Callable[[], Any],
) -> Any:
    """Run both backends; apply the precedence table; return appropriate
    result. Centralizes the Red Team #7 safety logic so we can't
    accidentally diverge between read operations."""
    sqlite_result: Any = None
    pg_result: Any = None
    sqlite_exc: Optional[BaseException] = None
    pg_exc: Optional[BaseException] = None

    try:
        sqlite_result = sqlite_fn()
    except BaseException as exc:  # noqa: BLE001
        sqlite_exc = exc
    try:
        pg_result = pg_fn()
    except BaseException as exc:  # noqa: BLE001
        pg_exc = exc

    # Row 4: both broken → raise SQLite (route returns 500).
    if sqlite_exc is not None and pg_exc is not None:
        raise sqlite_exc

    # Row 3: SQLite broken, PG OK → log drift, return PG.
    if sqlite_exc is not None:
        _log_parity_drift(
            operation, {"error": str(sqlite_exc)}, pg_result,
            note="sqlite_raised",
        )
        return pg_result

    # Row 2: SQLite OK, PG broken → log drift, return SQLite.
    if pg_exc is not None:
        _log_parity_drift(
            operation, sqlite_result, {"error": str(pg_exc)},
            note="pg_raised",
        )
        return sqlite_result

    # Row 1: both succeeded → compare.
    if not _results_match(sqlite_result, pg_result):
        _log_parity_drift(operation, sqlite_result, pg_result)
    return pg_result


# ════════════════════════════════════════════════════════════════════
# Graph reads
# ════════════════════════════════════════════════════════════════════


def get_nodes(
    node_type: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    graph: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    """Router for backend/database.get_nodes / repository_pg.get_nodes."""
    mode = backend_mode()
    if mode == "sqlite":
        import database
        return database.get_nodes(node_type=node_type, limit=limit, offset=offset)
    if mode == "postgres":
        import repository_pg
        return repository_pg.get_nodes(
            graph or active_graph_slug(),
            node_type=node_type, limit=limit, offset=offset,
        )
    return _dual_call(
        "get_nodes",
        lambda: __import__("database").get_nodes(
            node_type=node_type, limit=limit, offset=offset,
        ),
        lambda: __import__("repository_pg").get_nodes(
            graph or active_graph_slug(),
            node_type=node_type, limit=limit, offset=offset,
        ),
    )


def get_node_by_id(
    node_id: str, graph: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    mode = backend_mode()
    if mode == "sqlite":
        import database
        return database.get_node_by_id(node_id)
    if mode == "postgres":
        import repository_pg
        return repository_pg.get_node_by_id(graph or active_graph_slug(), node_id)
    return _dual_call(
        "get_node_by_id",
        lambda: __import__("database").get_node_by_id(node_id),
        lambda: __import__("repository_pg").get_node_by_id(
            graph or active_graph_slug(), node_id,
        ),
    )


def get_edges(
    edge_type: Optional[str] = None,
    limit: int = 500,
    offset: int = 0,
    graph: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    mode = backend_mode()
    if mode == "sqlite":
        import database
        return database.get_edges(edge_type=edge_type, limit=limit, offset=offset)
    if mode == "postgres":
        import repository_pg
        return repository_pg.get_edges(
            graph or active_graph_slug(),
            edge_type=edge_type, limit=limit, offset=offset,
        )
    return _dual_call(
        "get_edges",
        lambda: __import__("database").get_edges(
            edge_type=edge_type, limit=limit, offset=offset,
        ),
        lambda: __import__("repository_pg").get_edges(
            graph or active_graph_slug(),
            edge_type=edge_type, limit=limit, offset=offset,
        ),
    )


def get_edge_by_id(
    edge_id: str, graph: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    mode = backend_mode()
    if mode == "sqlite":
        import database
        return database.get_edge_by_id(edge_id)
    if mode == "postgres":
        import repository_pg
        return repository_pg.get_edge_by_id(graph or active_graph_slug(), edge_id)
    return _dual_call(
        "get_edge_by_id",
        lambda: __import__("database").get_edge_by_id(edge_id),
        lambda: __import__("repository_pg").get_edge_by_id(
            graph or active_graph_slug(), edge_id,
        ),
    )


def search_nodes(
    query: str,
    search_in: Optional[List[str]] = None,
    node_types: Optional[List[str]] = None,
    limit: int = 20,
    graph: Optional[str] = None,
) -> List[Dict[str, Any]]:
    mode = backend_mode()
    if mode == "sqlite":
        import database
        return database.search_nodes(
            query, search_in=search_in or ["name", "description"],
            node_types=node_types, limit=limit,
        )
    if mode == "postgres":
        import repository_pg
        return repository_pg.search_nodes(
            graph or active_graph_slug(), query,
            search_in=search_in, node_types=node_types, limit=limit,
        )
    return _dual_call(
        "search_nodes",
        lambda: __import__("database").search_nodes(
            query, search_in=search_in or ["name", "description"],
            node_types=node_types, limit=limit,
        ),
        lambda: __import__("repository_pg").search_nodes(
            graph or active_graph_slug(), query,
            search_in=search_in, node_types=node_types, limit=limit,
        ),
    )


def get_stats(graph: Optional[str] = None) -> Dict[str, Any]:
    mode = backend_mode()
    if mode == "sqlite":
        import database
        return database.get_stats()
    if mode == "postgres":
        import repository_pg
        return repository_pg.get_stats(graph or active_graph_slug())
    return _dual_call(
        "get_stats",
        lambda: __import__("database").get_stats(),
        lambda: __import__("repository_pg").get_stats(
            graph or active_graph_slug(),
        ),
    )


# ════════════════════════════════════════════════════════════════════
# SAG reads
# ════════════════════════════════════════════════════════════════════
#
# SAG SQLite reads currently live as methods on
# backend/collaboration.py:CollaborationManager. The router can't
# instantiate one from cold (it needs DATABASE_PATH set, which is
# only true after main.py boot). So we resolve the singleton lazily.


def _sag_sqlite_singleton():
    """Return the CollaborationManager instance attached to main.app.

    Lazy import to keep this module loadable in test contexts where
    main.py isn't yet importable.
    """
    import main  # noqa: F401
    return main.collab


def get_runtime_config(key: Optional[str] = None) -> Dict[str, Any]:
    """SAG runtime config router.

    SQLite side: CollaborationManager.get_runtime_config(key=...)
    returns dict (or empty {} for missing keys).
    Postgres side: sag_repository_pg.get_runtime_config(key=...).
    """
    mode = backend_mode()
    if mode == "sqlite":
        return _sag_sqlite_singleton().get_runtime_config(key)
    if mode == "postgres":
        import sag_repository_pg
        return sag_repository_pg.get_runtime_config(key=key)
    return _dual_call(
        "get_runtime_config",
        lambda: _sag_sqlite_singleton().get_runtime_config(key),
        lambda: __import__("sag_repository_pg").get_runtime_config(key=key),
    )


def get_events(
    session_id: Optional[str] = None,
    since_sequence: Optional[int] = None,
    event_type: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    mode = backend_mode()
    if mode == "sqlite":
        return _sag_sqlite_singleton().get_events(
            session_id=session_id, since_sequence=since_sequence,
            event_type=event_type, limit=limit,
        )
    if mode == "postgres":
        import sag_repository_pg
        return sag_repository_pg.get_events(
            session_id=session_id, since_sequence=since_sequence,
            event_type=event_type, limit=limit,
        )
    return _dual_call(
        "get_events",
        lambda: _sag_sqlite_singleton().get_events(
            session_id=session_id, since_sequence=since_sequence,
            event_type=event_type, limit=limit,
        ),
        lambda: __import__("sag_repository_pg").get_events(
            session_id=session_id, since_sequence=since_sequence,
            event_type=event_type, limit=limit,
        ),
    )
