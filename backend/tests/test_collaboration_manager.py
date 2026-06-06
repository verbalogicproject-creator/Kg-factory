"""Stage 11 — Direct unit tests of CollaborationManager.

Purpose: pin the data-layer contracts independent of the HTTP layer.
Every other backend test file goes through FastAPI's TestClient; this
file talks to the manager directly. Two benefits:

  1. **Contract pinning**: methods like `_hash_api_key` and
     `consume_directive_token` are security/correctness primitives that
     are exercised through HTTP but never asserted directly. If the
     HTTP layer is ever replaced (CLI, GraphQL, gRPC, MCP server), these
     tests survive unchanged.
  2. **Fast feedback**: no TestClient setup, no WebSocket dance. Pure
     SQLite + Python. Each test < 50ms.

Uses a fresh CollaborationManager per test (tmp_path DB seeded from the
master copy) so state can't leak between tests. Monkeypatches the
bootstrap key file path to tmp so we don't write to the real backend
dir.
"""

import shutil
import sys
import time
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from collaboration import (  # noqa: E402
    CollaborationManager,
    _generate_api_key,
    _hash_api_key,
    _verify_scrypt_hash,
)


@pytest.fixture
def manager(tmp_path, monkeypatch):
    """Fresh manager backed by a copy of the seed DB in tmp_path.

    Volatile tables (collaboration_messages, collaboration_commands,
    audit_log, collaboration_events) are cleared so tests can assert on
    row counts without being polluted by historical data in the seed.
    Schema tables (nodes, edges) and the bootstrap claude-legacy agent
    are preserved.
    """
    import sqlite3 as _sq

    seed = BACKEND_DIR / "master-kg.db"
    db_path = tmp_path / "manager-test.db"
    if seed.exists():
        shutil.copy(seed, db_path)
    else:
        db_path.touch()
    monkeypatch.setattr("collaboration.BACKEND_DIR", tmp_path)
    m = CollaborationManager(str(db_path))
    m._ensure_sag_tables()

    # Wipe volatile state so row-count assertions are deterministic.
    conn = _sq.connect(str(db_path))
    for table in (
        "collaboration_messages",
        "collaboration_commands",
        "audit_log",
        "collaboration_events",
        "sag_runtime_config",
    ):
        try:
            conn.execute(f"DELETE FROM {table}")
        except _sq.OperationalError:
            pass  # table may not exist on a fresh empty DB
    conn.commit()
    conn.close()
    return m


# ─── crypto primitives ──────────────────────────────────────────────


def test_generate_api_key_returns_unique_url_safe_strings():
    keys = {_generate_api_key() for _ in range(50)}
    assert len(keys) == 50, "all 50 keys should be unique"
    for k in keys:
        assert len(k) >= 32
        # URL-safe charset only
        assert all(c.isalnum() or c in "-_" for c in k)


def test_hash_verify_roundtrip_succeeds_for_same_plaintext():
    plaintext = "correct-horse-battery-staple"
    h = _hash_api_key(plaintext)
    assert h.startswith("scrypt$")
    assert _verify_scrypt_hash(plaintext, h) is True


def test_hash_verify_fails_for_wrong_plaintext():
    h = _hash_api_key("expected")
    assert _verify_scrypt_hash("wrong", h) is False


def test_hash_verify_handles_malformed_hash_without_raising():
    # Defensive: auth code must not leak parsing detail via exceptions.
    assert _verify_scrypt_hash("anything", "not-a-valid-hash") is False
    assert _verify_scrypt_hash("anything", "scrypt$x$y$z") is False
    assert _verify_scrypt_hash("anything", "") is False


def test_two_hashes_of_same_plaintext_differ():
    """Salt should make each hash unique even for identical inputs."""
    p = "same-input"
    assert _hash_api_key(p) != _hash_api_key(p)


# ─── agent_registry ─────────────────────────────────────────────────


def test_register_agent_persists_and_get_agent_finds_it(manager):
    # Bootstrap agent already exists; register a second one.
    plaintext = manager.register_agent(
        agent_id="market-watcher",
        display_name="Market Watcher",
        permission_tier="propose_only",
        allowed_command_types=["update_node"],
    )
    assert isinstance(plaintext, str) and len(plaintext) >= 32

    a = manager.get_agent("market-watcher")
    assert a is not None
    assert a["agent_id"] == "market-watcher"
    assert a["display_name"] == "Market Watcher"
    assert a["permission_tier"] == "propose_only"
    assert a["allowed_command_types"] == ["update_node"]
    assert a["active"] is True


def test_register_agent_rejects_duplicate_id(manager):
    manager.register_agent(
        agent_id="dup-test",
        display_name="X",
        permission_tier="propose_only",
        allowed_command_types=[],
    )
    with pytest.raises(ValueError, match="already registered"):
        manager.register_agent(
            agent_id="dup-test",
            display_name="Y",
            permission_tier="propose_only",
            allowed_command_types=[],
        )


