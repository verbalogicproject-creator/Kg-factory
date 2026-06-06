"""Pre-embed corpus into the Postgres embeddings table.

Introduced in Commit 7 of the cycle. Closes Red Team #2 (score 9/10):
Android can kill the multi-hour embed mid-run, so we MUST resume from
a known checkpoint rather than re-embedding everything.

Resume strategy: each successful (entity_kind, entity_id, content_hash,
model_version) write hits the `ix_embeddings_dedup` UNIQUE index from
0001_baseline. The next invocation just skips rows that are already
present — no separate checkpoint file needed, since the embeddings
table IS the checkpoint.

The `--resume` flag (which is now the default) makes this idempotent
behavior explicit; `--force` disables the skip so callers can re-embed
when the model version changes.

Usage:
  python3 backend/cli_embed_corpus.py --graph web-components
  python3 backend/cli_embed_corpus.py --graph web-components --resume   # default
  python3 backend/cli_embed_corpus.py --graph web-components --force    # re-embed all
  python3 backend/cli_embed_corpus.py --graph web-components --batch-size 64
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import List, Tuple

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))


def _resolve_graph_id(graph_slug: str) -> str:
    from sqlalchemy import text
    from db_postgres import get_engine
    with get_engine().connect() as conn:
        row = conn.execute(
            text("SELECT id FROM graphs WHERE slug = :slug"),
            {"slug": graph_slug},
        ).fetchone()
    if row is None:
        raise SystemExit(
            f"No graph registered with slug={graph_slug!r}. Run "
            f"import_sqlite_to_postgres.py first."
        )
    return str(row[0])


def _fetch_pending_nodes(
    graph_id: str, model_version: str, resume: bool,
) -> List[Tuple[str, str]]:
    """Return [(node_id, text), ...] for nodes that still need embedding.

    When `resume` is True, nodes whose (entity_kind='node', entity_id,
    content_hash, model_version) tuple is already present in embeddings
    are filtered out (the dedup index lets us LEFT JOIN cheaply).
    """
    from sqlalchemy import text
    from db_postgres import get_engine
    from kg_intelligence import node_rag_text, content_hash

    with get_engine().connect() as conn:
        rows = conn.execute(
            text(
                "SELECT id, type, name, description, attrs, scalars "
                "FROM nodes WHERE graph_id = :gid"
            ),
            {"gid": graph_id},
        ).fetchall()

    pending: List[Tuple[str, str, str]] = []
    for row in rows:
        node = dict(row._mapping)
        # node_rag_text expects the flattened SQLite-shape — repack
        # attrs JSONB into top-level keys via repository_pg helper.
        from repository_pg import _node_row_to_dict
        flat = _node_row_to_dict(row)
        text_blob = node_rag_text(flat)
        pending.append((node["id"], text_blob, content_hash(text_blob)))

    if not resume:
        return [(nid, t) for nid, t, _ in pending]

    # Filter out hashes already in embeddings.
    from sqlalchemy import text as sql_text
    with get_engine().connect() as conn:
        existing = conn.execute(
            sql_text(
                "SELECT entity_id, content_hash FROM embeddings "
                "WHERE entity_kind = 'node' "
                "  AND model_version = :mv "
                "  AND graph_id = :gid"
            ),
            {"mv": model_version, "gid": graph_id},
        ).fetchall()
    done = {(r[0], r[1]) for r in existing}

    remaining = [
        (nid, blob)
        for (nid, blob, h) in pending
        if (nid, h) not in done
    ]
    return remaining


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", required=True,
                        help="Graph slug (e.g. 'web-components')")
    parser.add_argument("--provider", default=None,
                        help="Embedding provider id; default = router default")
    parser.add_argument("--model-version", default="minilm-v1",
                        help="Embedding model version tag (default minilm-v1)")
    parser.add_argument("--batch-size", type=int, default=32,
                        help="Provider.embed batch size (default 32)")
    parser.add_argument("--resume", action="store_true", default=True,
                        help="Skip already-embedded nodes (default)")
    parser.add_argument("--force", dest="resume", action="store_false",
                        help="Re-embed all nodes regardless of dedup index")
    args = parser.parse_args(argv)

    import provider_router
    import embedding_repo_pg

    graph_id = _resolve_graph_id(args.graph)
    pending = _fetch_pending_nodes(
        graph_id=graph_id,
        model_version=args.model_version,
        resume=args.resume,
    )

    if not pending:
        print(f"[embed-corpus] graph={args.graph!r}: 0 nodes pending — done.")
        return 0

    provider = provider_router.get_embedding_provider(args.provider)
    print(
        f"[embed-corpus] graph={args.graph!r} provider={provider.provider_id} "
        f"model={provider.model_id} dim={provider.dimensions} "
        f"pending={len(pending)} batch={args.batch_size}"
    )

    written = 0
    skipped = 0
    started = time.time()

    # Batched embed + write. The for-loop iterates in batch chunks so
    # the embed call amortizes model load across the whole batch, then
    # writes hit the UNIQUE-index dedup path so duplicates are no-ops.
    for start in range(0, len(pending), args.batch_size):
        chunk = pending[start:start + args.batch_size]
        texts = [t for _, t in chunk]
        vectors = provider.embed(texts, purpose="document")
        from kg_intelligence import content_hash
        for (entity_id, text_blob), vec in zip(chunk, vectors):
            row_id = embedding_repo_pg.upsert_embedding(
                graph_id=graph_id,
                entity_kind="node",
                entity_id=entity_id,
                vector=vec,
                content_hash=content_hash(text_blob),
                model_version=args.model_version,
            )
            if row_id is not None:
                written += 1
            else:
                skipped += 1
        # Per-batch progress line — visible if the process is being
        # tail -f'd, useful for the Android-kill-during-multi-hour-embed
        # forensic.
        elapsed = time.time() - started
        rate = (written + skipped) / max(elapsed, 0.001)
        remaining = len(pending) - written - skipped
        eta = remaining / max(rate, 0.001)
        print(
            f"[embed-corpus] {written + skipped}/{len(pending)} "
            f"({rate:.1f}/s, ETA {eta:.0f}s)",
            flush=True,
        )

    elapsed = time.time() - started
    print(
        f"[embed-corpus] DONE graph={args.graph!r} "
        f"written={written} skipped={skipped} elapsed={elapsed:.1f}s"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
