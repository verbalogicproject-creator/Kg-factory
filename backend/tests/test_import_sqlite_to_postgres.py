"""End-to-end roundtrip tests for backend/import_sqlite_to_postgres.py.

Creates tiny SQLite databases in tmp_path, runs the importer against
a migrated Postgres, and verifies the rows land in the canonical
shape — including the Red Team #5 NULL-edges guard summary count.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest


# ════════════════════════════════════════════════════════════════════
# Helpers — build small SQLite KG fixtures
# ════════════════════════════════════════════════════════════════════


def _build_standard_sqlite(path: Path, with_null_edges: bool = False) -> None:
    """Standard schema: nodes/edges with source_id/target_id."""
    conn = sqlite3.connect(str(path))
    conn.executescript("""
        CREATE TABLE nodes (
          id TEXT PRIMARY KEY, type TEXT NOT NULL, name TEXT NOT NULL,
          description TEXT, complexity TEXT, safety TEXT, token_cost INTEGER,
          behaviors TEXT, examples TEXT
        );
        CREATE TABLE edges (
          id TEXT PRIMARY KEY, source_id TEXT, target_id TEXT, type TEXT NOT NULL,
          weight REAL, confidence REAL, description TEXT,
          synergy TEXT, examples TEXT
        );
    """)
    conn.executemany(
        "INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?)",
        [
            ("n1", "pattern", "Node One", "first node",
             "low", "high", 100, '["b1"]', '["ex1"]'),
            ("n2", "tool", "Node Two", "second node",
             "high", None, None, None, None),
        ],
    )
    rows = [
        ("e1", "n1", "n2", "links", 0.8, 0.7, "good", '"yes"', None),
    ]
    if with_null_edges:
        rows.extend([
            ("e2", None, "n2", "links", 0.5, None, "null source", None, None),
            ("e3", "n1", None, "links", 0.5, None, "null target", None, None),
        ])
    conn.executemany(
        "INSERT INTO edges VALUES (?,?,?,?,?,?,?,?,?)", rows,
    )
    conn.commit()
    conn.close()


def _build_handbooks_sqlite(path: Path) -> None:
    """Handbooks schema: sections/relationships with source_id/target_id."""
    conn = sqlite3.connect(str(path))
    conn.executescript("""
        CREATE TABLE sections (
          id TEXT PRIMARY KEY, type TEXT NOT NULL, name TEXT NOT NULL,
          description TEXT
        );
        CREATE TABLE relationships (
          id TEXT PRIMARY KEY, source_id TEXT, target_id TEXT, type TEXT NOT NULL,
          weight REAL
        );
    """)
    conn.executemany(
        "INSERT INTO sections VALUES (?,?,?,?)",
        [("s1", "concept", "Section A", "desc A"),
         ("s2", "concept", "Section B", "desc B")],
    )
    conn.executemany(
        "INSERT INTO relationships VALUES (?,?,?,?,?)",
        [("r1", "s1", "s2", "refs", 0.5)],
    )
    conn.commit()
    conn.close()


def _write_registry(
    tmp_path: Path,
    entries: list[dict],
) -> Path:
    """Write a kg_databases.json registry pointing at the provided
    SQLite fixtures (paths must be relative to tmp_path so the
    importer's `args.registry.parent / entry["path"]` resolution
    works the same as in production)."""
    reg = {
        "databases": entries,
        "default_database": entries[0]["id"] if entries else None,
        "schema_types": {
            "standard": {"nodes_table": "nodes", "edges_table": "edges",
                         "edge_source_column": "source_id",
                         "edge_target_column": "target_id"},
            "handbooks": {"nodes_table": "sections",
                          "edges_table": "relationships",
                          "edge_source_column": "source_id",
                          "edge_target_column": "target_id"},
        },
    }
    path = tmp_path / "kg_databases.json"
    path.write_text(json.dumps(reg), encoding="utf-8")
    return path


def _run_importer(
    registry: Path,
    target_url: str,
    sag_source: Path | None = None,
) -> subprocess.CompletedProcess:
    BACKEND_DIR = Path(__file__).resolve().parent.parent
    importer = BACKEND_DIR / "import_sqlite_to_postgres.py"
    cmd = [
        sys.executable, str(importer),
        "--registry", str(registry),
        "--target", target_url,
    ]
    if sag_source is not None:
        cmd.extend(["--sag-source", str(sag_source)])
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)


# ════════════════════════════════════════════════════════════════════
# Graph import — standard schema + handbooks rename + NULL filtering
# ════════════════════════════════════════════════════════════════════


def test_importer_round_trips_standard_schema(migrated_postgres, tmp_path):
    sqlite_path = tmp_path / "standard.db"
    _build_standard_sqlite(sqlite_path, with_null_edges=False)
    registry = _write_registry(tmp_path, [{
        "id": "imp-test-std",
        "name": "Import Test Standard",
        "description": "test fixture",
        "path": "standard.db",
        "schema_type": "standard",
        "business_critical": False,
    }])

    proc = _run_importer(registry, migrated_postgres)
    assert proc.returncode == 0, f"importer failed: {proc.stderr}"
    assert "Graphs imported:           1" in proc.stdout
    assert "Nodes imported:            2" in proc.stdout
    assert "Edges imported:            1" in proc.stdout

    # Verify the round-tripped node has unpacked JSONB correctly.
    import repository_pg
    nodes, total = repository_pg.get_nodes("imp-test-std")
    assert total == 2
    n1 = next(n for n in nodes if n["id"] == "n1")
    assert n1["complexity"] == "low"
    assert n1["safety"] == "high"
    assert n1["token_cost"] == 100
    assert json.loads(n1["behaviors"]) == ["b1"]


def test_importer_filters_null_edges_and_reports_count(migrated_postgres, tmp_path):
    """Red Team #5 gate: NULL source/target edges must be dropped AND
    the drop count must appear in the summary so operators notice."""
    sqlite_path = tmp_path / "with-nulls.db"
    _build_standard_sqlite(sqlite_path, with_null_edges=True)
    registry = _write_registry(tmp_path, [{
        "id": "imp-test-nulls",
        "name": "Import Test NULL Filtering",
        "description": "with NULL edge ends",
        "path": "with-nulls.db",
        "schema_type": "standard",
        "business_critical": False,
    }])

    proc = _run_importer(registry, migrated_postgres)
    assert proc.returncode == 0, f"importer failed: {proc.stderr}"
    # Source had 3 edges; 1 valid + 2 NULL-end.
    assert "Edges imported:            1" in proc.stdout
    assert "Edges dropped (NULL ends): 2" in proc.stdout

    import repository_pg
    edges, total = repository_pg.get_edges("imp-test-nulls")
    assert total == 1
    assert all(e["from_node"] is not None and e["to_node"] is not None
               for e in edges)


def test_importer_handles_handbooks_table_rename(migrated_postgres, tmp_path):
    """handbooks variant: sections→nodes, relationships→edges."""
    sqlite_path = tmp_path / "handbooks.db"
    _build_handbooks_sqlite(sqlite_path)
    registry = _write_registry(tmp_path, [{
        "id": "imp-test-hb",
        "name": "Import Test Handbooks",
        "description": "renamed tables variant",
        "path": "handbooks.db",
        "schema_type": "handbooks",
        "business_critical": False,
    }])

    proc = _run_importer(registry, migrated_postgres)
    assert proc.returncode == 0, f"importer failed: {proc.stderr}"
    assert "Nodes imported:            2" in proc.stdout
    assert "Edges imported:            1" in proc.stdout

    import repository_pg
    nodes, total = repository_pg.get_nodes("imp-test-hb")
    assert total == 2
    edges, etot = repository_pg.get_edges("imp-test-hb")
    assert etot == 1
    assert edges[0]["from_node"] == "s1"
    assert edges[0]["to_node"] == "s2"


# ════════════════════════════════════════════════════════════════════
# SAG import — audit_log → events with kind='audit'
# ════════════════════════════════════════════════════════════════════


def test_importer_migrates_audit_log_to_events_kind(migrated_postgres, tmp_path):
    """Shortcut #2 gate: rows from SQLite audit_log must land in the
    unified events table with kind='audit', and the read-side
    sag_repository_pg.get_audit_via_events_kind must surface them."""
    sag_db = tmp_path / "sag-source.db"
    conn = sqlite3.connect(str(sag_db))
    conn.executescript("""
        CREATE TABLE audit_log (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          timestamp TEXT NOT NULL,
          agent_id TEXT, action TEXT NOT NULL, target TEXT,
          request_payload TEXT, result TEXT, result_detail TEXT
        );
    """)
    conn.executemany(
        "INSERT INTO audit_log (timestamp, agent_id, action, target, "
        "                       request_payload, result, result_detail) "
        "VALUES (?,?,?,?,?,?,?)",
        [
            ("2026-06-06T12:00:00Z", "claude-legacy", "import_test",
             "node-1", None, "ok", None),
            ("2026-06-06T12:01:00Z", "claude-legacy", "import_test",
             "node-2", None, "ok", None),
        ],
    )
    conn.commit()
    conn.close()

    # Need an empty graphs registry for the SAG-only path.
    registry = _write_registry(tmp_path, [])
    proc = _run_importer(registry, migrated_postgres, sag_source=sag_db)
    assert proc.returncode == 0, f"importer failed: {proc.stderr}"
    assert "Audit (→ events kind):     2" in proc.stdout

    import sag_repository_pg
    rows = sag_repository_pg.get_audit_via_events_kind(action="import_test")
    assert len(rows) >= 2
    actions = {r["target"] for r in rows if r["action"] == "import_test"}
    assert {"node-1", "node-2"}.issubset(actions)
