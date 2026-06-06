"""Postgres embeddings repository.

Introduced in Commit 4 of the Postgres+pgvector+G6+SAG cycle.

This module owns the two operations the rest of the cycle needs:

1. `upsert_embedding` — idempotent insert keyed by
   (entity_kind, entity_id, content_hash, model_version). Mirrors the
   `ix_embeddings_dedup` UNIQUE index defined in 0001_baseline.
   Commit 7 (rag_query rewrite + cli_embed_corpus.py --resume) calls
   this on every chunk; idempotency is what makes --resume safe.

2. `fetch_similar` — HNSW-backed cosine similarity query. Returns
   ordered nearest neighbours. This is the replacement for the O(n)
   Python loop in kg_intelligence.rag_query that Red Team #1
   identified as the highest-score failure mode (RAM bomb on
   web-components dataset).

The vector dimension (384, MiniLM) is enforced at the schema level by
0001_baseline.py — passing a wrong-dimension vector will raise
psycopg.errors.DataError, not silently misembed.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import text

from db_postgres import get_engine


def _vector_literal(vector: Sequence[float]) -> str:
    """pgvector accepts the textual `[v1,v2,...]` form on insert; using
    the literal form means we don't need register_vector() to be active
    for INSERT (only for SELECT round-tripping)."""
    return "[" + ",".join(repr(float(v)) for v in vector) + "]"


def upsert_embedding(
    graph_id: Optional[str],
    entity_kind: str,
    entity_id: str,
    vector: Sequence[float],
    content_hash: str,
    model_version: str,
) -> int:
    """Insert (or skip if duplicate) one embedding row. Returns the row id.

    Idempotency: relies on the UNIQUE index on
    (entity_kind, entity_id, content_hash, model_version). The
    ON CONFLICT DO NOTHING ... RETURNING id pattern returns NULL on
    conflict, in which case we fetch the existing id.
    """
    engine = get_engine()
    vec_literal = _vector_literal(vector)
    with engine.begin() as conn:
        # INSERT, returning id if newly inserted.
        row = conn.execute(
            text(
                f"""
                INSERT INTO embeddings
                    (graph_id, entity_kind, entity_id, vector,
                     content_hash, model_version)
                VALUES
                    (:graph_id, :entity_kind, :entity_id,
                     '{vec_literal}'::vector,
                     :content_hash, :model_version)
                ON CONFLICT (entity_kind, entity_id, content_hash, model_version)
                DO NOTHING
                RETURNING id
                """
            ),
            {
                "graph_id": graph_id,
                "entity_kind": entity_kind,
                "entity_id": entity_id,
                "content_hash": content_hash,
                "model_version": model_version,
            },
        ).fetchone()
        if row is not None:
            return int(row[0])

        # ON CONFLICT path — look up the existing row id.
        existing = conn.execute(
            text(
                """
                SELECT id FROM embeddings
                WHERE entity_kind = :entity_kind
                  AND entity_id = :entity_id
                  AND content_hash = :content_hash
                  AND model_version = :model_version
                """
            ),
            {
                "entity_kind": entity_kind,
                "entity_id": entity_id,
                "content_hash": content_hash,
                "model_version": model_version,
            },
        ).fetchone()
        if existing is None:
            raise RuntimeError(
                "ON CONFLICT path with no existing row — schema integrity "
                "violation (dedup index missing or DB corruption)."
            )
        return int(existing[0])


def fetch_similar(
    graph_id: Optional[str],
    query_vector: Sequence[float],
    limit: int = 10,
    entity_kind: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """HNSW-backed nearest-neighbour search by cosine distance.

    Returns list of dicts: {id, entity_kind, entity_id, distance, model_version}.
    Lower distance = more similar (cosine distance, range [0, 2]).

    The HNSW index is consulted automatically by the planner when the
    `<=>` operator is used; this query DOES NOT do a seq-scan even
    against the 1770-node web-components dataset.
    """
    vec_literal = _vector_literal(query_vector)

    where_parts = []
    params: Dict[str, Any] = {"limit": limit}
    if graph_id is not None:
        where_parts.append("graph_id = :graph_id")
        params["graph_id"] = graph_id
    if entity_kind is not None:
        where_parts.append("entity_kind = :entity_kind")
        params["entity_kind"] = entity_kind
    where_clause = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"""
                SELECT id, entity_kind, entity_id, model_version,
                       vector <=> '{vec_literal}'::vector AS distance
                FROM embeddings
                {where_clause}
                ORDER BY vector <=> '{vec_literal}'::vector
                LIMIT :limit
                """
            ),
            params,
        ).fetchall()

    return [
        {
            "id": int(r[0]),
            "entity_kind": r[1],
            "entity_id": r[2],
            "model_version": r[3],
            "distance": float(r[4]),
        }
        for r in rows
    ]
