"""ngf-kernel-v003 ingest — load v0.0.3 canonical + audience views + build log + proposal into NLKE.

v0.0.3 refactor Phase ε.5+ (2026-07-01) of lazy-coalescing-abelson.

The corpus: 7 docs at top of ~/ngf-kernel/ that form the v0.0.3 ship state:
  - ngf-kernel.md (canonical, ~2200 lines)
  - ngf-kernel-beginner.md (audience view)
  - ngf-kernel-skeptical.md (audience view)
  - ngf-kernel-architect.md (audience view)
  - ngf-kernel-condensed.md (audience view)
  - ngf-kernel-build-log.md (cycle-by-cycle provenance)
  - v0.0.3-refactor-proposal-2026-07-01.md (the refactor proposal that produced v0.0.3)

Domain: "ngf-kernel-v003" (parallel to "ngf-kernel-kinds" — that's the KIND library;
this is the canonical kernel itself).

Recursive close at the meta-meta layer: after ingest, Atlas's
`kernel_canonical_recall("declare-before-emit")` returns §3.1 or §3.2 of v0.0.3 by
semantic match. Closes F9 from the falsifiability suite.

Same shape as scripts/portfolio-recall/ingest_atlas_self.py — parallel script
for parallel corpus.
"""
from __future__ import annotations

import os
import sys
import json
import hashlib
import re
from pathlib import Path
from urllib import request as urlrequest

KGF_BACKEND = os.environ.get("KGF_BACKEND_URL", "http://127.0.0.1:8000")
KERNEL_ROOT = Path.home() / "ngf-kernel"
SESSION_ID = "ngf-kernel-v003-ingest-2026-07-01"
DOMAIN = "ngf-kernel-v003"
SOURCE_TAG = "ngf_kernel_v003_ingest"

AGENT_KEY_FILE = Path(__file__).parent.parent.parent / "backend" / ".sag-bootstrap-key"

CORPUS_FILES = [
    ("ngf-kernel.md", "canonical"),
    ("ngf-kernel-beginner.md", "audience_view_beginner"),
    ("ngf-kernel-skeptical.md", "audience_view_skeptical"),
    ("ngf-kernel-architect.md", "audience_view_architect"),
    ("ngf-kernel-condensed.md", "audience_view_condensed"),
    ("ngf-kernel-build-log.md", "build_log"),
    ("v0.0.3-refactor-proposal-2026-07-01.md", "refactor_proposal"),
]

_TITLE_RE = re.compile(r"^title:\s*(.+)$", re.MULTILINE)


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
    with urlrequest.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _short_title(content: str) -> str:
    m = _TITLE_RE.search(content)
    return m.group(1).strip() if m else ""


def ingest_one(path: Path, doc_kind: str) -> tuple[str, str]:
    content = path.read_text(encoding="utf-8")
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
    title = _short_title(content)

    metadata = {
        "domain": DOMAIN,
        "source_file": str(path),
        "source_name": path.name,
        "content_hash": content_hash,
        "doc_kind": doc_kind,
        "kernel_version": "0.0.3",
        "title": title,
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
    if not KERNEL_ROOT.exists():
        print(f"ERROR: {KERNEL_ROOT} not found", file=sys.stderr)
        return 1

    print(f"Ingesting {len(CORPUS_FILES)} v0.0.3 docs into NLKE domain={DOMAIN!r}...")
    ok = 0
    failed: list[tuple[str, str]] = []
    for filename, doc_kind in CORPUS_FILES:
        path = KERNEL_ROOT / filename
        if not path.exists():
            failed.append((filename, "file not found"))
            print(f"  ✗ {filename}: not found", file=sys.stderr)
            continue
        try:
            ep_id, ch = ingest_one(path, doc_kind)
            print(f"  ✓ {doc_kind:25s} → {ep_id[:8]}... ({ch})  [{filename}]")
            ok += 1
        except Exception as e:  # noqa: BLE001
            failed.append((filename, str(e)))
            print(f"  ✗ {filename}: {e}", file=sys.stderr)

    print(f"\nResult: {ok}/{len(CORPUS_FILES)} ingested; {len(failed)} failed.")
    return 0 if not failed else 2


if __name__ == "__main__":
    sys.exit(main())
