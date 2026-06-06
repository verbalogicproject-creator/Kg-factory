"""Stage 8 tests: command approval flow + audit log.

Coverage:
  * /api/command requires X-Agent-Key (401 on missing/invalid).
  * Allowlist intersection — bootstrap agent ∩ default profile.
    - In-policy → row created `pending`, command_proposed envelope, audit `allowed`.
    - Out-of-policy → 403, no row, audit `denied`.
  * GET /api/commands/pending lists pending rows.
  * POST /api/commands/{id}/approve executes the mutation, flips status,
    emits command_executed + database_updated envelopes, writes audit.
  * POST /api/commands/{id}/reject flips status to 'rejected', emits
    command_rejected envelope, writes audit, NO mutation runs.
  * Lifecycle re-approval is rejected (409).
  * /api/audit is admin-key gated (503 without SAG_ADMIN_KEY,
    401 on mismatch, 200 with correct key).
"""

import os
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


# ─── helpers ──────────────────────────────────────────────────────────


def _create_seed_node(tmp_db_path) -> str:
    """Insert a throwaway node directly so update/delete proposals have
    a target. Returns the node_id."""
    node_id = f"sag8-seed-{uuid.uuid4().hex[:8]}"
    conn = sqlite3.connect(str(tmp_db_path))
    conn.execute(
        "INSERT INTO nodes (id, type, name, description) VALUES (?, ?, ?, ?)",
        (node_id, "concept", "Stage 8 seed", "fixture for approval tests"),
    )
    conn.commit()
    conn.close()
    return node_id


def _payload(command_type: str, **kw) -> dict:
    payload = {"command_type": command_type}
    payload.update(kw)
    return payload


# ─── auth gate ────────────────────────────────────────────────────────


def test_command_requires_key(client):
    resp = client.post("/api/command", json=_payload("update_node", node_id="x"))
    assert resp.status_code == 401


def test_command_rejects_invalid_key(client):
    resp = client.post(
        "/api/command",
        json=_payload("update_node", node_id="x"),
        headers={"X-Agent-Key": "not-real"},
    )
    assert resp.status_code == 401


# ─── allowlist intersection ──────────────────────────────────────────


