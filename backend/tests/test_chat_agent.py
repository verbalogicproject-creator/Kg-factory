"""Stage 7 tests: provider-neutral /api/chat/agent route.

Coverage:
  * Auth — missing or invalid X-Agent-Key → 401.
  * Persistence — the row written by `add_message` carries the agent_id
    pulled from the verified key (so post-hoc replay can attribute it).
  * Wire — every POST emits BOTH the legacy claude_response pair AND
    the provider-neutral agent_response pair (four frames per call).
  * Backward compatibility — /api/chat/claude still works unauthed and
    still emits both event types with agent_id="claude-legacy".
"""

import sqlite3
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


# ─── auth gate ────────────────────────────────────────────────────────


def test_chat_agent_requires_key(client):
    resp = client.post("/api/chat/agent", json={"message": "no-key"})
    assert resp.status_code == 401


def test_chat_agent_rejects_invalid_key(client):
    resp = client.post(
        "/api/chat/agent",
        json={"message": "bad-key"},
        headers={"X-Agent-Key": "definitely-not-a-real-key"},
    )
    assert resp.status_code == 401


# ─── happy path ───────────────────────────────────────────────────────


def test_chat_agent_accepts_bootstrap_key(client, agent_headers):
    resp = client.post(
        "/api/chat/agent",
        json={"message": "stage7-agent-A"},
        headers=agent_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "delivered"
    assert body["agent_id"] == "claude-legacy"
    assert isinstance(body["message_id"], int)


def test_chat_agent_persists_agent_id(client, agent_headers, tmp_db_path):
    resp = client.post(
        "/api/chat/agent",
        json={"message": "stage7-agent-persist"},
        headers=agent_headers,
    )
    assert resp.status_code == 200
    message_id = resp.json()["message_id"]

    conn = sqlite3.connect(str(tmp_db_path))
    row = conn.execute(
        "SELECT sender, message, agent_id FROM collaboration_messages WHERE id = ?",
        (message_id,),
    ).fetchone()
    conn.close()
    assert row is not None
    sender, message, agent_id = row
    assert sender == "claude"
    assert message == "stage7-agent-persist"
    assert agent_id == "claude-legacy"


# ─── wire shape — both event types fire ───────────────────────────────


def test_chat_agent_emits_both_event_types(client, agent_headers):
    """Stage 9 simplified: one POST produces exactly 2 envelopes, one
    per surviving event type (claude_response + agent_response).
    Bare-dict frames were retired in Stage 9."""
    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()  # initial context snapshot
        client.post(
            "/api/chat/agent",
            json={
                "message": "stage7-agent-broadcast",
                "highlight_nodes": ["x", "y"],
            },
            headers=agent_headers,
        )
        frames = [ws.receive_json() for _ in range(2)]

    event_types = {f.get("event_type") for f in frames}
    assert event_types == {"claude_response", "agent_response"}
    # No bare-dict frames should arrive.
    assert all("event_type" in f for f in frames)

    agent_env = next(f for f in frames if f.get("event_type") == "agent_response")
    assert agent_env["payload"]["agent_id"] == "claude-legacy"
    assert agent_env["payload"]["message"] == "stage7-agent-broadcast"
    assert agent_env["payload"]["highlight_nodes"] == ["x", "y"]


def test_chat_claude_emits_both_event_types(client):
    """Legacy unauth route still works and still emits both event-type
    envelopes — Stage 7 routes through _deliver_agent_chat with
    agent_id='claude-legacy', and Stage 9 only removed the bare-dict
    siblings, not the dual-event-type emission."""
    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()
        resp = client.post(
            "/api/chat/claude",
            json={"message": "stage7-claude-legacy"},
        )
        assert resp.status_code == 200
        frames = [ws.receive_json() for _ in range(2)]

    envelope_types = sorted(f["event_type"] for f in frames)
    assert envelope_types == ["agent_response", "claude_response"]
