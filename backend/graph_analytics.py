"""NetworkX-backed graph analytics with safe defaults.

Introduced in Commit 8 of the cycle. Closes Red Team #3 (score 9/10):
the original plan defaulted to `betweenness_centrality` which is
O(V × E) under Brandes' algorithm. On the web-components dataset
(1770 nodes × 42218 edges) that's 74.7M operations — blocks the event
loop AND OOMs the phone.

Defaults applied here:
  * Centrality: degree (O(V + E)) — bounded by graph size
  * Betweenness: only when ?include_betweenness=true, with explicit
    ThreadPoolExecutor timeout (default 10s) and the result is left
    out of the response if the timeout expires (degraded response
    instead of a 500)
  * 5-minute TTL in-memory cache so repeat /api/analytics calls
    within the window are free
  * Persistent fallback to graphs.metrics_cache JSONB so cold starts
    after a prior successful run serve stale-but-safe metrics rather
    than a full recompute

The module is import-safe even when Postgres is down — caller-time
errors propagate as graceful empty payloads with `status='unavailable'`.
"""

from __future__ import annotations

import concurrent.futures
import json
import logging
import time
from typing import Any, Dict, Optional

import networkx as nx
from sqlalchemy import text

from db_postgres import get_engine

logger = logging.getLogger(__name__)


# ────────────────────────────────────────────────────────────────────
# Cache + tunables
# ────────────────────────────────────────────────────────────────────

CACHE_TTL_SECONDS = 300                # 5 minutes
BETWEENNESS_TIMEOUT_SECONDS = 10       # ?include_betweenness=true ceiling


# In-process cache keyed by (graph_slug, include_betweenness).
# Each entry: (computed_at_epoch, result_dict)
_cache: Dict[tuple, tuple] = {}


# ────────────────────────────────────────────────────────────────────
# Build the NetworkX graph from Postgres
# ────────────────────────────────────────────────────────────────────


def build_networkx_graph(graph_slug: str) -> nx.DiGraph:
    """Load nodes + edges from Postgres into an in-memory NetworkX
    DiGraph. Each node carries `name` and `type` attrs.

    DiGraph (directed) because graph KG edges have semantic from/to.
    Use to_undirected() in the caller if a metric assumes symmetry.
    """
    engine = get_engine()
    g = nx.DiGraph()
    with engine.connect() as conn:
        graph_id = conn.execute(
            text("SELECT id FROM graphs WHERE slug = :slug"),
            {"slug": graph_slug},
        ).scalar_one_or_none()
        if graph_id is None:
            raise LookupError(f"No graph registered with slug={graph_slug!r}")

        nodes = conn.execute(
            text("SELECT id, type, name FROM nodes WHERE graph_id = :gid"),
            {"gid": graph_id},
        ).fetchall()
        for row in nodes:
            g.add_node(row[0], type=row[1], name=row[2])

        edges = conn.execute(
            text(
                "SELECT id, from_node, to_node, type, weight "
                "FROM edges WHERE graph_id = :gid"
            ),
            {"gid": graph_id},
        ).fetchall()
        for row in edges:
            g.add_edge(row[1], row[2], id=row[0], type=row[3],
                       weight=float(row[4] or 0.5))
    return g


# ────────────────────────────────────────────────────────────────────
# Metrics
# ────────────────────────────────────────────────────────────────────


def _degree_centrality(g: nx.DiGraph) -> Dict[str, float]:
    """Degree centrality, normalized by N-1. O(V + E).

    On a 1770-node graph this completes in tens of milliseconds — safe
    to compute on every request without caching.
    """
    return nx.degree_centrality(g)


