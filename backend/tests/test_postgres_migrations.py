"""Pytest gate for Commit 3 — 0001_baseline.py must materialize the
exact schema declared in docs/plans/sqlite-schema-inventory.md.

If this test fails, the migration is wrong — Commit 6's dual-read
router cannot rely on the Postgres surface, and Commit 14's
stabilization gate is invalid.

These tests run against the session-scoped `tmp_postgres` fixture
(skipped if PG is not up); they apply Alembic via subprocess so they
exercise the same code path operators run in production.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"


# Tables the baseline MUST create. Order is the order the schema
# inventory presents them (Part 1 graph, Part 2 SAG, Part 3 unified
# events) — readability matters here because diffs are auditable.
GRAPH_TABLES = (
    "graphs",
    "nodes",
    "edges",
    "embeddings",
    "sources",
    "chunks",
    "architecture_docs",
    "proposals",
    "proposal_patches",
    "positions",
    "selections",
    "workflows",
    "imports",
    "query_cache",
)
SAG_TABLES = (
    "collaboration_context",
    "collaboration_messages",
    "collaboration_commands",
    "collaboration_events",
    "agent_registry",
    "sag_runtime_config",
)
UNIFIED_TABLES = ("events",)
ALL_BASELINE_TABLES = GRAPH_TABLES + SAG_TABLES + UNIFIED_TABLES


@pytest.fixture(scope="module")
def migrated_postgres(tmp_postgres):
    """Apply 0001_baseline against the tmp_postgres test DB via the
    real `alembic upgrade head` subprocess (not an in-process import).
    Returns the connection URL post-migration.
    """
    env = dict(os.environ)
    env["DATABASE_URL"] = tmp_postgres
    result = subprocess.run(
        ["python3", "-m", "alembic", "-c", str(ALEMBIC_INI), "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, (
        f"alembic upgrade head failed:\nSTDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )
    return tmp_postgres


def test_baseline_creates_all_tables(migrated_postgres):
    """All 21 schema tables (+ alembic_version) must exist after upgrade."""
    import psycopg

    conn = psycopg.connect(migrated_postgres)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public';"
            )
            present = {row[0] for row in cur.fetchall()}
    finally:
        conn.close()

    missing = set(ALL_BASELINE_TABLES) - present
    assert not missing, f"baseline migration missed tables: {missing}"
    assert "alembic_version" in present, "alembic_version bookkeeping table missing"


def test_baseline_creates_hnsw_index_on_embeddings(migrated_postgres):
    """HNSW (not ivfflat) on embeddings.vector — Shortcut #1 from the
    council plan. m=16, ef_construction=64."""
    import psycopg

    conn = psycopg.connect(migrated_postgres)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT indexdef FROM pg_indexes "
                "WHERE tablename = 'embeddings' "
                "  AND indexname = 'ix_embeddings_vector_hnsw';"
            )
            row = cur.fetchone()
    finally:
        conn.close()

    assert row is not None, "HNSW index ix_embeddings_vector_hnsw not created"
    indexdef = row[0]
    assert "USING hnsw" in indexdef, f"index is not HNSW: {indexdef}"
    assert "vector_cosine_ops" in indexdef, f"missing cosine ops: {indexdef}"
    assert "m='16'" in indexdef, f"HNSW m parameter not 16: {indexdef}"
    assert "ef_construction='64'" in indexdef, (
        f"HNSW ef_construction parameter not 64: {indexdef}"
    )


def test_edges_from_and_to_node_are_not_null(migrated_postgres):
    """NOT NULL on edges.from_node / edges.to_node — closes Red Team #5
    (handbooks importer would otherwise silently load NULL rows)."""
    import psycopg

    conn = psycopg.connect(migrated_postgres)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT column_name, is_nullable "
                "FROM information_schema.columns "
                "WHERE table_name = 'edges' "
                "  AND column_name IN ('from_node','to_node');"
            )
            cols = dict(cur.fetchall())
    finally:
        conn.close()

    assert cols.get("from_node") == "NO", (
        f"edges.from_node must be NOT NULL, got is_nullable={cols.get('from_node')}"
    )
    assert cols.get("to_node") == "NO", (
        f"edges.to_node must be NOT NULL, got is_nullable={cols.get('to_node')}"
    )


def test_unified_events_table_has_kind_check(migrated_postgres):
    """The events table must restrict `kind` to the 6 declared values
    (Shortcut #2). Adversarial-resolves the audit_log/audit_events bomb."""
    import psycopg

    conn = psycopg.connect(migrated_postgres)
    try:
        with conn.cursor() as cur:
            # pg_constraint.consrc was removed in PG 12+; pg_get_constraintdef
            # is the supported way to read the CHECK predicate.
            cur.execute(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE conname = 'ck_events_kind' AND contype = 'c';"
            )
            row = cur.fetchone()
    finally:
        conn.close()

    assert row is not None, "ck_events_kind CHECK constraint not found"
    src = row[0]
    for kind in (
        "audit", "envelope", "rag_query",
        "directive", "context_update", "read_parity_drift",
    ):
        assert f"'{kind}'" in src, f"events.kind CHECK missing '{kind}': {src}"


def test_collaboration_commands_kind_is_native_not_altered(migrated_postgres):
    """collaboration_commands.kind exists with DEFAULT 'command' from
    table-create time, not ALTER (council plan: "no ALTER")."""
    import psycopg

    conn = psycopg.connect(migrated_postgres)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT column_name, column_default, is_nullable "
                "FROM information_schema.columns "
                "WHERE table_name = 'collaboration_commands' "
                "  AND column_name = 'kind';"
            )
            row = cur.fetchone()
    finally:
        conn.close()

    assert row is not None, "collaboration_commands.kind column missing"
    name, default, nullable = row
    assert "'command'" in (default or ""), (
        f"kind default not 'command', got {default!r}"
    )
    assert nullable == "NO", "kind must be NOT NULL"


