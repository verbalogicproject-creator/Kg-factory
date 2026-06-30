"""ngf-kernel-kinds ingest — load ~/ngf-kernel/kinds/*.ngf.md into NLKE memory.

Cycle 4 Phase 4.3 (2026-06-30) of lazy-coalescing-abelson.

The corpus: 40 KIND specs (~/ngf-kernel/kinds/KIND-*.ngf.md), incl. the 9
authored in Cycle 4 (voice_command / lab_primitive / persona_cartridge /
vision_loop / state_serializer / routing_matrix / functional_journey /
system_outcome / component_registry).

Domain: "ngf-kernel-kinds" (parallel to "architect-portfolio" from UPGRADE 3
and "atlas-self-architecture" from UPGRADE 5).

Recursive close: after ingest, Atlas's `kind_spec_recall("functional journey
contract")` semantic-searches the kernel KIND library and returns the matching
spec. The kernel becomes self-recallable from inside the substrate that
implements its KINDs. Same pattern as UPGRADE 5 (atlas-self-architecture).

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
KINDS_DIR = Path.home() / "ngf-kernel" / "kinds"
SESSION_ID = "ngf-kernel-ingest-2026-06-30"
DOMAIN = "ngf-kernel-kinds"
SOURCE_TAG = "ngf_kernel_ingest"

AGENT_KEY_FILE = Path(__file__).parent.parent.parent / "backend" / ".sag-bootstrap-key"

_KIND_NAME_RE = re.compile(r"^KIND-(.+)\.ngf\.md$")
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
    with urlrequest.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _kind_name(filename: str) -> str | None:
    m = _KIND_NAME_RE.match(filename)
    return m.group(1) if m else None


def _short_title(content: str) -> str:
    m = _TITLE_RE.search(content)
    return m.group(1).strip() if m else ""


def ingest_one(path: Path) -> tuple[str, str]:
    content = path.read_text(encoding="utf-8")
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
    kind_name = _kind_name(path.name) or path.stem
    title = _short_title(content)

    # Cycle 4 9 KINDs are tagged separately for cycle-scoped retrieval.
    cycle_4_kinds = {
        "voice_command", "lab_primitive", "persona_cartridge", "vision_loop",
        "state_serializer", "routing_matrix", "functional_journey",
        "system_outcome", "component_registry",
    }
    origin_cycle = "cycle_4_2026-06-30" if kind_name in cycle_4_kinds else "pre_cycle_4"

    metadata = {
        "domain": DOMAIN,
        "source_file": str(path),
        "source_name": path.name,
        "content_hash": content_hash,
        "kind_name": kind_name,
        "doc_kind": "ngf_kernel_kind_spec",
        "origin_cycle": origin_cycle,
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
    if not KINDS_DIR.exists():
        print(f"ERROR: {KINDS_DIR} not found", file=sys.stderr)
        return 1

    specs = sorted(KINDS_DIR.glob("KIND-*.ngf.md"))
    if not specs:
        print(f"No KIND specs in {KINDS_DIR}", file=sys.stderr)
        return 1

    print(f"Ingesting {len(specs)} KIND specs into NLKE domain={DOMAIN!r}...")
    ok = 0
    failed: list[tuple[str, str]] = []
    for path in specs:
        try:
            ep_id, ch = ingest_one(path)
            kind_name = _kind_name(path.name) or path.stem
            print(f"  ✓ {kind_name:25s} → {ep_id[:8]}... ({ch})")
            ok += 1
        except Exception as e:  # noqa: BLE001
            failed.append((path.name, str(e)))
            print(f"  ✗ {path.name}: {e}", file=sys.stderr)

    print(f"\nResult: {ok}/{len(specs)} ingested; {len(failed)} failed.")
    return 0 if not failed else 2


if __name__ == "__main__":
    sys.exit(main())
