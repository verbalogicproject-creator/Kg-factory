"""Stage 4 tests: event envelope at the broadcast seam.

Three layers under test:
  1. CollaborationManager._emit_event / get_events_since at the unit level
     (sequence allocation, envelope shape, pagination).
  2. The 4 SAG-owned HTTP handlers broadcast BOTH the legacy bare-dict
     frame AND the envelope frame on the same WebSocket connection.
  3. GET /api/events is auth-gated (Stage 3 floor) and returns envelopes
     in catch-up order.
"""

import shutil
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from collaboration import (  # noqa: E402
    SAG_SCHEMA_VERSION,
    SAG_SESSION_ID,
    CollaborationManager,
)


# ─── _emit_event unit tests ──────────────────────────────────────────


@pytest.fixture
def fresh_manager(tmp_path, monkeypatch):
    seed = BACKEND_DIR / "master-kg.db"
    db_path = tmp_path / "envelope-test.db"
    if seed.exists():
        shutil.copy(seed, db_path)
    else:
        db_path.touch()
    monkeypatch.setattr("collaboration.BACKEND_DIR", tmp_path)
    manager = CollaborationManager(str(db_path))
    manager._ensure_sag_tables()
    return manager


def test_emit_event_returns_well_formed_envelope(fresh_manager):
    env = fresh_manager._emit_event(
        "context_updated", {"context": {"active_node": "x"}}
    )
    for field in (
        "event_id",
        "event_type",
        "sequence",
        "schema_version",
        "session_id",
        "timestamp",
        "active_profile",
        "payload",
    ):
        assert field in env, f"envelope missing {field}"
    assert env["event_type"] == "context_updated"
    assert env["schema_version"] == SAG_SCHEMA_VERSION
    assert env["session_id"] == SAG_SESSION_ID
    assert env["payload"] == {"context": {"active_node": "x"}}
    assert env["sequence"] >= 1


def test_emit_event_sequence_is_monotonic(fresh_manager):
    seqs = [
        fresh_manager._emit_event("user_message", {"i": i})["sequence"]
        for i in range(5)
    ]
    assert seqs == sorted(seqs)
    assert len(set(seqs)) == 5, "sequences must be unique"


def test_emit_event_persists_to_collaboration_events(fresh_manager):
    env = fresh_manager._emit_event("user_message", {"hello": "world"})
    fetched = fresh_manager.get_events_since(since_sequence=env["sequence"] - 1)
    assert len(fetched) >= 1
    match = next(e for e in fetched if e["event_id"] == env["event_id"])
    assert match["payload"] == {"hello": "world"}
    assert match["schema_version"] == SAG_SCHEMA_VERSION


def test_get_events_since_pagination(fresh_manager):
    for i in range(10):
        fresh_manager._emit_event("user_message", {"i": i})
    first_two = fresh_manager.get_events_since(since_sequence=0, limit=2)
    assert len(first_two) == 2
    last_seq = first_two[-1]["sequence"]
    next_batch = fresh_manager.get_events_since(since_sequence=last_seq, limit=5)
    assert len(next_batch) == 5
    assert next_batch[0]["sequence"] > last_seq


def test_get_events_since_active_profile_stored(fresh_manager):
    env = fresh_manager._emit_event(
        "context_updated", {"context": {}}, active_profile="schema_focus"
    )
    fetched = fresh_manager.get_events_since(since_sequence=env["sequence"] - 1)
    match = next(e for e in fetched if e["event_id"] == env["event_id"])
    assert match["active_profile"] == "schema_focus"


# ─── HTTP dual-emit tests ────────────────────────────────────────────


def test_post_context_dual_emits_legacy_and_envelope(client):
    """Both a legacy bare-dict frame AND an envelope frame must arrive
    on the WebSocket when /api/context fires."""
    with client.websocket_connect("/ws/collaboration") as ws:
        # The connection initiator gets an immediate "context" snapshot.
        initial = ws.receive_json()
        assert initial["type"] == "context"

        client.post("/api/context", json={"active_node": "envelope-test-A"})

        first = ws.receive_json()
        second = ws.receive_json()
        # Order is enforced inside the handler: legacy first, envelope second.
        assert first.get("type") == "context_updated"
        assert second.get("event_type") == "context_updated"
        assert second["schema_version"] == SAG_SCHEMA_VERSION
        assert second["payload"]["context"]["active_node"] == "envelope-test-A"


def test_post_chat_dual_emits(client):
    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()  # initial context snapshot
        client.post("/api/chat", json={"message": "envelope-test-B"})
        first = ws.receive_json()
        second = ws.receive_json()
        assert first["type"] == "user_message"
        assert second["event_type"] == "user_message"
        assert second["payload"]["message"]["message"] == "envelope-test-B"


def test_post_chat_claude_dual_emits(client):
    """Stage 7 widened: /api/chat/claude now emits FOUR frames per call
    during the dual-event-type transition — the legacy claude_response
    pair (bare-dict + envelope) AND the new agent_response pair. We
    assert both pairs arrived rather than relying on a fixed count.
    """
    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()
        client.post(
            "/api/chat/claude",
            json={"message": "envelope-test-C", "highlight_nodes": ["n1"]},
        )
        frames = [ws.receive_json() for _ in range(4)]

        claude_legacy = [f for f in frames if f.get("type") == "claude_response"]
        claude_env = [f for f in frames if f.get("event_type") == "claude_response"]
        agent_legacy = [f for f in frames if f.get("type") == "agent_response"]
        agent_env = [f for f in frames if f.get("event_type") == "agent_response"]

        assert len(claude_legacy) == 1
        assert len(claude_env) == 1
        assert len(agent_legacy) == 1
        assert len(agent_env) == 1

        assert claude_env[0]["payload"]["message"] == "envelope-test-C"
        assert claude_env[0]["payload"]["highlight_nodes"] == ["n1"]
        assert agent_env[0]["payload"]["message"] == "envelope-test-C"
        assert agent_env[0]["payload"]["agent_id"] == "claude-legacy"


# ─── GET /api/events ─────────────────────────────────────────────────


def test_get_events_requires_agent_key(client):
    resp = client.get("/api/events")
    assert resp.status_code == 401


def test_get_events_returns_envelopes(client, agent_headers):
    # Generate at least one event
    client.post("/api/chat", json={"message": "envelope-test-D"})
    resp = client.get("/api/events?since_sequence=0&limit=5", headers=agent_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert "events" in body
    assert isinstance(body["events"], list)
    if body["events"]:
        env = body["events"][0]
        for field in (
            "event_id",
            "event_type",
            "sequence",
            "schema_version",
            "session_id",
            "timestamp",
            "active_profile",
            "payload",
        ):
            assert field in env


def test_get_events_since_filter(client, agent_headers):
    # Snapshot current max sequence
    pre = client.get("/api/events?since_sequence=0&limit=1000", headers=agent_headers).json()
    pre_max = max((e["sequence"] for e in pre["events"]), default=0)

    # Trigger one new event
    client.post("/api/chat", json={"message": "envelope-test-E (after-pre)"})
    post = client.get(
        f"/api/events?since_sequence={pre_max}&limit=10", headers=agent_headers
    ).json()
    # Every returned event has sequence > pre_max
    assert all(e["sequence"] > pre_max for e in post["events"])
    # And at least one event landed
    assert len(post["events"]) >= 1
