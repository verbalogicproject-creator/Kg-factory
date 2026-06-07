"""One-shot embedder: write the integrated graph's node embeddings into
the sqlite-vec vec_embeddings table.

Companion to cli_embed_corpus.py (which targets pgvector). This script
exists so the Termux-stability follow-up can land without touching
cli_embed_corpus.py's interface — we can fold this into that script
later via a --target=sqlite_vec flag.

Usage:
    python3 backend/cli_embed_corpus_sqlite_vec.py [--provider local_hash]
                                                    [--force]
                                                    [--graph SLUG]

Default provider is whatever KG_EMBEDDING_PROVIDER resolves to. --force
re-embeds even if a row with the same content_hash already exists
(otherwise the run is idempotent and skips already-embedded nodes).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

# Make backend/ importable when run as a script
sys.path.insert(0, str(Path(__file__).resolve().parent))

import database  # noqa: E402
import provider_router  # noqa: E402
import embedding_repo_sqlite_vec as vec_repo  # noqa: E402
from kg_intelligence import node_rag_text, content_hash  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider", default=None,
        help="Embedding provider id (default = KG_EMBEDDING_PROVIDER env)",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Re-embed even if a matching content_hash exists",
    )
    parser.add_argument(
        "--graph", default=None,
        help="Graph slug for the graph_id field (default = no scoping)",
    )
    parser.add_argument(
        "--limit", type=int, default=10000,
        help="Max nodes to fetch from the graph",
    )
    args = parser.parse_args()

    if not database.vec_extension_available():
        print(
            "ERROR: sqlite-vec extension not loadable. "
            "Confirm backend/extensions/vec0(.so) exists.",
            file=sys.stderr,
        )
        return 2

    provider = provider_router.get_embedding_provider(args.provider)
    print(
        f"[embed-sqlite-vec] provider={provider.provider_id} "
        f"model={getattr(provider, 'model_id', '?')} "
        f"force={args.force} graph={args.graph!r}"
    )

    nodes, _ = database.get_nodes(limit=args.limit)
    print(f"[embed-sqlite-vec] {len(nodes)} candidate nodes")

    conn = database.get_connection()
    try:
        before = vec_repo.count_embeddings(conn, graph_id=args.graph)
        print(f"[embed-sqlite-vec] vec_embeddings_meta before: {before}")

        start = time.time()
        written = 0
        skipped = 0
        for i, node in enumerate(nodes, start=1):
            text = node_rag_text(node)
            chash = content_hash(text)

            if not args.force:
                row = conn.execute(
                    "SELECT rowid FROM vec_embeddings_meta "
                    "WHERE entity_kind=? AND entity_id=? "
                    "  AND content_hash=? AND model_version=?",
                    ("node", node["id"], chash, provider.provider_id),
                ).fetchone()
                if row is not None:
                    skipped += 1
                    continue

            vec = provider.embed_one(text, purpose="document")
            vec_repo.upsert_embedding(
                conn,
                graph_id=args.graph,
                entity_kind="node",
                entity_id=node["id"],
                vector=vec,
                content_hash=chash,
                model_version=provider.provider_id,
            )
            written += 1

            if i % 32 == 0 or i == len(nodes):
                elapsed = time.time() - start
                rate = written / elapsed if elapsed else 0
                eta = (len(nodes) - i) / rate if rate else 0
                print(
                    f"[embed-sqlite-vec] {i}/{len(nodes)} "
                    f"(written={written} skipped={skipped} "
                    f"{rate:.1f}/s ETA {eta:.0f}s)"
                )

        elapsed = time.time() - start
        after = vec_repo.count_embeddings(conn, graph_id=args.graph)
        print(
            f"[embed-sqlite-vec] DONE written={written} skipped={skipped} "
            f"elapsed={elapsed:.1f}s total_now={after}"
        )
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
