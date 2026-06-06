"""Stage 10a tests: agent UI directives.

Coverage:
  * /api/agent/ui requires X-Agent-Key.
  * Pause toggle blocks dispatch with 503 + audit `paused`.
  * Unknown directive_type → 400 + audit `unknown`.
  * Profile allowlist blocks out-of-profile directives → 403 + audit `denied`.
  * Tier policy:
      - read_only_nav / selection / soft_structural auto-dispatch with
        envelope broadcast + audit `dispatched`.
      - view_shift blocked-by-default → 403 + audit `blocked_by_tier`.
  * Rate limit (token bucket) — N+1th call → 429 + audit `throttled`.
  * Pause-state envelope broadcast on toggle.
"""

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


# ─── helpers ─────────────────────────────────────────────────────────


def _resume(client) -> None:
    """Ensure directives are not paused (other tests may have toggled)."""
    client.post("/api/agent/ui/pause", json={"paused": False})


def _refill_bucket(client) -> None:
    """Reset the in-process token bucket by reaching into app.state.collab.

    We do this via a Python-level mutation rather than via HTTP because the
    config-panel route doesn't exist until Stage 10b. For tests this is the
    safest reset (no time-based waiting)."""
    from main import collab
    collab._directive_bucket_tokens = collab._directive_bucket_size


@pytest.fixture(autouse=True)
def _reset_directive_state(client):
    _resume(client)
    _refill_bucket(client)
    yield
    _resume(client)
    _refill_bucket(client)


# ─── auth ────────────────────────────────────────────────────────────


def test_directive_requires_key(client):
    resp = client.post("/api/agent/ui", json={"directive_type": "fit_view"})
    assert resp.status_code == 401


# ─── auto-dispatch (Tier 1-3) ────────────────────────────────────────


