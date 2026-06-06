"""Stage 10b tests: persistent runtime config + snapshot + approve-tier directives.

Coverage:
  * sag_runtime_config table CRUD via CollaborationManager.
  * POST /api/agent/ui/tier-policy persists to sag_runtime_config.
  * POST /api/agent/ui/rate-config tunes bucket and persists both knobs.
  * GET /api/snapshot returns all expected keys.
  * Approve-tier directives land in collaboration_commands with
    kind='ui_directive' and are visible in GET /api/commands/pending.
  * Approving a ui_directive pending row emits a ui_directive envelope.
"""

import sqlite3
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture(autouse=True)
def _reset_overrides(client):
    """Each test starts with no in-memory overrides + a clean DB config."""
    from main import _UI_DIRECTIVE_TIER_OVERRIDES, collab
    _UI_DIRECTIVE_TIER_OVERRIDES.clear()
    # Wipe persistent config to a known baseline.
    cfg = collab.runtime_config_all()
    for k in cfg:
        collab.runtime_config_delete(k)
    # Restore default bucket
    collab.configure_directive_bucket(bucket_size=20.0, refill_per_sec=5.0 / 60.0)
    collab._directive_bucket_tokens = 20.0
    yield
    _UI_DIRECTIVE_TIER_OVERRIDES.clear()
    cfg = collab.runtime_config_all()
    for k in cfg:
        collab.runtime_config_delete(k)


# ─── runtime_config CRUD ─────────────────────────────────────────────


def test_runtime_config_set_get_delete(client):
    from main import collab
    assert collab.runtime_config_get("test_key") is None
    collab.runtime_config_set("test_key", "v1", updated_by="claude-legacy")
    assert collab.runtime_config_get("test_key") == "v1"
    collab.runtime_config_set("test_key", "v2", updated_by="claude-legacy")
    assert collab.runtime_config_get("test_key") == "v2"
    assert collab.runtime_config_delete("test_key") is True
    assert collab.runtime_config_get("test_key") is None


# ─── tier-policy persistence ─────────────────────────────────────────


def test_tier_policy_persists_to_runtime_config(client, agent_headers, tmp_db_path):
    resp = client.post(
        "/api/agent/ui/tier-policy",
        json={"tier": "view_shift", "policy": "auto"},
        headers=agent_headers,
    )
    assert resp.status_code == 200
    conn = sqlite3.connect(str(tmp_db_path))
    row = conn.execute(
        "SELECT value, updated_by FROM sag_runtime_config WHERE key = ?",
        ("tier_policy:view_shift",),
    ).fetchone()
    conn.close()
    assert row == ("auto", "claude-legacy")


# ─── rate-config persistence ─────────────────────────────────────────