def test_vector_extension_loaded(migrated_postgres):
    """pgvector must be CREATE EXTENSION'd inside the baseline."""
    import psycopg

    conn = psycopg.connect(migrated_postgres)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT extversion FROM pg_extension WHERE extname = 'vector';"
            )
            row = cur.fetchone()
    finally:
        conn.close()

    assert row is not None, "vector extension not loaded post-migration"


def test_baseline_can_round_trip_a_vector(migrated_postgres):
    """End-to-end gate: insert a vector embedding, query with the
    HNSW-backed cosine operator, verify ordering."""
    import psycopg
    from pgvector.psycopg import register_vector

    conn = psycopg.connect(migrated_postgres, autocommit=True)
    register_vector(conn)
    try:
        with conn.cursor() as cur:
            # Need a graph row first because embeddings.graph_id FKs into graphs.
            cur.execute(
                "INSERT INTO graphs (slug, display_name, source_schema) "
                "VALUES ('test-baseline','Baseline Smoke','standard') RETURNING id;"
            )
            graph_id = cur.fetchone()[0]
            # Insert a 384-dim vector via array literal of zeros + one 1.
            vec_a = "[" + ",".join(["0"] * 383 + ["1"]) + "]"
            vec_b = "[" + ",".join(["1"] + ["0"] * 383) + "]"
            cur.execute(
                "INSERT INTO embeddings "
                "(graph_id, entity_kind, entity_id, vector, content_hash, model_version) "
                f"VALUES (%s, 'node', 'n1', '{vec_a}'::vector, 'h1', 'minilm-v1'), "
                f"       (%s, 'node', 'n2', '{vec_b}'::vector, 'h2', 'minilm-v1');",
                (graph_id, graph_id),
            )
            # Query nearest neighbour to vec_a (should be n1).
            cur.execute(
                f"SELECT entity_id FROM embeddings "
                f"WHERE graph_id = %s "
                f"ORDER BY vector <=> '{vec_a}'::vector LIMIT 1;",
                (graph_id,),
            )
            nearest = cur.fetchone()[0]
    finally:
        conn.close()

    assert nearest == "n1", f"expected nearest neighbour n1, got {nearest!r}"
