"""Smoke tests for the Commit 2 Postgres/embedding/backend_mode fixtures.

These are *scaffold smoke* tests — they only verify the fixtures
themselves work, not any cycle-feature code (that lands in Commits 3+).
They auto-skip if Postgres or ONNX MiniLM isn't available, so the
suite stays portable.
"""

from __future__ import annotations

import os


def test_tmp_postgres_yields_usable_url(tmp_postgres):
    """tmp_postgres should yield a connection URL that we can actually
    use, with the vector extension already loaded on the test DB."""
    import psycopg

    assert tmp_postgres.startswith("postgresql://")
    conn = psycopg.connect(tmp_postgres)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT extname, extversion FROM pg_extension "
                "WHERE extname = 'vector';"
            )
            row = cur.fetchone()
            assert row is not None, "vector extension not loaded on test DB"
            assert row[0] == "vector"
    finally:
        conn.close()


def test_tmp_postgres_can_create_vector_column(tmp_postgres):
    """Sanity: the HNSW-supporting cluster from PREREQ-B should accept
    vector type columns and HNSW index creation."""
    import psycopg

    conn = psycopg.connect(tmp_postgres, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE scaffold (id int, v vector(3));"
                "INSERT INTO scaffold VALUES (1, '[1,2,3]'), (2, '[4,5,6]');"
                "CREATE INDEX ON scaffold USING hnsw (v vector_cosine_ops);"
            )
            cur.execute("SELECT id FROM scaffold ORDER BY v <-> '[1,1,1]';")
            ids = [r[0] for r in cur.fetchall()]
            assert ids == [1, 2]
    finally:
        conn.close()


def test_embed_provider_stub_returns_vectors(embed_provider_stub):
    """embed_provider_stub should yield a provider whose embed() returns
    list-of-list-of-float vectors of consistent dimension."""
    vectors = embed_provider_stub.embed(["hello world", "lorem ipsum"])
    assert isinstance(vectors, list)
    assert len(vectors) == 2
    assert all(isinstance(v, list) for v in vectors)
    assert all(isinstance(x, float) for x in vectors[0])
    # All vectors should share a dimension
    assert len(vectors[0]) == len(vectors[1])
    assert len(vectors[0]) > 0


def test_embed_provider_stub_is_deterministic(embed_provider_stub):
    """ONNX MiniLM is a frozen feedforward model — same input must yield
    the same vector. This also exercises the cache hit path."""
    v1 = embed_provider_stub.embed(["determinism check"])[0]
    v2 = embed_provider_stub.embed(["determinism check"])[0]
    assert v1 == v2


def test_backend_mode_parametrizes_env(backend_mode):
    """The backend_mode fixture must set KG_PERSISTENCE_BACKEND for the
    test. Each test that consumes it runs 3x — once per mode.

    For postgres/dual modes, DATABASE_URL must also be set to the test DB.
    """
    assert backend_mode in {"sqlite", "postgres", "dual"}
    assert os.environ["KG_PERSISTENCE_BACKEND"] == backend_mode
    if backend_mode in {"postgres", "dual"}:
        assert os.environ.get("DATABASE_URL", "").startswith("postgresql://")
