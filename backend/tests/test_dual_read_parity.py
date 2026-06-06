"""Commit 6 kill-signal gate: dual-read router + drift detection.

These tests exercise the 4-quadrant precedence table from
backend/repository_router.py:_dual_call — including the Red Team #7
fix (when both backends raise, the SQLite exception propagates so
the route surfaces a 500, not a silent 200-empty).

Each test sets KG_PERSISTENCE_BACKEND for its own scope via the
existing `monkeypatch` fixture so tests don't leak mode state between
each other.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

import pytest


# ════════════════════════════════════════════════════════════════════
# Parity seed helper — same data in both backends
# ════════════════════════════════════════════════════════════════════


@pytest.fixture
def parity_seeded(seeded_graph, tmp_db_path):
    """Mirror the seeded_graph fixture's data into the SQLite tmp DB
    so SQLite and Postgres both have an identical 5-node / 4-edge fixture.

    The Postgres side is already seeded by `seeded_graph`. We append to
    SQLite using IDs that don't collide (n1..n5, e1..e4 match the PG
    seed). On test teardown the seeded_graph CASCADE wipes Postgres;
    SQLite stays dirty for the session but each test's assertions only
    look at the rows it inserted itself.
    """
    sq = sqlite3.connect(str(tmp_db_path))
    # Wipe ALL nodes/edges — other SAG tests that exercise /api/command
    # (test_command_approval) seed real nodes via the FastAPI startup,
    # which would otherwise leak into the get_nodes() total count.
    sq.executescript("""
        DELETE FROM edges;
        DELETE FROM nodes;
    """)
    sq.executemany(
        "INSERT INTO nodes (id, type, name, description, complexity, safety, "
        "                    token_cost, behaviors, examples) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        [
            ("n1", "pattern", "Zebra Pattern", "last alphabetically",
             "high", "medium", 100, '["b1"]', '["ex1"]'),
            ("n2", "pattern", "Alpha Pattern", "first alphabetically",
             "low", "high", None, '["b2"]', None),
            ("n3", "tool", "Bravo Tool", "middle alphabetically",
             "medium", None, 50, None, '["ex3"]'),
            ("n4", "tool", "Charlie Tool", "description with KEYWORD",
             "low", None, None, None, None),
            ("n5", "concept", "Delta Concept", "a concept",
             None, None, None, None, None),
        ],
    )
    sq.executemany(
        "INSERT INTO edges (id, from_node, to_node, type, weight, confidence, "
        "                    description, synergy) "
        "VALUES (?,?,?,?,?,?,?,?)",
        [
            ("e1", "n1", "n2", "depends_on", 0.9, 0.8, "highest weight",
             '"high"'),
            ("e2", "n2", "n3", "depends_on", 0.7, 0.6, "second", None),
            ("e3", "n3", "n4", "uses", 0.5, None, "third", None),
            ("e4", "n4", "n5", "uses", 0.3, 0.4, "lowest", None),
        ],
    )
    sq.commit()
    sq.close()

    yield seeded_graph

    # Teardown: clear the SQLite side too so other tests don't see
    # these rows.
    sq = sqlite3.connect(str(tmp_db_path))
    sq.executescript("""
        DELETE FROM edges;
        DELETE FROM nodes;
    """)
    sq.commit()
    sq.close()


# ════════════════════════════════════════════════════════════════════
# Mode-switching: sqlite / postgres / dual
# ════════════════════════════════════════════════════════════════════


def test_sqlite_mode_returns_sqlite_shape(parity_seeded, monkeypatch):
    """In sqlite mode the router calls database.get_nodes — result must
    NOT have graph_id (SQLite is single-graph per file)."""
    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "sqlite")
    import repository_router
    nodes, total = repository_router.get_nodes()
    assert total == 5
    assert all("graph_id" not in n for n in nodes)


def test_postgres_mode_returns_pg_shape(parity_seeded, monkeypatch):
    """In postgres mode the router calls repository_pg — result rows
    carry graph_id."""
    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "postgres")
    monkeypatch.setenv("KG_ACTIVE_GRAPH", parity_seeded)
    import repository_router
    nodes, total = repository_router.get_nodes()
    assert total == 5
    assert all("graph_id" in n for n in nodes)


def test_dual_mode_returns_pg_when_matching(parity_seeded, monkeypatch):
    """In dual mode with matching data, the router returns the Postgres
    result (per cycle plan: writes → sqlite, reads → postgres)."""
    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "dual")
    monkeypatch.setenv("KG_ACTIVE_GRAPH", parity_seeded)
    import repository_router
    nodes, total = repository_router.get_nodes()
    assert total == 5
    # Postgres shape carries graph_id; SQLite would not.
    assert all("graph_id" in n for n in nodes)


# ════════════════════════════════════════════════════════════════════
# Drift detection — _results_match
# ════════════════════════════════════════════════════════════════════


def test_results_match_strips_graph_id():
    """The strip-and-compare helper must consider rows equivalent if
    they only differ by graph_id (Postgres-only field)."""
    import repository_router as r
    sqlite_like = ([{"id": "n1", "name": "X"}], 1)
    pg_like = ([{"id": "n1", "name": "X", "graph_id": "uuid-here"}], 1)
    assert r._results_match(sqlite_like, pg_like) is True


def test_results_match_strips_timestamps():
    """created_at/updated_at differ between backends (timezone, precision).
    Drift detector must ignore them."""
    import repository_router as r
    a = ({"created_at": "2026-06-06T19:00:00", "v": 1},)
    b = ({"created_at": "2026-06-06T19:00:00.123456+00:00", "v": 1},)
    assert r._results_match(a, b) is True


def test_results_match_detects_real_drift():
    """A genuine semantic difference (different node count) IS drift."""
    import repository_router as r
    sqlite_like = ([{"id": "n1"}, {"id": "n2"}], 2)
    pg_like = ([{"id": "n1"}], 1)
    assert r._results_match(sqlite_like, pg_like) is False


# ════════════════════════════════════════════════════════════════════
# Precedence (Red Team #7) — direct unit tests via injected callables
# ════════════════════════════════════════════════════════════════════


def test_dual_call_returns_pg_when_both_succeed(monkeypatch):
    monkeypatch.setattr(
        "repository_router._log_parity_drift", lambda *a, **k: None,
    )
    import repository_router
    result = repository_router._dual_call(
        "test_op",
        sqlite_fn=lambda: ([{"id": "x"}], 1),
        pg_fn=lambda: ([{"id": "x"}], 1),
    )
    assert result == ([{"id": "x"}], 1)


def test_dual_call_returns_pg_when_sqlite_raises(monkeypatch):
    drift_log = []
    monkeypatch.setattr(
        "repository_router._log_parity_drift",
        lambda *a, **k: drift_log.append((a, k)),
    )
    import repository_router

    def sqlite_fn():
        raise RuntimeError("sqlite-disk-corrupted")
    result = repository_router._dual_call(
        "test_op",
        sqlite_fn=sqlite_fn,
        pg_fn=lambda: ([{"id": "x"}], 1),
    )
    assert result == ([{"id": "x"}], 1)
    assert len(drift_log) == 1
    assert drift_log[0][1].get("note") == "sqlite_raised"


def test_dual_call_returns_sqlite_when_pg_raises(monkeypatch):
    drift_log = []
    monkeypatch.setattr(
        "repository_router._log_parity_drift",
        lambda *a, **k: drift_log.append((a, k)),
    )
    import repository_router

    def pg_fn():
        raise RuntimeError("pg-connection-lost")
    result = repository_router._dual_call(
        "test_op",
        sqlite_fn=lambda: ([{"id": "x"}], 1),
        pg_fn=pg_fn,
    )
    assert result == ([{"id": "x"}], 1)
    assert len(drift_log) == 1
    assert drift_log[0][1].get("note") == "pg_raised"


def test_dual_call_raises_sqlite_when_both_raise(monkeypatch):
    """Red Team #7: both broken → caller gets 500, not silent empty."""
    monkeypatch.setattr(
        "repository_router._log_parity_drift", lambda *a, **k: None,
    )
    import repository_router

    sqlite_err = ValueError("sqlite-specific-error")
    pg_err = RuntimeError("pg-specific-error")

    def sqlite_fn():
        raise sqlite_err

    def pg_fn():
        raise pg_err

    with pytest.raises(ValueError, match="sqlite-specific-error"):
        repository_router._dual_call(
            "test_op", sqlite_fn=sqlite_fn, pg_fn=pg_fn,
        )


