"""atlas-self-architecture ingest — load canvas-os/docs/* into NLKE memory.

UPGRADE 5 of lazy-coalescing-abelson Cycle 1 amendment (case study §5.5).

The corpus: 5 design docs + 2 cycle-state docs + 1 case study (this very session) = 8 docs.
Domain: "atlas-self-architecture" (parallel to "architect-portfolio" from UPGRADE 3).

Per project memory (canvas-os/docs/ serves a double purpose):
1. Project docs for Eyal + Claude
2. Atlas's self-knowledge seed corpus — Atlas reads these to answer questions about itself

Recursive close: this script ingests the case study doc that documents this script's
own creation. After ingest, the substrate query "how was canvas-os built?" can return
the case-study doc + the changelog entry — Atlas's development is self-recallable from
within Atlas.

Same shape as UPGRADE 3's ingest.py — parallel script for parallel corpus.
"""
from __future__ import annotations

import os
import sys
import json
import hashlib
from pathlib import Path
from urllib import request as urlrequest

KGF_BACKEND = os.environ.get("KGF_BACKEND_URL", "http://127.0.0.1:8000")
DOCS_DIR = Path.home() / "kg-factory" / "canvas-os" / "docs"
SESSION_ID = "atlas-self-ingest-2026-06-30"
DOMAIN = "atlas-self-architecture"
SOURCE_TAG = "atlas_self_ingest"  # post-filter key for recall

AGENT_KEY_FILE = Path(__file__).parent.parent.parent / "backend" / ".sag-bootstrap-key"


def _agent_key() -> str:
    if not AGENT_KEY_FILE.exists():
        raise RuntimeError(f"agent key not found at {AGENT_KEY_FILE}")
    return AGENT_KEY_FILE.read_text(encoding="utf-8").strip()


def _post(path: str, body: dict) -> dict:
    url = f"{KGF_BACKEND}{path}"
    data = json.dumps(body).encode("utf-8")
    req = urlrequest.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "X-Agent-Key": _agent_key()},
        method="POST",
    )
    with urlrequest.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ingest_one(path: Path) -> tuple[str, str]:
    content = path.read_text(encoding="utf-8")
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]

    # Classify doc kind from filename — Atlas's self-recall can scope by kind.
    name = path.name
    if name == "(aria)atlas.ngf.md":
        doc_kind = "integration_thesis"
    elif name == "canvas-os.ngf.md":
        doc_kind = "carrier_doc"
    elif name == "sag.ngf.md":
        doc_kind = "substrate_thesis"
    elif name == "changelog.ngf.md":
        doc_kind = "changelog"
    elif name.endswith(".mmd"):
        doc_kind = "architecture_diagram"
    elif "case-study" in name:
        doc_kind = "portfolio_case_study"
    elif "completion" in name:
        doc_kind = "cycle_completion_report"
    elif "continuation" in name:
        doc_kind = "session_continuation_datapacket"
    else:
        doc_kind = "atlas_design_doc"

    metadata = {
        "domain": DOMAIN,
        "source_file": str(path),
        "source_name": name,
        "content_hash": content_hash,
        "doc_kind": doc_kind,
    }

    body = {
        "content": content,
        "session_id": SESSION_ID,
        "source": SOURCE_TAG,
        "speaker": "architect",
        "metadata": metadata,
    }
    result = _post("/api/nlke/memory/store_episode", body)
    return result.get("episode_id", "?"), content_hash


def main() -> int:
    if not DOCS_DIR.exists():
        print(f"ERROR: {DOCS_DIR} not found", file=sys.stderr)
        return 1

    # Both .md and .mmd — the architecture diagram is content too
    docs = sorted(list(DOCS_DIR.glob("*.md")) + list(DOCS_DIR.glob("*.mmd")))
    if not docs:
        print(f"No docs in {DOCS_DIR}", file=sys.stderr)
        return 1

    print(f"Ingesting {len(docs)} Atlas self-knowledge docs into NLKE domain={DOMAIN!r}...")
    ok = 0
    failed = []
    for d in docs:
        try:
            ep_id, ch = ingest_one(d)
            print(f"  ✓ {d.name:50s} → {ep_id[:8]}... ({ch})")
            ok += 1
        except Exception as e:  # noqa: BLE001
            failed.append((d.name, str(e)))
            print(f"  ✗ {d.name}: {e}", file=sys.stderr)

    print(f"\nResult: {ok}/{len(docs)} ingested; {len(failed)} failed.")
    return 0 if not failed else 2


if __name__ == "__main__":
    sys.exit(main())
