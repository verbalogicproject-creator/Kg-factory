"""CLI: ingest docs/architecture/**/*.md into the Postgres KG (Commit 13).

Idempotent — re-running upserts on (graph_id, id) so it's safe in
post-commit hooks or CI. Reports a per-file summary plus a final
totals line.

Usage:
  python3 backend/cli_ingest_arch_docs.py
  python3 backend/cli_ingest_arch_docs.py --root docs/architecture
  python3 backend/cli_ingest_arch_docs.py --root docs/architecture/backend
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List


BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default="docs/architecture",
        help="Root directory to walk (default: docs/architecture)",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.exists():
        print(f"[ingest-arch] ERROR: root not found: {root}", file=sys.stderr)
        return 1

    import arch_doc_ingestion

    results = arch_doc_ingestion.ingest_all(root)
    docs = sum(1 for r in results if r.get("status") != "error")
    sections = sum(r.get("section_count", 0) for r in results)
    errors = sum(1 for r in results if r.get("status") == "error")

    for r in results:
        if r.get("status") == "error":
            print(f"  ERROR  {r['file']}: {r.get('error')}")
        else:
            tag = "[card]" if r.get("has_ai_card") else "[bare]"
            print(
                f"  {tag} {r['doc_id']:50s}  "
                f"sections={r.get('section_count', 0):3d}  "
                f"{r['file']}"
            )

    print(
        f"\n[ingest-arch] DONE  docs={docs}  sections={sections}  errors={errors}"
    )
    return 0 if errors == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
