"""SQLite + sqlite-vec embeddings repository.

Introduced in the Termux-stability follow-up to the Postgres+pgvector+G6+SAG
cycle. Mirrors the interface of `embedding_repo_pg.py` (upsert_embedding,
fetch_similar) so the repository_router can swap backends without callers
caring.

Why this module exists:
    Postgres-in-proot was burning the phone. pgvector's HNSW build SIGILLs
    on Cortex-A715, so PG had to live in a proot-distro Ubuntu container.
    Container overhead + PG syscall amplification + uvicorn worker
    duplication = OOM cascade. See docs/plans/termux-stability.md.

    sqlite-vec ships an `android-aarch64` loadable extension that runs
    natively in Termux's SQLite. C-speed cosine/L2/L1 distance ops, a
    `vec0` virtual table for KNN. Stores in our existing `integrated-kg.db`,
    no separate process needed.

Storage layout:
    Two tables joined by rowid:

    - `vec_embeddings` (vec0 virtual table) — just the FLOAT[N] vector.
      vec0 picks rowids; we use those as the join key.

    - `vec_embeddings_meta` — graph_id, entity_kind, entity_id,
      content_hash, model_version. UNIQUE index on the dedup tuple
      mirrors pgvector's `ix_embeddings_dedup`.

    Two tables instead of one because vec0's "auxiliary columns" (the `+`
    prefix syntax) don't support UNIQUE constraints. A vanilla SQLite
    table next to it does — same dedup semantics, same idempotent
    --resume behaviour.

Loading the extension:
    Caller passes a sqlite3.Connection that has already had
    `enable_load_extension(True)` + `load_extension('extensions/vec0')`
    applied. The wiring lives in `database.py:get_connection()` (added
    in the same change) so every connection in the process is vec-aware.
"""

from __future__ import annotations

import hashlib
import sqlite3
import struct
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

# Path to the loadable extension. database.py reuses this so there's one
# source of truth for where vec0.so lives.
VEC0_EXTENSION_PATH = str(
    Path(__file__).resolve().parent / "extensions" / "vec0"
)


# ────────────────────────────────────────────────────────────────────
# Vector serialization
# ────────────────────────────────────────────────────────────────────


def _vector_to_blob(vector: Sequence[float]) -> bytes:
    """Pack a Python sequence of floats into the little-endian float32 blob
    format sqlite-vec expects. Same wire format the .so reads when calling
    vec_distance_cosine() or the MATCH operator."""
    return struct.pack(f"<{len(vector)}f", *(float(v) for v in vector))


def _blob_to_vector(blob: bytes) -> List[float]:
    """Inverse of _vector_to_blob. Only used by callers that want to
    inspect a stored vector (e.g. parity-drift logging)."""
    n = len(blob) // 4
    return list(struct.unpack(f"<{n}f", blob))


# ────────────────────────────────────────────────────────────────────
# Schema bootstrap
# ────────────────────────────────────────────────────────────────────


def ensure_schema(conn: sqlite3.Connection, dim: int = 384) -> None:
    """Idempotently create the vec0 virtual table + metadata sidecar.

    Called from database.py:init_graph_schema() on every connection-open
    so a fresh SQLite file gets the tables on first run. dim defaults to
    384 (MiniLM-v1 — matches the pgvector schema in 0001_baseline).
    Changing dim mid-flight breaks already-stored vectors; this is by
    design and matches pgvector's behaviour.
    """
    cur = conn.cursor()
    cur.execute(
        f"CREATE VIRTUAL TABLE IF NOT EXISTS vec_embeddings "
        f"USING vec0(embedding FLOAT[{dim}])"
    )
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS vec_embeddings_meta (
            rowid INTEGER PRIMARY KEY,
            graph_id TEXT,
            entity_kind TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            model_version TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ix_vec_meta_dedup
            ON vec_embeddings_meta(entity_kind, entity_id, content_hash, model_version);
        CREATE INDEX IF NOT EXISTS ix_vec_meta_graph_entity
            ON vec_embeddings_meta(graph_id, entity_kind, entity_id);
        """
    )
    conn.commit()


# ────────────────────────────────────────────────────────────────────
# Public API — mirrors embedding_repo_pg.py
# ────────────────────────────────────────────────────────────────────


def upsert_embedding(
    conn: sqlite3.Connection,
    graph_id: Optional[str],
    entity_kind: str,
    entity_id: str,
    vector: Sequence[float],
    content_hash: str,
    model_version: str,
) -> int:
    """Insert (or skip if duplicate) one embedding row. Returns the rowid.

    Idempotency via the UNIQUE index on
    (entity_kind, entity_id, content_hash, model_version) — same dedup key
    as `embedding_repo_pg.upsert_embedding`. The two-table layout means we
    have to check meta first; a pre-existing meta row short-circuits both
    inserts so we don't waste a vec0 row that nothing references.
    """
    cur = conn.cursor()

    existing = cur.execute(
        """
        SELECT rowid FROM vec_embeddings_meta
        WHERE entity_kind = ? AND entity_id = ?
          AND content_hash = ? AND model_version = ?
        """,
        (entity_kind, entity_id, content_hash, model_version),
    ).fetchone()
    if existing is not None:
        return int(existing[0])

    blob = _vector_to_blob(vector)
    cur.execute(
        "INSERT INTO vec_embeddings(embedding) VALUES (?)",
        (blob,),
    )
    new_rowid = int(cur.lastrowid)

    cur.execute(
        """
        INSERT INTO vec_embeddings_meta
            (rowid, graph_id, entity_kind, entity_id,
             content_hash, model_version)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (new_rowid, graph_id, entity_kind, entity_id,
         content_hash, model_version),
    )
    conn.commit()
    return new_rowid


