"""Shape-parity tests for backend/repository_pg.py and embedding_repo_pg.py.

Commit 4 verify gate. Each test asserts that the Postgres-backed read
primitives return the SAME dict shape as the SQLite originals in
backend/database.py. Cross-backend parity (compare SQLite vs Postgres
on the same data) is Commit 6's job; here we only enforce that the
Postgres functions hit the contract documented in
docs/plans/sqlite-schema-inventory.md.

All tests use the `seeded_graph` fixture (defined in conftest.py) which
creates a fresh graph with 5 nodes + 4 edges + 0 embeddings per test,
isolated by ON DELETE CASCADE teardown.
"""

from __future__ import annotations

import json
from typing import Any, Dict


# ════════════════════════════════════════════════════════════════════
# get_nodes — pagination, ordering, type filter, JSONB unpacking
# ════════════════════════════════════════════════════════════════════


def test_get_nodes_returns_count_and_rows(seeded_graph):
    import repository_pg
    nodes, total = repository_pg.get_nodes(seeded_graph)
    assert total == 5
    assert len(nodes) == 5


def test_get_nodes_orders_by_name(seeded_graph):
    """database.get_nodes orders by name ASC — Postgres must match."""
    import repository_pg
    nodes, _ = repository_pg.get_nodes(seeded_graph)
    names = [n["name"] for n in nodes]
    assert names == sorted(names), f"not name-sorted: {names}"
    # Sanity: 'Alpha Pattern' should be first, 'Zebra Pattern' last.
    assert names[0] == "Alpha Pattern"
    assert names[-1] == "Zebra Pattern"


def test_get_nodes_filters_by_type(seeded_graph):
    import repository_pg
    tools, total = repository_pg.get_nodes(seeded_graph, node_type="tool")
    assert total == 2
    assert all(n["type"] == "tool" for n in tools)


def test_get_nodes_pagination(seeded_graph):
    import repository_pg
    page1, _ = repository_pg.get_nodes(seeded_graph, limit=2, offset=0)
    page2, _ = repository_pg.get_nodes(seeded_graph, limit=2, offset=2)
    assert len(page1) == 2 and len(page2) == 2
    assert {n["id"] for n in page1}.isdisjoint({n["id"] for n in page2})


def test_get_node_by_id_round_trips_jsonb(seeded_graph):
    """The JSONB unpacker must spread `scalars` and `attrs` into the
    flat dict shape SQLite returns. Specifically: scalars like
    `complexity` become top-level string keys, JSON blob fields like
    `behaviors` become JSON-encoded text (mirroring SQLite TEXT storage).
    """
    import repository_pg
    node = repository_pg.get_node_by_id(seeded_graph, "n1")
    assert node is not None
    # Scalar fields visible top-level
    assert node["complexity"] == "high"
    assert node["safety"] == "medium"
    assert node["token_cost"] == 100
    # JSON-blob fields visible top-level, encoded as TEXT JSON
    behaviors = json.loads(node["behaviors"])
    assert behaviors == ["b1"]
    # Standard columns still present
    assert node["type"] == "pattern"
    assert node["name"] == "Zebra Pattern"
    # Both JSONB containers must be GONE from the flat dict — leaking
    # them would mean callers see two versions of the same data.
    assert "attrs" not in node
    assert "scalars" not in node


def test_get_node_by_id_returns_none_for_missing(seeded_graph):
    import repository_pg
    assert repository_pg.get_node_by_id(seeded_graph, "does-not-exist") is None


# ════════════════════════════════════════════════════════════════════
# get_edges — DESC weight ordering, type filter, JSONB unpacking
# ════════════════════════════════════════════════════════════════════


def test_get_edges_returns_count_and_rows(seeded_graph):
    import repository_pg
    edges, total = repository_pg.get_edges(seeded_graph)
    assert total == 4
    assert len(edges) == 4


def test_get_edges_orders_by_weight_desc(seeded_graph):
    """database.get_edges orders by weight DESC."""
    import repository_pg
    edges, _ = repository_pg.get_edges(seeded_graph)
    weights = [e["weight"] for e in edges]
    assert weights == [0.9, 0.7, 0.5, 0.3], f"not weight-DESC: {weights}"


def test_get_edges_filters_by_type(seeded_graph):
    import repository_pg
    uses_edges, total = repository_pg.get_edges(seeded_graph, edge_type="uses")
    assert total == 2
    assert all(e["type"] == "uses" for e in uses_edges)