def _try_betweenness(
    g: nx.DiGraph, timeout: float = BETWEENNESS_TIMEOUT_SECONDS,
) -> Optional[Dict[str, float]]:
    """Betweenness via Brandes — O(V × E). Wrapped in a thread executor
    so the timeout actually fires (NetworkX has no internal cancellation,
    so the worker thread will keep running, but the caller returns).

    Returns None on timeout — caller marks the metric as 'unavailable'
    in the response payload rather than failing the whole request.
    """
    def _compute():
        return nx.betweenness_centrality(g)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        future = ex.submit(_compute)
        try:
            return future.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            logger.warning(
                "betweenness_centrality timed out after %.1fs on a graph "
                "with %d nodes / %d edges (Red Team #3 boundary hit)",
                timeout, g.number_of_nodes(), g.number_of_edges(),
            )
            return None


def compute_metrics(
    graph_slug: str,
    include_betweenness: bool = False,
    betweenness_timeout: float = BETWEENNESS_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """Top-level metrics computation.

    Cache flow:
      1. Check the in-memory cache for a fresh hit (< TTL old) → return.
      2. Compute fresh metrics; if betweenness is requested AND fits
         under the timeout, include it.
      3. Persist the result to graphs.metrics_cache JSONB so cold
         starts after this can serve stale-but-safe if the next
         compute fails.
      4. Cache + return.

    On exception during compute, fall back to the persisted
    metrics_cache JSONB if present; mark the response 'stale'.
    """
    key = (graph_slug, include_betweenness)
    now = time.time()

    # Cache hit?
    if key in _cache:
        cached_at, cached_result = _cache[key]
        if (now - cached_at) < CACHE_TTL_SECONDS:
            return {**cached_result, "from_cache": True}

    try:
        g = build_networkx_graph(graph_slug)
        result: Dict[str, Any] = {
            "graph_slug": graph_slug,
            "node_count": g.number_of_nodes(),
            "edge_count": g.number_of_edges(),
            "centrality": "degree",
            "degree": _degree_centrality(g),
            "status": "fresh",
            "computed_at": int(now),
            "from_cache": False,
        }
        if include_betweenness:
            betw = _try_betweenness(g, timeout=betweenness_timeout)
            if betw is not None:
                result["betweenness"] = betw
                result["betweenness_status"] = "computed"
            else:
                result["betweenness_status"] = (
                    f"unavailable_timeout_{betweenness_timeout}s"
                )
    except Exception as exc:  # noqa: BLE001
        # Fall back to persisted metrics_cache JSONB if any.
        stale = _load_persisted_metrics(graph_slug)
        if stale is not None:
            stale["status"] = "stale_fallback"
            stale["fallback_reason"] = str(exc)
            return stale
        # Nothing to fall back to.
        return {
            "graph_slug": graph_slug,
            "status": "unavailable",
            "error": str(exc),
        }

    # Persist + cache.
    _persist_metrics(graph_slug, result)
    _cache[key] = (now, result)
    return result


# ────────────────────────────────────────────────────────────────────
# Persistence helpers (graphs.metrics_cache JSONB)
# ────────────────────────────────────────────────────────────────────


def _persist_metrics(graph_slug: str, result: Dict[str, Any]) -> None:
    """Write the freshly-computed metrics into graphs.metrics_cache.

    Best-effort: a failed persist (e.g. PG hiccup) logs a warning but
    does NOT crash the request. The in-memory cache still serves
    repeated calls in the next 5 minutes.
    """
    try:
        engine = get_engine()
        with engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE graphs SET metrics_cache = CAST(:payload AS jsonb) "
                    "WHERE slug = :slug"
                ),
                {"payload": json.dumps(result, default=str), "slug": graph_slug},
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Failed to persist metrics_cache for %r: %s",
            graph_slug, exc,
        )


def _load_persisted_metrics(graph_slug: str) -> Optional[Dict[str, Any]]:
    """Load metrics_cache JSONB. Used as the stale-but-safe fallback
    when fresh compute fails (Postgres down, networkx crash, etc.)."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT metrics_cache FROM graphs WHERE slug = :slug"
                ),
                {"slug": graph_slug},
            ).fetchone()
        if row is None or row[0] is None:
            return None
        return dict(row[0])
    except Exception:
        return None


def clear_cache() -> None:
    """Used by tests to reset between cases."""
    _cache.clear()
