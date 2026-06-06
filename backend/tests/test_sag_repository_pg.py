"""Shape tests for backend/sag_repository_pg.py — Commit 5 verify gate.

Each test seeds the relevant SAG table directly via psycopg, then
exercises the read function and asserts the documented shape contract.
"""

from __future__ import annotations

import json
from typing import Any

import pytest


@pytest.fixture
def sag_seeded(migrated_postgres):
    """Wipe + reseed all SAG tables in the migrated DB.

    Idempotent across test ordering: every test in this file starts
    from the same known state. We delete first because session-scoped
    migrated_postgres persists rows across tests within the same file.
    """
    import psycopg
    conn = psycopg.connect(migrated_postgres, autocommit=True)
    with conn.cursor() as cur:
        # Wipe SAG tables (insertion-order-safe — events references no FKs).
        for tbl in (
            "events", "sag_runtime_config", "agent_registry",
            "collaboration_commands", "collaboration_messages",
            "collaboration_events", "collaboration_context",
        ):
            cur.execute(f"DELETE FROM {tbl};")

        # events: 3 audit rows, 2 envelope rows
        for i, action in enumerate(("login", "command_executed", "logout")):
            cur.execute(
                "INSERT INTO events (kind, sequence, agent_id, payload) "
                "VALUES ('audit', %s, %s, %s::jsonb);",
                (i + 1, "claude-legacy",
                 json.dumps({
                     "action": action,
                     "target": "node-x" if i == 1 else None,
                     "request_payload": None,
                     "result": "ok",
                     "result_detail": None,
                 })),
            )
        for i in range(2):
            cur.execute(
                "INSERT INTO events (kind, sequence, agent_id, payload) "
                "VALUES ('envelope', %s, NULL, %s::jsonb);",
                (i + 10, json.dumps({"event_type": "snapshot_sync"})),
            )

        # collaboration_events: 5 rows, sequence 1..5
        for i in range(5):
            cur.execute(
                "INSERT INTO collaboration_events "
                "(event_id, event_type, sequence, schema_version, "
                " session_id, payload) "
                "VALUES (%s, %s, %s, '1.0', 'sess-1', %s::jsonb);",
                (f"ev-{i+1}",
                 "ui_directive" if i % 2 == 0 else "snapshot",
                 i + 1,
                 json.dumps({"i": i})),
            )

        # collaboration_commands: 2 pending, 1 executed
        cur.execute(
            "INSERT INTO collaboration_commands "
            "(command_type, status, agent_id, kind) "
            "VALUES "
            "  ('update_node', 'pending', 'claude-legacy', 'command'),"
            "  ('create_edge', 'pending', 'claude-legacy', 'directive'),"
            "  ('delete_node', 'executed', 'claude-legacy', 'command');"
        )

        # agent_registry: 2 active, 1 inactive
        cur.execute(
            "INSERT INTO agent_registry "
            "(agent_id, display_name, api_key_hash, permission_tier, "
            " active) VALUES "
            "  ('claude-legacy', 'Claude Legacy', 'hash-1', 'propose_only', true),"
            "  ('claude-admin',  'Claude Admin',  'hash-2', 'admin', true),"
            "  ('retired-bot',   'Retired Bot',   'hash-3', 'admin', false);"
        )

        # sag_runtime_config: 2 keys
        cur.execute(
            "INSERT INTO sag_runtime_config (key, value, updated_at) "
            "VALUES "
            "  ('tier_policy:claude-legacy', 'auto', now()),"
            "  ('directive_bucket_size',     '20.0', now());"
        )
    conn.close()
    return migrated_postgres


# ════════════════════════════════════════════════════════════════════
# get_events
# ════════════════════════════════════════════════════════════════════


def test_get_events_returns_all_when_unfiltered(sag_seeded):
    import sag_repository_pg
    events = sag_repository_pg.get_events()
    assert len(events) == 5


def test_get_events_since_sequence(sag_seeded):
    """The /api/events?since_sequence=N catchup contract: return only
    events with sequence > N, ascending order."""
    import sag_repository_pg
    events = sag_repository_pg.get_events(since_sequence=2)
    seqs = [e["sequence"] for e in events]
    assert seqs == [3, 4, 5]


