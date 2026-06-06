"""Commit 7 tests — RAM guard + named-constants refactor.

The RAM guard is the central safety mechanism of the cycle. These
tests verify:

  * Constants are exposed at module level (LEXICAL_WEIGHT explicit = 0.0)
  * RagGuardError fires when KG_PERSISTENCE_BACKEND != 'sqlite'
  * RagGuardError fires when node_count > NODE_COUNT_GUARD even on sqlite
  * RagGuardError does NOT fire on small sqlite graphs (legacy path)
  * The score formula uses named constants (not magic 8.0 / 0.35 / 0.5)
"""

from __future__ import annotations

import inspect


def test_constants_are_exposed_at_module_level():
    """Constants must be importable so callers (and tests) reason about
    them without re-reading source. Magic numbers in the body of
    rag_query would defeat the whole point of hoisting them."""
    import kg_intelligence as ki
    assert ki.SEMANTIC_WEIGHT == 8.0
    assert ki.LEXICAL_WEIGHT == 0.0, (
        "LEXICAL_WEIGHT must be explicit 0.0 — Outside-the-Box blind "
        "spot 2 (silent semantic*8.0 + 0 formula)"
    )
    assert ki.EXPANSION_ANCHOR_WEIGHT == 0.35
    assert ki.EXPANSION_EDGE_WEIGHT == 1.0
    assert ki.EXPANSION_LEXICAL_WEIGHT == 0.5
    assert ki.NODE_COUNT_GUARD == 500


def test_lexical_weight_is_zero():
    """Explicit gate so an accidental edit of LEXICAL_WEIGHT > 0 in the
    sqlite path would still need a synchronized constant flip — making
    the change auditable in git blame."""
    import kg_intelligence as ki
    assert ki.LEXICAL_WEIGHT == 0.0


def test_score_formula_uses_constants_not_literals():
    """Guard: the rag_query body must reference the named constants,
    not the literal numbers — so changing the weight is one constant
    edit, not a hunt-and-replace through the file."""
    import kg_intelligence as ki
    src = inspect.getsource(ki.rag_query)
    # Magic-number check: the legacy '8.0' and '0.35' literals should
    # NOT appear in the rag_query body any more (constants used instead).
    assert "* 8.0" not in src, (
        "rag_query still uses literal 8.0 instead of SEMANTIC_WEIGHT"
    )
    assert "* 0.35" not in src, (
        "rag_query still uses literal 0.35 instead of EXPANSION_ANCHOR_WEIGHT"
    )
    # The constants themselves should be referenced.
    assert "SEMANTIC_WEIGHT" in src
    assert "LEXICAL_WEIGHT" in src
    assert "EXPANSION_ANCHOR_WEIGHT" in src


def test_ram_guard_refuses_under_postgres_backend(monkeypatch):
    """When KG_PERSISTENCE_BACKEND=postgres, the legacy O(n) loop must
    refuse to run — callers MUST go through the HNSW path instead."""
    import kg_intelligence as ki

    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "postgres")
    reason = ki._rag_ram_guard_active(node_count=10)
    assert reason is not None
    assert "postgres" in reason.lower()


def test_ram_guard_refuses_under_dual_backend(monkeypatch):
    """dual mode also reads from Postgres — the legacy path must NOT
    run."""
    import kg_intelligence as ki
    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "dual")
    reason = ki._rag_ram_guard_active(node_count=10)
    assert reason is not None


def test_ram_guard_refuses_on_huge_sqlite_graph(monkeypatch):
    """Even on sqlite, the per-node ONNX inference OOMs the device
    at scale. Threshold is 500 nodes per cycle plan."""
    import kg_intelligence as ki
    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "sqlite")
    reason = ki._rag_ram_guard_active(node_count=1770)  # web-components
    assert reason is not None
    assert "1770" in reason


def test_ram_guard_allows_small_sqlite_graph(monkeypatch):
    """Tiny sqlite graphs are fine — legacy path is acceptable."""
    import kg_intelligence as ki
    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "sqlite")
    reason = ki._rag_ram_guard_active(node_count=10)
    assert reason is None


def test_ram_guard_allows_500_exactly(monkeypatch):
    """500 is the threshold; > NODE_COUNT_GUARD trips it. The boundary
    is documented behavior."""
    import kg_intelligence as ki
    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "sqlite")
    assert ki._rag_ram_guard_active(node_count=500) is None
    assert ki._rag_ram_guard_active(node_count=501) is not None


def test_rag_query_raises_RagGuardError_under_postgres(monkeypatch):
    """End-to-end: rag_query under KG_PERSISTENCE_BACKEND=postgres
    raises RagGuardError BEFORE entering the loop. The exception type
    is distinct so /api/rag/query can return 503-equivalent diagnostics
    rather than a generic 500."""
    import kg_intelligence as ki
    import pytest

    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "postgres")
    # rag_query reads nodes via database — call inside the guard before
    # any embedding/loop work happens.
    with pytest.raises(ki.RagGuardError, match="postgres"):
        ki.rag_query("any query")


def test_rag_query_coverage_includes_overlay_node_ids(monkeypatch, seeded_graph):
    """The coverage dict must include the new overlay_node_ids /
    expanded_ids / edge_ids fields plus retrieval_path and
    embedding_provider_chain. Run rag_query against the sqlite path
    with a small graph (under the RAM guard threshold) to exercise it.

    Skips if no OnnxEmbeddingProvider is available (we don't want to
    couple this test to ONNX file presence)."""
    import kg_intelligence as ki
    import provider_router

    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", "sqlite")

    onnx = next(
        (p for p in provider_router.embedding_providers().values()
         if isinstance(p, provider_router.OnnxEmbeddingProvider)),
        None,
    )
    if onnx is None:
        import pytest
        pytest.skip("No OnnxEmbeddingProvider — coverage shape test depends "
                    "on a working embed call")

    # SQLite has been wiped by seeded_graph dependencies; the rag_query
    # tolerates 0-node results.
    result = ki.rag_query("anything", limit=3)
    cov = result["coverage"]
    for required in (
        "overlay_node_ids", "expanded_ids", "edge_ids",
        "retrieval_path", "embedding_provider_chain", "scoring_weights",
    ):
        assert required in cov, f"coverage missing required field: {required}"
    assert cov["retrieval_path"] == "in_process_loop"
    assert isinstance(cov["scoring_weights"], dict)
    assert cov["scoring_weights"]["lexical"] == 0.0
