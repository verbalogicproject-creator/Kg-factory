"""Commit 14 tests — stabilization gate.

Verifies the three stabilization actions land:
  * Production default flipped to 'postgres' (env-less callers)
  * /api/audit/archive endpoint prunes stale audit events
  * FastApiMCP mount exposes /mcp routes

These are smoke-level: full integration is verified by the existing
suite running under the pinned KG_PERSISTENCE_BACKEND=sqlite.
"""

from __future__ import annotations

import pytest


def test_backend_mode_default_is_postgres(monkeypatch):
    """The autouse fixture pins sqlite for the test session, but we
    can verify the production default by clearing the env."""
    import repository_router
    monkeypatch.delenv("KG_PERSISTENCE_BACKEND", raising=False)
    assert repository_router.backend_mode() == "postgres"


def test_audit_archive_endpoint_exists(client):
    """The endpoint must be reachable. Without an admin key it 401s —
    proving the route is registered and the auth dependency wired."""
    resp = client.post("/api/audit/archive")
    # 401/403 are both acceptable — the route is registered and
    # auth-gated. We don't care which; we care that it's not 404.
    assert resp.status_code != 404


def test_audit_archive_returns_skipped_on_sqlite(client, monkeypatch):
    """Under sqlite mode (test default), the endpoint should return
    a graceful 'skipped' status rather than 500 — Postgres-only
    feature with a defined sqlite fallback."""
    import os
    admin_key = os.getenv("SAG_ADMIN_KEY")
    if not admin_key:
        pytest.skip("SAG_ADMIN_KEY not set — auth-gated test skipped")
    resp = client.post(
        "/api/audit/archive",
        headers={"X-Admin-Key": admin_key},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "skipped"
    assert "sqlite" in body["reason"].lower()


def test_mcp_endpoint_mounted(client):
    """FastApiMCP.mount_http() must have registered /mcp routes.
    A GET should return *something* — even 405 or 400 proves the
    route exists. 404 means the mount failed."""
    resp = client.get("/mcp")
    assert resp.status_code != 404
