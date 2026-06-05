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
    """One POST should produce all four frames in any order:
       legacy bare-dict (claude_response, agent_response)
       + envelope    (claude_response, agent_response).
    """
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
        frames = [ws.receive_json() for _ in range(4)]

    by_event_type = {f.get("event_type") for f in frames if "event_type" in f}
    by_legacy_type = {f.get("type") for f in frames if "event_type" not in f}

    assert by_event_type == {"claude_response", "agent_response"}
    assert by_legacy_type == {"claude_response", "agent_response"}

    agent_env = next(f for f in frames if f.get("event_type") == "agent_response")
    assert agent_env["payload"]["agent_id"] == "claude-legacy"
    assert agent_env["payload"]["message"] == "stage7-agent-broadcast"
    assert agent_env["payload"]["highlight_nodes"] == ["x", "y"]


def test_chat_claude_emits_both_event_types(client):
    """Legacy unauth route still works and still dual-emits — Stage 7
    routes through the same _deliver_agent_chat helper with
    agent_id='claude-legacy'.
    """
    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()
        resp = client.post(
            "/api/chat/claude",
            json={"message": "stage7-claude-legacy"},
        )
        assert resp.status_code == 200
        frames = [ws.receive_json() for _ in range(4)]

    envelope_types = sorted(
        f["event_type"] for f in frames if "event_type" in f
    )
    legacy_types = sorted(f["type"] for f in frames if "event_type" not in f)
    assert envelope_types == ["agent_response", "claude_response"]
    assert legacy_types == ["agent_response", "claude_response"]