def test_get_events_filters_by_session(sag_seeded):
    import sag_repository_pg
    events = sag_repository_pg.get_events(session_id="sess-1")
    assert len(events) == 5  # all seeded under sess-1
    assert all(e["session_id"] == "sess-1" for e in events)


def test_get_events_filters_by_event_type(sag_seeded):
    import sag_repository_pg
    ui_only = sag_repository_pg.get_events(event_type="ui_directive")
    assert len(ui_only) == 3  # rows i=0,2,4
    assert all(e["event_type"] == "ui_directive" for e in ui_only)


# ════════════════════════════════════════════════════════════════════
# get_pending_commands
# ════════════════════════════════════════════════════════════════════


def test_get_pending_commands_returns_pending_only(sag_seeded):
    import sag_repository_pg
    pending = sag_repository_pg.get_pending_commands()
    assert len(pending) == 2
    assert all(p["status"] == "pending" for p in pending)


def test_get_pending_commands_filters_by_kind(sag_seeded):
    import sag_repository_pg
    directives = sag_repository_pg.get_pending_commands(kind="directive")
    assert len(directives) == 1
    assert directives[0]["kind"] == "directive"


# ════════════════════════════════════════════════════════════════════
# get_audit_via_events_kind (Shortcut #2 reconstruction)
# ════════════════════════════════════════════════════════════════════


def test_get_audit_via_events_kind_returns_audit_only(sag_seeded):
    """Despite reading from the unified `events` table, only audit
    kind should come back — envelope rows must not leak through."""
    import sag_repository_pg
    rows = sag_repository_pg.get_audit_via_events_kind()
    assert len(rows) == 3  # only the 3 audit-kind events
    # Shape check: legacy audit_log column set, not events.payload JSONB
    for row in rows:
        assert "action" in row
        assert "target" in row
        assert "agent_id" in row
        # The raw `kind` column is NOT in the projection — caller sees
        # the reconstructed audit_log shape, not the underlying table.
        assert "kind" not in row


def test_get_audit_via_events_kind_filters_by_action(sag_seeded):
    """payload->>'action' filter — Shortcut #2's JSONB indexing."""
    import sag_repository_pg
    rows = sag_repository_pg.get_audit_via_events_kind(action="command_executed")
    assert len(rows) == 1
    assert rows[0]["target"] == "node-x"


def test_get_audit_via_events_kind_filters_by_agent(sag_seeded):
    import sag_repository_pg
    rows = sag_repository_pg.get_audit_via_events_kind(agent_id="claude-legacy")
    assert all(r["agent_id"] == "claude-legacy" for r in rows)


# ════════════════════════════════════════════════════════════════════
# get_runtime_config
# ════════════════════════════════════════════════════════════════════


def test_get_runtime_config_all_keys(sag_seeded):
    import sag_repository_pg
    cfg = sag_repository_pg.get_runtime_config()
    assert cfg["tier_policy:claude-legacy"] == "auto"
    assert cfg["directive_bucket_size"] == "20.0"
    assert len(cfg) == 2


def test_get_runtime_config_single_key(sag_seeded):
    import sag_repository_pg
    cfg = sag_repository_pg.get_runtime_config(key="directive_bucket_size")
    assert cfg == {"directive_bucket_size": "20.0"}


def test_get_runtime_config_missing_key_returns_empty(sag_seeded):
    import sag_repository_pg
    cfg = sag_repository_pg.get_runtime_config(key="no-such-key")
    assert cfg == {}


# ════════════════════════════════════════════════════════════════════
# get_agents
# ════════════════════════════════════════════════════════════════════


def test_get_agents_active_only_default(sag_seeded):
    import sag_repository_pg
    agents = sag_repository_pg.get_agents()
    assert len(agents) == 2  # retired-bot is active=false
    assert all(a["active"] for a in agents)


def test_get_agents_includes_inactive_when_asked(sag_seeded):
    import sag_repository_pg
    all_agents = sag_repository_pg.get_agents(active_only=False)
    assert len(all_agents) == 3


def test_get_agents_omits_api_key_hash(sag_seeded):
    """Even though api_key_hash is in the column list at the DB layer,
    get_agents() must NOT project it — defense-in-depth against a
    leaked hash."""
    import sag_repository_pg
    agents = sag_repository_pg.get_agents()
    for a in agents:
        assert "api_key_hash" not in a, (
            "get_agents leaked api_key_hash — admin-only column"
        )
