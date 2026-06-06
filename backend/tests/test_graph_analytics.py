"""Commit 8 tests — graph_analytics with degree-default + safe betweenness.

Closes Red Team #3: the original plan defaulted to betweenness
centrality (O(V×E), 74.7M ops on web-components). These tests verify
that degree is the default, betweenness is gated, the timeout fires
when it should, and the metrics_cache JSONB fallback works.
"""

from __future__ import annotations

import time

import pytest


@pytest.fixture(autouse=True)
def _clear_analytics_cache():
    """Reset the in-memory cache between tests so we're not testing
    stale state from a prior case."""
    import graph_analytics
    graph_analytics.clear_cache()
    yield
    graph_analytics.clear_cache()


# ════════════════════════════════════════════════════════════════════
# Default = degree (not betweenness)
# ════════════════════════════════════════════════════════════════════


def test_compute_metrics_default_uses_degree(seeded_graph):
    """The default centrality must be degree — the explicit cycle-7
    decision. Betweenness must NOT be in the response unless asked."""
    import graph_analytics
    result = graph_analytics.compute_metrics(seeded_graph)
    assert result["centrality"] == "degree"
    assert "degree" in result
    assert isinstance(result["degree"], dict)
    assert "betweenness" not in result


def test_degree_centrality_returns_per_node_floats(seeded_graph):
    """Shape: degree dict maps each node id → float in [0, 1]."""
    import graph_analytics
    result = graph_analytics.compute_metrics(seeded_graph)
    degree = result["degree"]
    # seeded_graph has 5 nodes; degree must have 5 entries.
    assert len(degree) == 5
    for node_id, value in degree.items():
        assert isinstance(value, float)
        assert 0.0 <= value <= 2.0  # directed graphs can have >1 with both in+out


def test_compute_metrics_reports_node_and_edge_count(seeded_graph):
    import graph_analytics
    result = graph_analytics.compute_metrics(seeded_graph)
    assert result["node_count"] == 5
    assert result["edge_count"] == 4


# ════════════════════════════════════════════════════════════════════
# Betweenness gated, timeout-respected
# ════════════════════════════════════════════════════════════════════


def test_include_betweenness_true_computes_on_small_graph(seeded_graph):
    """5-node graph fits comfortably under the 10s timeout — betweenness
    must be present and the timeout marker must NOT be."""
    import graph_analytics
    result = graph_analytics.compute_metrics(
        seeded_graph, include_betweenness=True,
    )
    assert "betweenness" in result
    assert result["betweenness_status"] == "computed"


def test_betweenness_timeout_marker_when_threshold_too_small(
    seeded_graph, monkeypatch,
):
    """Verify the timeout *mechanism* by patching betweenness to sleep
    past the deadline. The 5-node graph is too small to organically
    exceed a sub-second timeout — racing against tiny graphs is flaky,
    so we make the slowness deterministic instead."""
    import networkx
    import graph_analytics

    def _slow_betweenness(g, *args, **kwargs):
        time.sleep(5.0)  # well past any short timeout
        return {}

    monkeypatch.setattr(networkx, "betweenness_centrality", _slow_betweenness)

    result = graph_analytics.compute_metrics(
        seeded_graph,
        include_betweenness=True,
        betweenness_timeout=0.05,  # 50ms — fires well before the 5s sleep
    )
    # The compute itself succeeded (degree is fine); only the optional
    # betweenness was timed out.
    assert result["centrality"] == "degree"
    assert "betweenness_status" in result
    assert result["betweenness_status"].startswith("unavailable_timeout")
    assert "betweenness" not in result


# ════════════════════════════════════════════════════════════════════
# Cache + persistence
# ════════════════════════════════════════════════════════════════════


def test_second_call_within_ttl_returns_cached(seeded_graph):
    """Cache hit must be marked from_cache=True and avoid the recompute."""
    import graph_analytics
    first = graph_analytics.compute_metrics(seeded_graph)
    second = graph_analytics.compute_metrics(seeded_graph)
    assert first["from_cache"] is False
    assert second["from_cache"] is True


def test_cache_misses_when_betweenness_flag_differs(seeded_graph):
    """Different cache keys per (graph_slug, include_betweenness)."""
    import graph_analytics
    first = graph_analytics.compute_metrics(seeded_graph)
    second = graph_analytics.compute_metrics(
        seeded_graph, include_betweenness=True,
    )
    assert first["from_cache"] is False
    assert second["from_cache"] is False


def test_metrics_persist_to_graphs_metrics_cache(seeded_graph):
    """After a successful compute, graphs.metrics_cache JSONB must hold
    the result so cold starts have a stale-but-safe fallback."""
    import graph_analytics
    from sqlalchemy import text
    from db_postgres import get_engine

    graph_analytics.compute_metrics(seeded_graph)

    with get_engine().connect() as conn:
        row = conn.execute(
            text(
                "SELECT metrics_cache FROM graphs WHERE slug = :slug"
            ),
            {"slug": seeded_graph},
        ).fetchone()
    assert row is not None
    cache = row[0]
    assert cache is not None
    assert cache["centrality"] == "degree"
    assert "degree" in cache


def test_stale_fallback_used_when_compute_fails(seeded_graph, monkeypatch):
    """If build_networkx_graph raises, compute_metrics must fall back
    to graphs.metrics_cache (set by the previous successful run).
    Response is marked status='stale_fallback' with a fallback_reason."""
    import graph_analytics

    # Seed the cache with a successful compute first.
    graph_analytics.compute_metrics(seeded_graph)
    graph_analytics.clear_cache()  # clear in-memory so persisted path fires

    # Force the build to fail.
    def _boom(_):
        raise RuntimeError("simulated graph-fetch failure")

    monkeypatch.setattr(graph_analytics, "build_networkx_graph", _boom)

    result = graph_analytics.compute_metrics(seeded_graph)
    assert result["status"] == "stale_fallback"
    assert "fallback_reason" in result
    assert "centrality" in result