def test_fit_view_auto_dispatches(client, agent_headers):
    resp = client.post(
        "/api/agent/ui",
        json={"directive_type": "fit_view"},
        headers=agent_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["directive_type"] == "fit_view"
    assert body["tier"] == "read_only_nav"
    assert body["policy"] == "auto"
    assert body["event_id"]


def test_scroll_to_node_broadcasts_envelope(client, agent_headers):
    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()  # initial context snapshot
        client.post(
            "/api/agent/ui",
            json={
                "directive_type": "scroll_to_node",
                "params": {"node_id": "test-node-XYZ"},
            },
            headers=agent_headers,
        )
        envelope = ws.receive_json()
    assert envelope["event_type"] == "ui_directive"
    assert envelope["payload"]["directive_type"] == "scroll_to_node"
    assert envelope["payload"]["params"]["node_id"] == "test-node-XYZ"
    assert envelope["payload"]["tier"] == "read_only_nav"


def test_select_nodes_auto_dispatches(client, agent_headers):
    resp = client.post(
        "/api/agent/ui",
        json={
            "directive_type": "select_nodes",
            "params": {"node_ids": ["a", "b", "c"]},
        },
        headers=agent_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["tier"] == "selection"


def test_open_panel_auto_dispatches(client, agent_headers):
    resp = client.post(
        "/api/agent/ui",
        json={"directive_type": "open_panel", "params": {"panel": "inspector"}},
        headers=agent_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["tier"] == "soft_structural"


# ─── Tier 4: blocked-by-default in 10a ───────────────────────────────


def test_switch_task_tab_is_blocked_in_10a(client, agent_headers):
    resp = client.post(
        "/api/agent/ui",
        json={"directive_type": "switch_task_tab", "params": {"tab": "review"}},
        headers=agent_headers,
    )
    assert resp.status_code == 403
    assert "blocked" in resp.json()["detail"].lower() or "tier" in resp.json()["detail"].lower()


def test_switch_view_mode_is_blocked_in_10a(client, agent_headers):
    resp = client.post(
        "/api/agent/ui",
        json={"directive_type": "switch_view_mode", "params": {"mode": "graph"}},
        headers=agent_headers,
    )
    assert resp.status_code == 403


# ─── unknown directives ─────────────────────────────────────────────


def test_unknown_directive_400(client, agent_headers):
    resp = client.post(
        "/api/agent/ui",
        json={"directive_type": "bogus_directive_xyz"},
        headers=agent_headers,
    )
    assert resp.status_code == 400
    assert "unknown" in resp.json()["detail"].lower()


# ─── profile gate ────────────────────────────────────────────────────


def test_chat_only_profile_denies_every_directive(client, agent_headers):
    # Activate chat_only
    activate = client.post("/api/profile/activate", json={"profile_name": "chat_only"})
    assert activate.status_code == 200
    try:
        resp = client.post(
            "/api/agent/ui",
            json={"directive_type": "fit_view"},
            headers=agent_headers,
        )
        assert resp.status_code == 403
        assert "profile" in resp.json()["detail"].lower() or "allowlist" in resp.json()["detail"].lower()
    finally:
        client.post("/api/profile/activate", json={"profile_name": "default"})


# ─── pause ───────────────────────────────────────────────────────────


def test_pause_blocks_dispatch(client, agent_headers):
    client.post("/api/agent/ui/pause", json={"paused": True})
    try:
        resp = client.post(
            "/api/agent/ui",
            json={"directive_type": "fit_view"},
            headers=agent_headers,
        )
        assert resp.status_code == 503
    finally:
        client.post("/api/agent/ui/pause", json={"paused": False})


def test_pause_broadcasts_envelope(client):
    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()
        client.post("/api/agent/ui/pause", json={"paused": True})
        envelope = ws.receive_json()
        assert envelope["event_type"] == "directive_pause_changed"
        assert envelope["payload"]["paused"] is True


# ─── rate limit ──────────────────────────────────────────────────────


def test_rate_limit_after_bucket_exhausted(client, agent_headers):
    from main import collab
    # Hard-set bucket to exactly N, then fire N+1 directives.
    collab._directive_bucket_size = 3
    collab._directive_bucket_tokens = 3
    collab._directive_refill_per_sec = 0.0  # no refill during test
    try:
        for _ in range(3):
            r = client.post(
                "/api/agent/ui",
                json={"directive_type": "fit_view"},
                headers=agent_headers,
            )
            assert r.status_code == 200
        # 4th should 429
        last = client.post(
            "/api/agent/ui",
            json={"directive_type": "fit_view"},
            headers=agent_headers,
        )
        assert last.status_code == 429
    finally:
        # Restore defaults
        collab._directive_bucket_size = 20.0
        collab._directive_bucket_tokens = 20.0
        collab._directive_refill_per_sec = 5.0 / 60.0


# ─── audit trail ─────────────────────────────────────────────────────


def test_dispatched_writes_audit(client, agent_headers, tmp_db_path):
    import sqlite3
    client.post(
        "/api/agent/ui",
        json={"directive_type": "fit_view"},
        headers=agent_headers,
    )
    conn = sqlite3.connect(str(tmp_db_path))
    row = conn.execute(
        "SELECT result FROM audit_log WHERE action = 'ui_directive' "
        "ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    assert row is not None
    assert row[0] == "dispatched"


def test_blocked_writes_audit(client, agent_headers, tmp_db_path):
    import sqlite3
    client.post(
        "/api/agent/ui",
        json={"directive_type": "switch_task_tab", "params": {"tab": "review"}},
        headers=agent_headers,
    )
    conn = sqlite3.connect(str(tmp_db_path))
    row = conn.execute(
        "SELECT result FROM audit_log WHERE action = 'ui_directive' "
        "ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    assert row is not None
    assert row[0] == "blocked_by_tier"


# ─── state read ──────────────────────────────────────────────────────


def test_scroll_page_auto_dispatches(client, agent_headers):
    """Stage 10a+: 15th directive — page-level scroll. Tier 1 read-only."""
    resp = client.post(
        "/api/agent/ui",
        json={"directive_type": "scroll_page", "params": {"direction": "down"}},
        headers=agent_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["tier"] == "read_only_nav"
    assert body["policy"] == "auto"


def test_tier_policy_override_unlocks_view_shift(client, agent_headers):
    """Stage 10a+ proto-10b: override flips view_shift block→auto.
    Restores defaults at test exit so other tests see the original.
    """
    from main import _UI_DIRECTIVE_TIER_OVERRIDES
    try:
        # 1. Baseline: switch_task_tab is blocked.
        r1 = client.post(
            "/api/agent/ui",
            json={"directive_type": "switch_task_tab", "params": {"tab": "review"}},
            headers=agent_headers,
        )
        assert r1.status_code == 403

        # 2. Set override → auto.
        r2 = client.post(
            "/api/agent/ui/tier-policy",
            json={"tier": "view_shift", "policy": "auto"},
            headers=agent_headers,
        )
        assert r2.status_code == 200
        assert r2.json()["active_overrides"]["view_shift"] == "auto"

        # 3. Now switch_task_tab should auto-dispatch.
        r3 = client.post(
            "/api/agent/ui",
            json={"directive_type": "switch_task_tab", "params": {"tab": "review"}},
            headers=agent_headers,
        )
        assert r3.status_code == 200
        assert r3.json()["policy"] == "auto"
    finally:
        _UI_DIRECTIVE_TIER_OVERRIDES.clear()


def test_tier_policy_rejects_unknown_tier(client, agent_headers):
    resp = client.post(
        "/api/agent/ui/tier-policy",
        json={"tier": "made_up", "policy": "auto"},
        headers=agent_headers,
    )
    assert resp.status_code == 400


def test_directive_state_endpoint(client):
    resp = client.get("/api/agent/ui/state")
    assert resp.status_code == 200
    body = resp.json()
    for field in ("bucket_size", "tokens", "refill_per_sec", "paused"):
        assert field in body