def fetch_similar(
    conn: sqlite3.Connection,
    graph_id: Optional[str],
    query_vector: Sequence[float],
    limit: int = 10,
    entity_kind: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """sqlite-vec MATCH-backed nearest-neighbour search by cosine distance.

    Returns the same shape as embedding_repo_pg.fetch_similar:
        [{id, entity_kind, entity_id, distance, model_version}, ...]
    sorted by ascending distance (0.0 = identical, 2.0 = opposite).

    vec0's MATCH operator does a brute-force scan in C — perfect up to
    ~10k vectors. Beyond that we'd reach for an ANN index (the v0.1.x
    series doesn't ship one yet; vec0.1.x is brute-force-only). For the
    sub-2000-node graphs we work with, this is faster than HNSW after
    you account for HNSW build cost.

    Filtering (graph_id, entity_kind) happens after MATCH because vec0's
    KNN operator wants `LIMIT` to be the constraint. We over-fetch by
    a small multiplier when filters are tight, then trim.
    """
    blob = _vector_to_blob(query_vector)

    # Over-fetch to give post-MATCH filters something to work with.
    # 4x is a reasonable hedge for small graphs; for large graphs the
    # multiplier matters less because the filter is rarely the bottleneck.
    overfetch_factor = 4 if (graph_id or entity_kind) else 1
    knn_limit = limit * overfetch_factor

    where_clauses = []
    params: List[Any] = [blob, knn_limit]
    if graph_id is not None:
        where_clauses.append("m.graph_id = ?")
        params.append(graph_id)
    if entity_kind is not None:
        where_clauses.append("m.entity_kind = ?")
        params.append(entity_kind)
    filter_sql = ""
    if where_clauses:
        filter_sql = "WHERE " + " AND ".join(where_clauses)

    params.append(limit)  # final SELECT LIMIT

    cur = conn.cursor()
    rows = cur.execute(
        f"""
        WITH ranked AS (
            SELECT rowid, distance
            FROM vec_embeddings
            WHERE embedding MATCH ? AND k = ?
        )
        SELECT r.rowid AS id,
               m.entity_kind, m.entity_id, m.model_version,
               r.distance
        FROM ranked r
        JOIN vec_embeddings_meta m ON m.rowid = r.rowid
        {filter_sql}
        ORDER BY r.distance
        LIMIT ?
        """,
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


# ────────────────────────────────────────────────────────────────────
# Diagnostics
# ────────────────────────────────────────────────────────────────────


def vec_version(conn: sqlite3.Connection) -> str:
    """Return the loaded vec extension version. Useful for the /api/health
    endpoint and the start-backend.sh preflight."""
    row = conn.execute("SELECT vec_version()").fetchone()
    return str(row[0]) if row else "unknown"


def count_embeddings(
    conn: sqlite3.Connection, graph_id: Optional[str] = None
) -> int:
    """Count stored vectors. Used by cli_embed_corpus --resume to compute
    `pending = total_nodes - already_embedded`."""
    if graph_id is None:
        row = conn.execute(
            "SELECT COUNT(*) FROM vec_embeddings_meta"
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT COUNT(*) FROM vec_embeddings_meta WHERE graph_id = ?",
            (graph_id,),
        ).fetchone()
    return int(row[0]) if row else 0


def content_hash_for_text(text: str) -> str:
    """sha256 of the text — matches the hash convention used by
    embedding_repo_pg + cli_embed_corpus. Surfaced here so callers don't
    need to know the hash algorithm."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