def test_get_edge_by_id_unpacks_attrs(seeded_graph):
    import repository_pg
    edge = repository_pg.get_edge_by_id(seeded_graph, "e1")
    assert edge is not None
    # synergy was in attrs JSONB; should be flat + JSON-encoded
    assert json.loads(edge["synergy"]) == "high"
    assert edge["from_node"] == "n1"
    assert edge["to_node"] == "n2"
    assert "attrs" not in edge


# ════════════════════════════════════════════════════════════════════
# search_nodes — ILIKE, allowed-field validation
# ════════════════════════════════════════════════════════════════════


def test_search_nodes_matches_name(seeded_graph):
    """'Zebra' appears only in n1's name and nowhere in any description,
    so the ILIKE must return exactly one row."""
    import repository_pg
    hits = repository_pg.search_nodes(seeded_graph, "Zebra")
    assert len(hits) == 1
    assert hits[0]["id"] == "n1"


def test_search_nodes_matches_description_case_insensitive(seeded_graph):
    """SQLite LIKE is case-sensitive; we use ILIKE so the cross-backend
    behaviour is consistent. Search for "keyword" (lower) should hit
    'description with KEYWORD' (mixed)."""
    import repository_pg
    hits = repository_pg.search_nodes(seeded_graph, "keyword")
    assert len(hits) == 1
    assert hits[0]["id"] == "n4"


def test_search_nodes_node_types_filter(seeded_graph):
    import repository_pg
    hits = repository_pg.search_nodes(
        seeded_graph, "tool",
        search_in=["name", "description"],
        node_types=["tool"],
    )
    assert all(h["type"] == "tool" for h in hits)


def test_search_nodes_rejects_bad_field(seeded_graph):
    """Defensive: the router may pass user-controlled field names. The
    repo must refuse anything not on the allowlist."""
    import pytest, repository_pg
    with pytest.raises(ValueError, match="search_in fields not allowed"):
        repository_pg.search_nodes(seeded_graph, "x", search_in=["bogus_col"])


# ════════════════════════════════════════════════════════════════════
# get_stats — exact shape from database.py
# ════════════════════════════════════════════════════════════════════


def test_get_stats_returns_full_shape(seeded_graph):
    import repository_pg
    stats = repository_pg.get_stats(seeded_graph)
    # Shape contract from docs/plans/sqlite-schema-inventory.md mirrors
    # database.get_stats:
    assert set(stats.keys()) == {"nodes", "edges", "most_connected"}
    assert set(stats["nodes"].keys()) == {"total", "by_type", "by_complexity"}
    assert set(stats["edges"].keys()) == {
        "total", "by_type", "avg_weight", "max_weight", "min_weight",
    }
    # Values
    assert stats["nodes"]["total"] == 5
    assert stats["nodes"]["by_type"]["pattern"] == 2
    assert stats["nodes"]["by_type"]["tool"] == 2
    assert stats["nodes"]["by_complexity"]["low"] == 2  # n2, n4
    assert stats["edges"]["total"] == 4
    assert stats["edges"]["max_weight"] == 0.9
    assert stats["edges"]["min_weight"] == 0.3
    # avg = (0.9+0.7+0.5+0.3)/4 = 0.6, rounded to 2 dp.
    assert stats["edges"]["avg_weight"] == 0.6
    # Most-connected: 5 entries max, ordered by total degree DESC.
    assert len(stats["most_connected"]) <= 5
    assert {"id", "name", "connections"} == set(stats["most_connected"][0].keys())


# ════════════════════════════════════════════════════════════════════
# embedding_repo_pg.upsert_embedding — idempotency
# ════════════════════════════════════════════════════════════════════


def _dummy_vec(dim: int, fill: float = 0.0) -> list[float]:
    """Quick 384-dim helper. fill controls a single non-zero slot via
    list(fill if i==0 else 0 for i in range(dim)) so dot-products differ."""
    return [fill] + [0.0] * (dim - 1)


