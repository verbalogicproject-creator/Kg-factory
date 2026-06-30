"""portfolio-recall ingest — load ~/projects/portfolio/*.md into NLKE memory.

UPGRADE 3 of lazy-coalescing-abelson Cycle 1 amendment (case study §5.3).

Why this exists:
- Atlas knows about its own KIND library (~31 specs) via list_kinds.
- Atlas knows about its own session via query_focus/recent commands.
- Atlas did NOT know about the architect's wider portfolio (~18 docs of decisions,
  drift findings, cross-project completion maps) — the asymmetry UPGRADE 3 closes.

How it works:
- Walks ~/projects/portfolio/*.md (idempotent — re-run picks up new/changed docs).
- For each doc, calls /api/nlke/memory/store_episode with metadata.domain =
  "architect-portfolio" so the persona-tool handler can post-filter recall results
  by domain.
- One episode per doc (granularity choice — could chunk by ## section if recall
  quality is poor; chunk-mode is a deferred refinement).

Substrate-honest note: NLKE's recall() doesn't natively filter by metadata domain.
Stuffing domain into metadata + post-filtering in the persona-tool handler is the
simpler path than extending the bridge. If recall noise becomes a problem, the next
move is to add a `domain` parameter to nlke_bridge.recall(); for now, post-filter
suffices for an 18-doc corpus.
"""
from __future__ import annotations

import os
import sys
import json
import hashlib
from pathlib import Path
from urllib import request as urlrequest

KGF_BACKEND = os.environ.get("KGF_BACKEND_URL", "http://127.0.0.1:8000")
PORTFOLIO_DIR = Path.home() / "projects" / "portfolio"
SESSION_ID = "portfolio-ingest-2026-06-30"
DOMAIN = "architect-portfolio"

# Bootstrap agent key — Day 0 substrate probe confirmed this is the bootstrap path.
AGENT_KEY_FILE = Path(__file__).parent.parent.parent / "backend" / ".sag-bootstrap-key"


def _agent_key() -> str:
    if not AGENT_KEY_FILE.exists():
        raise RuntimeError(f"agent key not found at {AGENT_KEY_FILE}")
    return AGENT_KEY_FILE.read_text(encoding="utf-8").strip()


def _post(path: str, body: dict) -> dict:
    """Tiny stdlib HTTP poster — no extra deps required."""
    url = f"{KGF_BACKEND}{path}"
    data = json.dumps(body).encode("utf-8")
    req = urlrequest.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "X-Agent-Key": _agent_key(),
        },
        method="POST",
    )
    with urlrequest.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ingest_one(path: Path) -> tuple[str, str]:
    """Store one doc as an NLKE episode. Returns (episode_id, content_hash).

    Content hash is stuffed in metadata so a future incremental-ingest pass
    can skip unchanged docs. For now, every run re-stores (NLKE de-dupes by
    content semantically; the worst case is duplicate episodes which recall
    will still surface correctly).
    """
    content = path.read_text(encoding="utf-8")
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]

    metadata = {
        "domain": DOMAIN,
        "source_file": str(path),
        "source_name": path.name,
        "content_hash": content_hash,
        "doc_kind": "portfolio_decision_support",
    }

    body = {
        "content": content,
        "session_id": SESSION_ID,
        "source": "portfolio_ingest",
        "speaker": "architect",
        "metadata": metadata,
    }
    result = _post("/api/nlke/memory/store_episode", body)
    return result.get("episode_id", "?"), content_hash


def main() -> int:
    if not PORTFOLIO_DIR.exists():
        print(f"ERROR: {PORTFOLIO_DIR} not found", file=sys.stderr)
        return 1

    docs = sorted(PORTFOLIO_DIR.glob("*.md"))
    if not docs:
        print(f"No .md files in {PORTFOLIO_DIR}", file=sys.stderr)
        return 1

    print(f"Ingesting {len(docs)} portfolio docs into NLKE domain={DOMAIN!r}...")
    ok = 0
    failed = []
    for d in docs:
        try:
            ep_id, content_hash = ingest_one(d)
            print(f"  ✓ {d.name:60s} → {ep_id[:8]}... ({content_hash})")
            ok += 1
        except Exception as e:  # noqa: BLE001
            failed.append((d.name, str(e)))
            print(f"  ✗ {d.name}: {e}", file=sys.stderr)

    print(f"\nResult: {ok}/{len(docs)} ingested; {len(failed)} failed.")
    if failed:
        print(f"Failures: {failed}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
