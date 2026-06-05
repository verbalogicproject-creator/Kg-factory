"""Stage 1 migration tests: SAG schema is created idempotently, the
legacy bootstrap agent is registered exactly once, and the plaintext
bootstrap key file is written to the expected location.

These tests build their own CollaborationManager against an isolated
temp DB rather than reusing the session-scoped `client` fixture from
conftest.py, because the session fixture has already migrated through
the FastAPI startup hook by the time tests run — we want to assert
behavior at a fresh DB.
"""

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from collaboration import (  # noqa: E402
    BOOTSTRAP_AGENT_ID,
    BOOTSTRAP_AGENT_TIER,
    BOOTSTRAP_ALLOWED_COMMAND_TYPES,
    BOOTSTRAP_KEY_FILENAME,
    CollaborationManager,
)


SAG_NEW_TABLES = ("collaboration_events", "agent_registry", "audit_log")
MESSAGES_NEW_COLUMNS = ("agent_id", "event_id")
CONTEXT_NEW_COLUMNS = (
    "active_db",
    "schema_type",
    "viewport_bounds",
    "search_state",
    "undo_redo_history",
    "panel_state",
    "session_id",
    "active_profile",
)


@pytest.fixture
def fresh_manager(tmp_path, monkeypatch):
    """A CollaborationManager pointed at a fresh seeded DB, with the
    bootstrap key file redirected into tmp_path so the test does not
    write to the backend dir.

    The seed may carry a `claude-legacy` row in agent_registry if a real
    backend session ran against master-kg.db; we wipe it here so the
    bootstrap path actually fires under test.
    """
    seed = BACKEND_DIR / "master-kg.db"
    db_path = tmp_path / "migration-test.db"
    if seed.exists():
        shutil.copy(seed, db_path)
    else:
        db_path.touch()

    # Wipe any pre-existing bootstrap state from the seed copy.
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='agent_registry'"
    )
    if cur.fetchone():
        cur.execute("DELETE FROM agent_registry")
        conn.commit()
    conn.close()

    # Redirect the bootstrap key file into tmp_path
    monkeypatch.setattr("collaboration.BACKEND_DIR", tmp_path)

    return CollaborationManager(str(db_path))


def _table_names(db_path: Path) -> set[str]:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    names = {row[0] for row in cursor.fetchall()}
    conn.close()
    return names


def _column_names(db_path: Path, table: str) -> set[str]:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(f"PRAGMA table_info({table})")
    cols = {row[1] for row in cursor.fetchall()}
    conn.close()
    return cols


def test_migration_creates_sag_tables(fresh_manager):
    fresh_manager._ensure_sag_tables()
    tables = _table_names(Path(fresh_manager.db_path))
    for expected in SAG_NEW_TABLES:
        assert expected in tables, f"missing table: {expected}"


def test_migration_adds_columns_to_messages(fresh_manager):
    fresh_manager._ensure_sag_tables()
    cols = _column_names(Path(fresh_manager.db_path), "collaboration_messages")
    for expected in MESSAGES_NEW_COLUMNS:
        assert expected in cols, f"missing column on messages: {expected}"


def test_migration_adds_columns_to_context(fresh_manager):
    fresh_manager._ensure_sag_tables()
    cols = _column_names(Path(fresh_manager.db_path), "collaboration_context")
    for expected in CONTEXT_NEW_COLUMNS:
        assert expected in cols, f"missing column on context: {expected}"


def test_migration_is_idempotent(fresh_manager):
    """Running _ensure_sag_tables twice must not raise and must not
    create a second bootstrap agent."""
    fresh_manager._ensure_sag_tables()
    fresh_manager._ensure_sag_tables()  # second call is the assertion
    conn = sqlite3.connect(fresh_manager.db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM agent_registry")
    count = cursor.fetchone()[0]
    conn.close()
    assert count == 1, f"expected 1 agent after idempotent run, got {count}"


def test_bootstrap_agent_inserted(fresh_manager):
    fresh_manager._ensure_sag_tables()
    conn = sqlite3.connect(fresh_manager.db_path)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT agent_id, permission_tier, allowed_command_types, active "
        "FROM agent_registry WHERE agent_id = ?",
        (BOOTSTRAP_AGENT_ID,),
    )
    row = cursor.fetchone()
    conn.close()
    assert row is not None, "bootstrap agent not inserted"
    assert row[0] == BOOTSTRAP_AGENT_ID
    assert row[1] == BOOTSTRAP_AGENT_TIER
    assert set(json.loads(row[2])) == set(BOOTSTRAP_ALLOWED_COMMAND_TYPES)
    assert row[3] == 1


def test_bootstrap_key_file_written(fresh_manager, tmp_path):
    fresh_manager._ensure_sag_tables()
    key_path = tmp_path / BOOTSTRAP_KEY_FILENAME
    assert key_path.exists(), f"bootstrap key file not created at {key_path}"
    contents = key_path.read_text(encoding="utf-8").strip()
    assert len(contents) >= 32, "bootstrap key looks too short"


def test_indexes_present(fresh_manager):
    """Indexes are part of the migration contract — Stage 4 queries
    events by sequence range and Stage 8 queries audit by agent_id."""
    fresh_manager._ensure_sag_tables()
    conn = sqlite3.connect(fresh_manager.db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='index'")
    indexes = {row[0] for row in cursor.fetchall()}
    conn.close()
    for expected in (
        "idx_events_sequence",
        "idx_events_session_seq",
        "idx_events_type",
        "idx_audit_agent",
        "idx_audit_timestamp",
    ):
        assert expected in indexes, f"missing index: {expected}"