def test_upsert_embedding_inserts_then_idempotent(seeded_graph):
    """Second upsert with the same content_hash + model_version must
    NOT create a new row — the UNIQUE index from 0001_baseline returns
    the existing row id."""
    import embedding_repo_pg, repository_pg
    # Get the graph_id for FK use
    from sqlalchemy import text
    from db_postgres import get_engine
    with get_engine().connect() as conn:
        gid = conn.execute(
            text("SELECT id FROM graphs WHERE slug = :s"),
            {"s": seeded_graph},
        ).scalar_one()

    vec = _dummy_vec(384, 1.0)
    first_id = embedding_repo_pg.upsert_embedding(
        str(gid), "node", "n1", vec, "hash-a", "minilm-v1",
    )
    second_id = embedding_repo_pg.upsert_embedding(
        str(gid), "node", "n1", vec, "hash-a", "minilm-v1",
    )
    assert first_id == second_id, (
        f"upsert was NOT idempotent: first={first_id}, second={second_id}"
    )


def test_upsert_different_hash_creates_new_row(seeded_graph):
    """Different content_hash → different row (re-embed after edit)."""
    import embedding_repo_pg
    from sqlalchemy import text
    from db_postgres import get_engine
    with get_engine().connect() as conn:
        gid = conn.execute(
            text("SELECT id FROM graphs WHERE slug = :s"),
            {"s": seeded_graph},
        ).scalar_one()

    id1 = embedding_repo_pg.upsert_embedding(
        str(gid), "node", "n2", _dummy_vec(384, 1.0), "hash-x", "minilm-v1",
    )
    id2 = embedding_repo_pg.upsert_embedding(
        str(gid), "node", "n2", _dummy_vec(384, 2.0), "hash-y", "minilm-v1",
    )
    assert id1 != id2


# ════════════════════════════════════════════════════════════════════
# embedding_repo_pg.fetch_similar — HNSW + cosine ordering
# ════════════════════════════════════════════════════════════════════


def test_fetch_similar_orders_by_cosine_distance(seeded_graph):
    """Closest vector should come first. Query [1, 0, 0, ...] against
    a corpus containing [1, 0, ...], [0, 1, 0, ...], [0, 0, 1, ...]
    must return the first as nearest neighbour.

    Also implicitly verifies the HNSW index is being consulted — the
    DB plan would seq-scan otherwise, but the result correctness is
    identical either way; this tests the answer, not the plan.
    """
    import embedding_repo_pg
    from sqlalchemy import text
    from db_postgres import get_engine
    with get_engine().connect() as conn:
        gid = conn.execute(
            text("SELECT id FROM graphs WHERE slug = :s"),
            {"s": seeded_graph},
        ).scalar_one()
    gid_str = str(gid)

    def vec_at(i: int) -> list[float]:
        v = [0.0] * 384
        v[i] = 1.0
        return v

    embedding_repo_pg.upsert_embedding(gid_str, "node", "n1", vec_at(0), "a", "v1")
    embedding_repo_pg.upsert_embedding(gid_str, "node", "n2", vec_at(1), "b", "v1")
    embedding_repo_pg.upsert_embedding(gid_str, "node", "n3", vec_at(2), "c", "v1")

    results = embedding_repo_pg.fetch_similar(gid_str, vec_at(0), limit=3)
    assert results[0]["entity_id"] == "n1", (
        f"expected n1 closest to query, got {results[0]['entity_id']}"
    )
    # Returned dict shape
    for r in results:
        assert set(r.keys()) == {
            "id", "entity_kind", "entity_id", "model_version", "distance",
        }
    # Distances must be monotonically non-decreasing.
    distances = [r["distance"] for r in results]
    assert distances == sorted(distances), f"distances not sorted: {distances}"


def test_fetch_similar_filters_by_entity_kind(seeded_graph):
    """entity_kind filter must restrict results to that kind only."""
    import embedding_repo_pg
    from sqlalchemy import text
    from db_postgres import get_engine
    with get_engine().connect() as conn:
        gid = conn.execute(
            text("SELECT id FROM graphs WHERE slug = :s"),
            {"s": seeded_graph},
        ).scalar_one()
    gid_str = str(gid)

    vec = _dummy_vec(384, 1.0)
    embedding_repo_pg.upsert_embedding(gid_str, "node", "n1", vec, "h1", "v1")
    embedding_repo_pg.upsert_embedding(gid_str, "edge", "e1", vec, "h2", "v1")
    embedding_repo_pg.upsert_embedding(gid_str, "chunk", "c1", vec, "h3", "v1")

    nodes_only = embedding_repo_pg.fetch_similar(
        gid_str, vec, limit=10, entity_kind="node",
    )
    assert all(r["entity_kind"] == "node" for r in nodes_only)
    assert len(nodes_only) == 1
