"""Stage 3 tests: scrypt hashing, agent registry, X-Agent-Key dependency,
and the admin_register_agent CLI."""

import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

import collaboration  # noqa: E402
from collaboration import (  # noqa: E402
    BOOTSTRAP_AGENT_ID,
    SAG_PERMISSION_TIERS,
    CollaborationManager,
    _hash_api_key,
    _verify_scrypt_hash,
)


# ---------------- hash helpers ----------------


def test_hash_then_verify_roundtrip():
    key = "swordfish-totally-secure-1234"
    encoded = _hash_api_key(key)
    assert encoded.startswith("scrypt$")
    assert _verify_scrypt_hash(key, encoded) is True


def test_verify_wrong_plaintext_fails():
    encoded = _hash_api_key("the-correct-one")
    assert _verify_scrypt_hash("the-wrong-one", encoded) is False


def test_verify_malformed_hash_returns_false_not_raise():
    assert _verify_scrypt_hash("anything", "not-a-real-hash") is False
    assert _verify_scrypt_hash("anything", "scrypt$nope$nope$nope$nope$nope") is False
    assert _verify_scrypt_hash("anything", "") is False


# ---------------- CollaborationManager registry methods ----------------


@pytest.fixture
def fresh_manager(tmp_path, monkeypatch):
    seed = BACKEND_DIR / "master-kg.db"
    db_path = tmp_path / "auth-test.db"
    if seed.exists():
        shutil.copy(seed, db_path)
    else:
        db_path.touch()
    monkeypatch.setattr("collaboration.BACKEND_DIR", tmp_path)
    manager = CollaborationManager(str(db_path))
    manager._ensure_sag_tables()
    return manager


def test_register_agent_returns_key_and_persists(fresh_manager):
    key = fresh_manager.register_agent(
        agent_id="test-agent",
        display_name="Test Agent",
        permission_tier="propose_only",
        allowed_command_types=["add_node"],
    )
    assert isinstance(key, str)
    assert len(key) >= 32
    record = fresh_manager.get_agent("test-agent")
    assert record is not None
    assert record["display_name"] == "Test Agent"
    assert record["permission_tier"] == "propose_only"
    assert record["allowed_command_types"] == ["add_node"]
    assert record["active"] is True


def test_register_agent_rejects_duplicate(fresh_manager):
    fresh_manager.register_agent(
        agent_id="dup", display_name="Dup", permission_tier="read_only",
        allowed_command_types=[],
    )
    with pytest.raises(ValueError):
        fresh_manager.register_agent(
            agent_id="dup", display_name="Dup 2",
            permission_tier="read_only", allowed_command_types=[],
        )


def test_register_agent_rejects_invalid_tier(fresh_manager):
    with pytest.raises(ValueError):
        fresh_manager.register_agent(
            agent_id="bad-tier", display_name="X",
            permission_tier="god_mode", allowed_command_types=[],
        )


def test_find_agent_by_api_key_matches(fresh_manager):
    key = fresh_manager.register_agent(
        agent_id="finder",
        display_name="Finder",
        permission_tier="suggest_only",
        allowed_command_types=[],
    )
    record = fresh_manager.find_agent_by_api_key(key)
    assert record is not None
    assert record["agent_id"] == "finder"
    assert record["permission_tier"] == "suggest_only"


def test_find_agent_by_api_key_misses(fresh_manager):
    fresh_manager.register_agent(
        agent_id="x", display_name="x", permission_tier="read_only",
        allowed_command_types=[],
    )
    assert fresh_manager.find_agent_by_api_key("wrong-key") is None
    assert fresh_manager.find_agent_by_api_key("") is None
    assert fresh_manager.find_agent_by_api_key(None) is None  # type: ignore[arg-type]


def test_update_agent_last_seen(fresh_manager):
    fresh_manager.register_agent(
        agent_id="seer", display_name="Seer", permission_tier="read_only",
        allowed_command_types=[],
    )
    before = fresh_manager.get_agent("seer")["last_seen"]
    assert before is None
    fresh_manager.update_agent_last_seen("seer")
    after = fresh_manager.get_agent("seer")["last_seen"]
    assert after is not None and len(after) > 0


# ---------------- HTTP dependency ----------------


def test_unread_requires_agent_header(client):
    resp = client.get("/api/messages/unread")
    assert resp.status_code == 401
    assert "X-Agent-Key" in resp.json()["detail"]


def test_unread_rejects_wrong_key(client):
    resp = client.get(
        "/api/messages/unread", headers={"X-Agent-Key": "totally-wrong"}
    )
    assert resp.status_code == 401


def test_unread_accepts_bootstrap_key(client, agent_headers):
    resp = client.get("/api/messages/unread", headers=agent_headers)
    assert resp.status_code == 200


def test_mark_read_requires_agent_header(client):
    resp = client.post("/api/messages/read", json={"message_ids": []})
    assert resp.status_code == 401


def test_mark_read_accepts_bootstrap_key(client, agent_headers):
    resp = client.post(
        "/api/messages/read", json={"message_ids": []}, headers=agent_headers
    )
    assert resp.status_code == 200


def test_bootstrap_agent_is_registered_and_resolvable(client, bootstrap_key):
    # The startup hook ran when `client` was first created. Pull the
    # CollaborationManager off app.state to check directly.
    collab = client.app.state.collab
    record = collab.find_agent_by_api_key(bootstrap_key)
    assert record is not None
    assert record["agent_id"] == BOOTSTRAP_AGENT_ID


# ---------------- admin CLI ----------------


def test_admin_cli_registers_and_prints_key(tmp_path, monkeypatch, capsys):
    from admin_register_agent import main

    seed = BACKEND_DIR / "master-kg.db"
    db_path = tmp_path / "cli-test.db"
    if seed.exists():
        shutil.copy(seed, db_path)
    else:
        db_path.touch()
    monkeypatch.setattr("collaboration.BACKEND_DIR", tmp_path)

    exit_code = main(
        [
            "--name", "Test CLI Agent",
            "--tier", "propose_only",
            "--commands", "add_node,add_edge",
            "--db-path", str(db_path),
        ]
    )
    assert exit_code == 0
    out = capsys.readouterr().out
    assert "Registered agent: test-cli-agent" in out
    # The key line is the last non-empty line of the output block.
    lines = [ln for ln in out.splitlines() if ln.strip()]
    printed_key = lines[-1].strip()
    assert len(printed_key) >= 32

    # And it actually works for auth lookup
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT agent_id, permission_tier FROM agent_registry "
        "WHERE agent_id = ?", ("test-cli-agent",),
    )
    row = cursor.fetchone()
    conn.close()
    assert row is not None
    assert row == ("test-cli-agent", "propose_only")


def test_admin_cli_rejects_invalid_tier():
    from admin_register_agent import main

    with pytest.raises(SystemExit):
        main(["--name", "x", "--tier", "god_mode", "--commands", ""])