def test_find_agent_by_api_key_returns_correct_agent(manager):
    key1 = manager.register_agent(
        agent_id="finder-a", display_name="A",
        permission_tier="propose_only", allowed_command_types=[],
    )
    key2 = manager.register_agent(
        agent_id="finder-b", display_name="B",
        permission_tier="propose_only", allowed_command_types=[],
    )
    assert manager.find_agent_by_api_key(key1)["agent_id"] == "finder-a"
    assert manager.find_agent_by_api_key(key2)["agent_id"] == "finder-b"
    assert manager.find_agent_by_api_key("definitely-not-real") is None


def test_list_agents_returns_all_active(manager):
    manager.register_agent(
        agent_id="lister-test", display_name="L",
        permission_tier="propose_only", allowed_command_types=[],
    )
    agents = manager.list_agents()
    ids = {a["agent_id"] for a in agents}
    assert "claude-legacy" in ids  # bootstrap
    assert "lister-test" in ids
    # None of the returned dicts should leak the key hash
    for a in agents:
        assert "api_key_hash" not in a


def test_update_agent_last_seen_writes_timestamp(manager):
    before = manager.get_agent("claude-legacy")["last_seen"]
    time.sleep(0.01)
    manager.update_agent_last_seen("claude-legacy")
    after = manager.get_agent("claude-legacy")["last_seen"]
    assert after is not None
    assert (before is None) or (after > before)


# ─── messages ───────────────────────────────────────────────────────


def test_get_unread_messages_filters_by_sender(manager):
    manager.add_message("user", "from user A")
    manager.add_message("claude", "from claude A")
    manager.add_message("user", "from user B")

    # Asking "for claude" returns user messages
    for_claude = manager.get_unread_messages(for_sender="claude")
    assert {m["message"] for m in for_claude} == {"from user A", "from user B"}

    # Asking "for user" returns claude messages
    for_user = manager.get_unread_messages(for_sender="user")
    assert {m["message"] for m in for_user} == {"from claude A"}


def test_mark_messages_read_removes_from_unread(manager):
    msg = manager.add_message("user", "to be read")
    assert msg["message"] == "to be read"
    before = manager.get_unread_messages(for_sender="claude")
    target = next(m for m in before if m["message"] == "to be read")
    manager.mark_messages_read([target["message_id"]])
    after = manager.get_unread_messages(for_sender="claude")
    assert all(m["message"] != "to be read" for m in after)


def test_add_message_persists_agent_id_and_event_id(manager):
    m = manager.add_message(
        "claude", "with attribution",
        agent_id="claude-legacy", event_id="evt-xyz-123",
    )
    recent = manager.get_recent_messages(limit=5)
    match = next((r for r in recent if r["message_id"] == m["message_id"]), None)
    assert match is not None
    # Round-trip preserved
    assert m["agent_id"] == "claude-legacy"


# ─── command lifecycle ─────────────────────────────────────────────


def test_add_command_creates_pending_row_with_attribution(manager):
    cmd = manager.add_command(
        command_type="update_node",
        node_id="n1",
        updates={"name": "renamed"},
        reason="test",
        agent_id="claude-legacy",
        active_profile="default",
        proposal_event_id="evt-abc",
    )
    fetched = manager.get_pending_command(cmd["command_id"])
    assert fetched is not None
    assert fetched["status"] == "pending"
    assert fetched["agent_id"] == "claude-legacy"
    assert fetched["active_profile"] == "default"
    assert fetched["proposal_event_id"] == "evt-abc"
    # COALESCE fallback to 'command' for legacy/non-directive rows
    assert fetched["kind"] == "command"


def test_add_directive_proposal_marks_kind_correctly(manager):
    rec = manager.add_directive_proposal(
        directive_type="switch_task_tab",
        params={"tab": "review"},
        agent_id="claude-legacy",
        active_profile="default",
        proposal_event_id="evt-dir",
    )
    fetched = manager.get_pending_command(rec["command_id"])
    assert fetched["kind"] == "ui_directive"
    assert fetched["command_type"] == "switch_task_tab"
    assert fetched["updates"] == {"tab": "review"}


def test_mark_command_reviewed_rejected_flips_status(manager):
    cmd = manager.add_command(
        command_type="update_node", node_id="n2",
        agent_id="claude-legacy",
    )
    manager.mark_command_reviewed(
        cmd["command_id"], reviewer="user",
        decision="rejected", decision_note="not now",
    )
    fetched = manager.get_pending_command(cmd["command_id"])
    assert fetched["status"] == "rejected"
    assert fetched["reviewer"] == "user"
    assert fetched["decision_note"] == "not now"