def test_rate_config_persists(client, agent_headers, tmp_db_path):
    resp = client.post(
        "/api/agent/ui/rate-config",
        json={"bucket_size": 30, "refill_per_sec": 0.2},
        headers=agent_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["bucket_size"] == 30
    conn = sqlite3.connect(str(tmp_db_path))
    rows = dict(conn.execute(
        "SELECT key, value FROM sag_runtime_config WHERE key LIKE 'directive_%'"
    ).fetchall())
    conn.close()
    assert rows["directive_bucket_size"] == "30.0"
    assert rows["directive_refill_per_sec"] == "0.2"


def test_rate_config_rejects_empty(client, agent_headers):
    resp = client.post(
        "/api/agent/ui/rate-config",
        json={},
        headers=agent_headers,
    )
    assert resp.status_code == 400


# ─── snapshot ────────────────────────────────────────────────────────


def test_snapshot_returns_expected_shape(client, agent_headers):
    resp = client.get("/api/snapshot", headers=agent_headers)
    assert resp.status_code == 200
    body = resp.json()
    for key in (
        "context",
        "pending_commands",
        "recent_events",
        "recent_audit",
        "agents",
        "directive_state",
        "profiles",
        "tier_policy",
    ):
        assert key in body, f"snapshot missing {key}"
    # tier_policy structure
    tp = body["tier_policy"]
    assert "defaults" in tp and "active_overrides" in tp and "effective" in tp
    assert tp["effective"]["read_only_nav"] == "auto"
    # agents list includes claude-legacy
    agent_ids = {a["agent_id"] for a in body["agents"]}
    assert "claude-legacy" in agent_ids


def test_snapshot_requires_auth(client):
    resp = client.get("/api/snapshot")
    assert resp.status_code == 401


# ─── approve-tier directives ────────────────────────────────────────


def test_approve_tier_directive_lands_as_pending(client, agent_headers, tmp_db_path):
    # Set view_shift to "approve"
    client.post(
        "/api/agent/ui/tier-policy",
        json={"tier": "view_shift", "policy": "approve"},
        headers=agent_headers,
    )
    # Fire a switch_task_tab — should land as pending, not dispatch.
    resp = client.post(
        "/api/agent/ui",
        json={"directive_type": "switch_task_tab", "params": {"tab": "review"}},
        headers=agent_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "pending"
    assert body["kind"] == "ui_directive"
    assert body["policy"] == "approve"
    command_id = body["command_id"]

    # Verify the row was inserted with kind='ui_directive'
    conn = sqlite3.connect(str(tmp_db_path))
    row = conn.execute(
        "SELECT kind, command_type, status FROM collaboration_commands WHERE id = ?",
        (command_id,),
    ).fetchone()
    conn.close()
    assert row == ("ui_directive", "switch_task_tab", "pending")


def test_pending_list_includes_directive_proposals(client, agent_headers):
    client.post(
        "/api/agent/ui/tier-policy",
        json={"tier": "view_shift", "policy": "approve"},
        headers=agent_headers,
    )
    resp = client.post(
        "/api/agent/ui",
        json={"directive_type": "switch_view_mode", "params": {"mode": "edit"}},
        headers=agent_headers,
    )
    command_id = resp.json()["command_id"]
    pending = client.get("/api/commands/pending", headers=agent_headers).json()
    match = next((c for c in pending["commands"] if c["command_id"] == command_id), None)
    assert match is not None
    assert match["kind"] == "ui_directive"


def test_approve_directive_emits_envelope(client, agent_headers):
    client.post(
        "/api/agent/ui/tier-policy",
        json={"tier": "view_shift", "policy": "approve"},
        headers=agent_headers,
    )
    propose = client.post(
        "/api/agent/ui",
        json={"directive_type": "switch_task_tab", "params": {"tab": "build"}},
        headers=agent_headers,
    )
    command_id = propose.json()["command_id"]

    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()  # initial context
        approve = client.post(
            f"/api/commands/{command_id}/approve", json={"note": "ok"}
        )
        assert approve.status_code == 200
        assert approve.json()["kind"] == "ui_directive"
        # The first envelope after approve should be the ui_directive dispatch.
        envelope = ws.receive_json()
        assert envelope["event_type"] == "ui_directive"
        assert envelope["payload"]["directive_type"] == "switch_task_tab"
        assert envelope["payload"]["policy"] == "approve"
        assert envelope["payload"]["approved_command_id"] == command_id


# ─── startup rehydration ─────────────────────────────────────────────


def test_startup_loads_persisted_tier_overrides(client, agent_headers, tmp_db_path):
    """Persist a tier override, then re-run the startup load function and
    confirm the in-memory map reflects it."""
    from main import _UI_DIRECTIVE_TIER_OVERRIDES, _load_persistent_tier_overrides, collab
    _UI_DIRECTIVE_TIER_OVERRIDES.clear()
    collab.runtime_config_set("tier_policy:view_shift", "approve")
    _load_persistent_tier_overrides()
    assert _UI_DIRECTIVE_TIER_OVERRIDES.get("view_shift") == "approve"
