"""Commit 9 tests — GET /api/graph/view + /api/snapshot.graph_view.

Closes the pre-G6 contract:
  * The canvas should be able to mount with ONE fetch instead of four
    (nodes + edges + positions + analytics).
  * The supervisor snapshot should carry a slim topology summary so a
    periodic-tick LLM can reason about graph shape without a separate
    /api/graph/view call.

These tests cover the SQLite default path. The Postgres metrics path
is exercised by test_graph_analytics.py — here we just verify the
endpoint plumbing, gating, and slim-snapshot contract.
"""

from __future__ import annotations

import pytest


# ════════════════════════════════════════════════════════════════════
# /api/graph/view — single-fetch canvas payload
# ════════════════════════════════════════════════════════════════════


def test_graph_view_returns_nodes_edges_positions(client):
    """Core contract: the response must always include these four
    fields. A G6 canvas that mounts against an empty response should
    still see the keys (with empty lists) — never KeyError."""
    resp = client.get("/api/graph/view")
    assert resp.status_code == 200
    body = resp.json()
    for field in ("nodes", "edges", "positions",
                  "node_count", "edge_count", "graph_slug"):
        assert field in body, f"missing required field: {field}"
    assert isinstance(body["nodes"], list)
    assert isinstance(body["edges"], list)
    assert isinstance(body["positions"], list)


def test_graph_view_metrics_opt_in(client):
    """Metrics MUST default to off — Red Team #3 boundary. The default
    response shape must NOT include any centrality compute, even
    degree, to keep the canvas-mount fast on web-components."""
    resp = client.get("/api/graph/view")
    assert resp.status_code == 200
    assert "metrics" not in resp.json()


def test_graph_view_metrics_included_when_requested(client):
    """include_metrics=true asks for the analytics overlay. On a
    sqlite-backed test environment without a registered Postgres
    graph, this returns a 'status': 'unavailable' marker — NOT a
    500 — so the canvas can render topology even when analytics is
    misconfigured."""
    resp = client.get("/api/graph/view?include_metrics=true")
    assert resp.status_code == 200
    body = resp.json()
    assert "metrics" in body
    # Either real metrics (status='fresh'/'stale_fallback') or graceful
    # 'unavailable' — but never an HTTPException.
    assert isinstance(body["metrics"], dict)


def test_graph_view_betweenness_doubly_gated(client):
    """include_betweenness has no effect without include_metrics. The
    canvas must not be able to trigger a 74.7M-op Brandes by forgetting
    the metrics flag — both flags required."""
    resp = client.get("/api/graph/view?include_betweenness=true")
    assert resp.status_code == 200
    body = resp.json()
    # No metrics requested → no metrics emitted → no betweenness either.
    assert "metrics" not in body


def test_graph_view_respects_limit(client):
    """The limit parameter caps the node array. Large graphs (1770 nodes
    on web-components) must not blow the response size when the canvas
    only wants a sample."""
    resp = client.get("/api/graph/view?limit=10")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["nodes"]) <= 10


def test_graph_view_graph_slug_override(client):
    """Explicit graph_slug overrides the env default. Multi-graph
    support: the frontend can pick a graph from a registry without
    needing to set env vars."""
    resp = client.get("/api/graph/view?graph_slug=test-explicit-slug")
    assert resp.status_code == 200
    assert resp.json()["graph_slug"] == "test-explicit-slug"


# ════════════════════════════════════════════════════════════════════
# /api/snapshot.graph_view — slim summary
# ════════════════════════════════════════════════════════════════════


def test_snapshot_includes_graph_view_field(client, agent_headers):
    """Closes Commit 9's snapshot-enrichment contract. The supervisor
    LLM must be able to see the graph shape from a single /api/snapshot
    tick — without a separate /api/graph/view fetch on every cycle."""
    resp = client.get("/api/snapshot", headers=agent_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert "graph_view" in body
    gv = body["graph_view"]
    assert "node_count" in gv
    assert "edge_count" in gv


def test_snapshot_graph_view_is_slim_not_full(client, agent_headers):
    """The snapshot's graph_view must NOT include the full nodes/edges
    arrays — those belong in /api/graph/view. Supervisor ticks fire
    frequently; a fat snapshot payload would dominate the CPU budget.
    """
    resp = client.get("/api/snapshot", headers=agent_headers)
    assert resp.status_code == 200
    gv = resp.json()["graph_view"]
    # Slim contract: counts yes, raw arrays no.
    assert "nodes" not in gv
    assert "edges" not in gv
    assert "positions" not in gv


def test_snapshot_graph_view_resilient_to_repo_failure(
    client, agent_headers, monkeypatch,
):
    """If repo.get_stats() raises (Postgres down, sqlite missing), the
    snapshot must still respond — graph_view degrades to a 'unavailable'
    marker, NOT a 500. The supervisor LLM cares far more about audit +
    pending_commands than about graph shape, so a degraded graph_view
    must not take down the whole snapshot."""
    import repository_router

    def _boom(*args, **kwargs):
        raise RuntimeError("simulated repo failure")

    monkeypatch.setattr(repository_router, "get_stats", _boom)

    resp = client.get("/api/snapshot", headers=agent_headers)
    assert resp.status_code == 200
    gv = resp.json()["graph_view"]
    assert gv.get("status") == "unavailable" or gv.get("node_count") == 0