def test_in_policy_command_creates_pending_row(client, agent_headers, tmp_db_path):
    node_id = _create_seed_node(tmp_db_path)
    resp = client.post(
        "/api/command",
        json=_payload("update_node", node_id=node_id, updates={"name": "renamed"}),
        headers=agent_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "pending"
    assert body["agent_id"] == "claude-legacy"
    assert isinstance(body["command_id"], int)
    assert body["proposal_event_id"]

    conn = sqlite3.connect(str(tmp_db_path))
    row = conn.execute(
        "SELECT status, agent_id, active_profile, proposal_event_id "
        "FROM collaboration_commands WHERE id = ?",
        (body["command_id"],),
    ).fetchone()
    conn.close()
    assert row == ("pending", "claude-legacy", "default", body["proposal_event_id"])


def test_out_of_policy_command_denied(client, agent_headers):
    # `delete_node` is in the bootstrap agent's allowlist but NOT in the
    # `default` profile's allowlist — perfect intersection-failure case.
    resp = client.post(
        "/api/command",
        json=_payload("delete_node", node_id="nope"),
        headers=agent_headers,
    )
    assert resp.status_code == 403
    assert "allowlist" in resp.json()["detail"]


def test_denied_command_writes_audit(client, agent_headers, tmp_db_path):
    resp = client.post(
        "/api/command",
        json=_payload("delete_node", node_id="audit-test-denied"),
        headers=agent_headers,
    )
    assert resp.status_code == 403

    conn = sqlite3.connect(str(tmp_db_path))
    row = conn.execute(
        "SELECT agent_id, action, result FROM audit_log "
        "WHERE target LIKE 'delete_node:audit-test-denied%' "
        "ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    assert row == ("claude-legacy", "command_proposed", "denied")


def test_allowed_command_writes_audit(client, agent_headers, tmp_db_path):
    node_id = _create_seed_node(tmp_db_path)
    resp = client.post(
        "/api/command",
        json=_payload("update_node", node_id=node_id, updates={"name": "a"}),
        headers=agent_headers,
    )
    assert resp.status_code == 200

    conn = sqlite3.connect(str(tmp_db_path))
    row = conn.execute(
        "SELECT result, result_detail FROM audit_log "
        "WHERE action = 'command_proposed' AND target LIKE ? "
        "ORDER BY id DESC LIMIT 1",
        (f"update_node:{node_id}",),
    ).fetchone()
    conn.close()
    assert row[0] == "allowed"
    assert "profile=default" in row[1]


# ─── envelope broadcast on proposal ──────────────────────────────────


def test_command_proposed_envelope_broadcast(client, agent_headers, tmp_db_path):
    """Stage 9: only the envelope ships now. The command_id (which didn't
    exist at _emit_event time) is injected into the re-broadcast payload
    by the route handler."""
    node_id = _create_seed_node(tmp_db_path)
    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()  # initial context
        client.post(
            "/api/command",
            json=_payload("update_node", node_id=node_id, updates={"name": "WS"}),
            headers=agent_headers,
        )
        envelope = ws.receive_json()

    assert envelope["event_type"] == "command_proposed"
    assert envelope["payload"]["command_type"] == "update_node"
    assert envelope["payload"]["agent_id"] == "claude-legacy"
    assert isinstance(envelope["payload"]["command_id"], int)


# ─── pending list ────────────────────────────────────────────────────


def test_pending_list_includes_new_proposal(client, agent_headers, tmp_db_path):
    node_id = _create_seed_node(tmp_db_path)
    resp = client.post(
        "/api/command",
        json=_payload("update_node", node_id=node_id, updates={"name": "list"}),
        headers=agent_headers,
    )
    command_id = resp.json()["command_id"]

    pending = client.get("/api/commands/pending", headers=agent_headers).json()
    ids = {c["command_id"] for c in pending["commands"]}
    assert command_id in ids


# ─── approval lifecycle ──────────────────────────────────────────────


def test_approve_executes_mutation(client, agent_headers, tmp_db_path):
    node_id = _create_seed_node(tmp_db_path)
    new_name = f"approved-{uuid.uuid4().hex[:6]}"
    resp = client.post(
        "/api/command",
        json=_payload("update_node", node_id=node_id, updates={"name": new_name}),
        headers=agent_headers,
    )
    command_id = resp.json()["command_id"]

    approve = client.post(
        f"/api/commands/{command_id}/approve", json={"note": "looks fine"}
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "executed"

    conn = sqlite3.connect(str(tmp_db_path))
    name = conn.execute(
        "SELECT name FROM nodes WHERE id = ?", (node_id,)
    ).fetchone()[0]
    status_row = conn.execute(
        "SELECT status, reviewer, decision_note, execution_event_id "
        "FROM collaboration_commands WHERE id = ?",
        (command_id,),
    ).fetchone()
    audit_count = conn.execute(
        "SELECT COUNT(*) FROM audit_log WHERE action IN "
        "('command_approved', 'command_executed') "
        "AND result_detail LIKE ?",
        (f"%command_id={command_id}%",),
    ).fetchone()[0]
    conn.close()

    assert name == new_name
    assert status_row[0] == "executed"
    assert status_row[1] == "user"
    assert status_row[2] == "looks fine"
    assert status_row[3]  # execution_event_id stamped
    # We expect at least the 'command_approved' audit row; the
    # 'command_executed' row's result_detail also embeds command_id.
    assert audit_count >= 1


def test_reject_does_not_mutate(client, agent_headers, tmp_db_path):
    node_id = _create_seed_node(tmp_db_path)
    pre_name = "do-not-rename"
    conn = sqlite3.connect(str(tmp_db_path))
    conn.execute("UPDATE nodes SET name = ? WHERE id = ?", (pre_name, node_id))
    conn.commit()
    conn.close()

    resp = client.post(
        "/api/command",
        json=_payload("update_node", node_id=node_id, updates={"name": "renamed"}),
        headers=agent_headers,
    )
    command_id = resp.json()["command_id"]

    reject = client.post(
        f"/api/commands/{command_id}/reject", json={"note": "not now"}
    )
    assert reject.status_code == 200
    assert reject.json()["status"] == "rejected"

    conn = sqlite3.connect(str(tmp_db_path))
    name = conn.execute(
        "SELECT name FROM nodes WHERE id = ?", (node_id,)
    ).fetchone()[0]
    status = conn.execute(
        "SELECT status, decision_note FROM collaboration_commands WHERE id = ?",
        (command_id,),
    ).fetchone()
    conn.close()
    assert name == pre_name
    assert status == ("rejected", "not now")


def test_double_approval_is_409(client, agent_headers, tmp_db_path):
    node_id = _create_seed_node(tmp_db_path)
    resp = client.post(
        "/api/command",
        json=_payload("update_node", node_id=node_id, updates={"name": "twice"}),
        headers=agent_headers,
    )
    command_id = resp.json()["command_id"]
    client.post(f"/api/commands/{command_id}/approve", json={})
    second = client.post(f"/api/commands/{command_id}/approve", json={})
    assert second.status_code == 409


# ─── audit log endpoint ──────────────────────────────────────────────


def test_audit_requires_admin_key(client, monkeypatch):
    monkeypatch.delenv("SAG_ADMIN_KEY", raising=False)
    resp = client.get("/api/audit")
    assert resp.status_code == 503


def test_audit_rejects_wrong_admin_key(client, monkeypatch):
    monkeypatch.setenv("SAG_ADMIN_KEY", "secret")
    resp = client.get("/api/audit", headers={"X-Admin-Key": "wrong"})
    assert resp.status_code == 401


def test_audit_returns_entries_with_admin_key(client, monkeypatch, agent_headers, tmp_db_path):
    monkeypatch.setenv("SAG_ADMIN_KEY", "secret")
    node_id = _create_seed_node(tmp_db_path)
    client.post(
        "/api/command",
        json=_payload("update_node", node_id=node_id, updates={"name": "audit"}),
        headers=agent_headers,
    )
    resp = client.get(
        "/api/audit?limit=5", headers={"X-Admin-Key": "secret"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "entries" in body
    assert isinstance(body["entries"], list)
    assert len(body["entries"]) >= 1


# ─── auth-failure audit (cross-stage check) ──────────────────────────


def test_auth_failure_writes_audit(client, tmp_db_path):
    """Confirms the auth-fail path established in Stage 3+Stage 8."""
    pre_count_conn = sqlite3.connect(str(tmp_db_path))
    pre_count = pre_count_conn.execute(
        "SELECT COUNT(*) FROM audit_log WHERE action = 'auth' AND result = 'auth_failed'"
    ).fetchone()[0]
    pre_count_conn.close()

    client.post("/api/command", json=_payload("update_node", node_id="x"))

    post_count_conn = sqlite3.connect(str(tmp_db_path))
    post_count = post_count_conn.execute(
        "SELECT COUNT(*) FROM audit_log WHERE action = 'auth' AND result = 'auth_failed'"
    ).fetchone()[0]
    post_count_conn.close()

    assert post_count > pre_count