def test_dual_call_logs_drift_when_results_differ(monkeypatch):
    """Both succeed but disagree → drift is logged AND PG is still
    returned (dual mode prefers PG; SQLite is the shadow)."""
    drift_log = []
    monkeypatch.setattr(
        "repository_router._log_parity_drift",
        lambda *a, **k: drift_log.append((a, k)),
    )
    import repository_router
    result = repository_router._dual_call(
        "test_op",
        sqlite_fn=lambda: ([{"id": "n1"}], 1),
        pg_fn=lambda: ([{"id": "n1"}, {"id": "n2"}], 2),
    )
    # Dual mode returns PG.
    assert result == ([{"id": "n1"}, {"id": "n2"}], 2)
    # Drift was logged.
    assert len(drift_log) == 1


# ════════════════════════════════════════════════════════════════════
# End-to-end: parity drift event persists to events table
# ════════════════════════════════════════════════════════════════════


def test_drift_event_persists_to_events_table(parity_seeded, monkeypatch):
    """In dual mode with a genuine divergence, a row should land in
    events with kind='read_parity_drift'. We force a divergence by
    mutating SQLite after Postgres was seeded."""
    import psycopg
    import sqlite3
    # Delete a SQLite row so SQLite shows 4 nodes vs Postgres's 5.
    sq = sqlite3.connect(os.environ["DATABASE_PATH"])
    sq.execute("DELETE FROM nodes WHERE id = 'n5';")
    sq.commit()
    sq.close()

    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "dual")
    monkeypatch.setenv("KG_ACTIVE_GRAPH", parity_seeded)
    import repository_router
    # Trigger a read — should detect drift and log to events.
    nodes, total = repository_router.get_nodes()
    assert total == 5  # Postgres view wins in dual mode

    # Now verify the events table received a row. DATABASE_URL is
    # already the right postgresql:// string from the seeded_graph
    # fixture's chain.
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    with conn.cursor() as cur:
        cur.execute(
            "SELECT payload FROM events "
            "WHERE kind = 'read_parity_drift' "
            "  AND payload->>'operation' = 'get_nodes' "
            "ORDER BY id DESC LIMIT 1;"
        )
        row = cur.fetchone()
    conn.close()

    assert row is not None, "No drift event landed in events table"
    payload = row[0]  # already parsed by psycopg's JSONB adapter
    assert payload["operation"] == "get_nodes"
    assert "summary" in payload