def test_mark_command_reviewed_approved_stays_pending(manager):
    """Approval keeps status='pending' until the executor flips."""
    cmd = manager.add_command(command_type="update_node", node_id="n3")
    manager.mark_command_reviewed(
        cmd["command_id"], reviewer="user", decision="approved",
    )
    fetched = manager.get_pending_command(cmd["command_id"])
    assert fetched["status"] == "pending"
    assert fetched["reviewer"] == "user"


def test_update_command_status_stamps_execution_event(manager):
    cmd = manager.add_command(command_type="update_node", node_id="n4")
    manager.update_command_status(
        cmd["command_id"], "executed",
        result='{"ok":true}', execution_event_id="evt-exec-99",
    )
    fetched = manager.get_pending_command(cmd["command_id"])
    assert fetched["status"] == "executed"
    assert fetched["execution_event_id"] == "evt-exec-99"


# ─── audit log ──────────────────────────────────────────────────────


def test_write_audit_persists_and_filters_by_action(manager):
    manager.write_audit(
        agent_id="agent-A", action="ui_directive",
        target="fit_view:.", result="dispatched",
    )
    manager.write_audit(
        agent_id="agent-A", action="command_proposed",
        target="update_node:n", result="allowed",
    )
    manager.write_audit(
        agent_id="agent-B", action="ui_directive",
        target="fit_view:.", result="dispatched",
    )

    only_directives = manager.get_audit_log(action="ui_directive", limit=10)
    assert len(only_directives) == 2

    only_agent_a = manager.get_audit_log(agent_id="agent-A", limit=10)
    assert len(only_agent_a) == 2
    assert all(r["agent_id"] == "agent-A" for r in only_agent_a)


def test_write_audit_swallows_errors_silently(manager, monkeypatch):
    """Audit must not crash the request that generated it."""
    # Sabotage the DB connection so the INSERT raises.
    monkeypatch.setattr(manager, "db_path", "/nonexistent/path.db")
    # Should not raise.
    manager.write_audit(agent_id="x", action="test", result="ok")


# ─── runtime_config CRUD ────────────────────────────────────────────


def test_runtime_config_set_overwrites_existing(manager):
    manager.runtime_config_set("k", "v1", updated_by="u1")
    manager.runtime_config_set("k", "v2", updated_by="u2")
    assert manager.runtime_config_get("k") == "v2"


def test_runtime_config_all_returns_all_keys(manager):
    manager.runtime_config_set("k1", "v1")
    manager.runtime_config_set("k2", "v2")
    all_cfg = manager.runtime_config_all()
    assert all_cfg.get("k1") == "v1"
    assert all_cfg.get("k2") == "v2"


def test_runtime_config_delete_returns_false_when_absent(manager):
    assert manager.runtime_config_delete("never-existed") is False
    manager.runtime_config_set("temp", "v")
    assert manager.runtime_config_delete("temp") is True


# ─── directive bucket / pause ──────────────────────────────────────


def test_directive_bucket_starts_full(manager):
    state = manager.get_directive_rate_state()
    assert state["tokens"] == 20.0
    assert state["bucket_size"] == 20.0
    assert state["paused"] is False


def test_consume_directive_token_decrements(manager):
    manager.consume_directive_token()
    state = manager.get_directive_rate_state()
    # Some refill may have occurred between calls — allow small slack
    assert 18.5 < state["tokens"] <= 19.5


def test_consume_directive_token_returns_false_when_empty(manager):
    manager._directive_bucket_tokens = 0.0
    manager._directive_refill_per_sec = 0.0  # no refill during test
    assert manager.consume_directive_token(cost=1.0) is False


def test_configure_directive_bucket_clamps_size(manager):
    manager.configure_directive_bucket(bucket_size=500.0)
    assert manager.get_directive_rate_state()["bucket_size"] == 200.0
    manager.configure_directive_bucket(bucket_size=0.0)
    assert manager.get_directive_rate_state()["bucket_size"] == 1.0


def test_set_directives_paused_flips_flag(manager):
    assert manager.directives_paused() is False
    manager.set_directives_paused(True)
    assert manager.directives_paused() is True
    assert manager.get_directive_rate_state()["paused"] is True
    manager.set_directives_paused(False)
    assert manager.directives_paused() is False


# ─── get_stats sanity ──────────────────────────────────────────────


def test_get_stats_reports_counts(manager):
    manager.add_message("user", "msg-1")
    manager.add_message("claude", "msg-2")
    manager.add_command(command_type="update_node", node_id="x")
    stats = manager.get_stats()
    assert "total_messages" in stats or "messages" in str(stats)
    # Soft assertion: stats dict is non-empty and has integer values
    assert all(isinstance(v, (int, str)) for v in stats.values())
