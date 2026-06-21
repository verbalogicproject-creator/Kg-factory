"""Stage A — bulk-register all 4 studios + 11 kinds in the Declarum catalog.

Idempotent: re-running is a no-op for kinds that already exist (declarum's
register_studio SKIPs kind inserts that match on (kind, schema_version)).

Run:
    cd ~/kg-factory/modules/extractor
    python register_all_kinds.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Make extractor's flat layout importable without pip install.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from declarum import register_studio

import config
from core.state import init_state_db
from studios.git.manifest import STUDIO_ID as GIT_STUDIO, GIT_KINDS
from studios.plan.manifest import STUDIO_ID as PLAN_STUDIO, PLAN_KINDS
from studios.handoff.manifest import STUDIO_ID as HANDOFF_STUDIO, HANDOFF_KINDS
from studios.transcript.manifest import STUDIO_ID as TRANSCRIPT_STUDIO, TRANSCRIPT_KINDS
from studios.hybrid.manifest import STUDIO_ID as HYBRID_STUDIO, HYBRID_KINDS


STUDIOS = [
    (GIT_STUDIO,        "Extractor: git commit history",     GIT_KINDS),
    (PLAN_STUDIO,       "Extractor: plan markdown",          PLAN_KINDS),
    (HANDOFF_STUDIO,    "Extractor: handoff markdown + YAML", HANDOFF_KINDS),
    (TRANSCRIPT_STUDIO, "Extractor: Claude Code transcripts (allowlisted)", TRANSCRIPT_KINDS),
    (HYBRID_STUDIO,     "Extractor: hybrid-md-yaml docs (per methodology v1.0)", HYBRID_KINDS),
]


def main() -> int:
    db_path = str(config.DECLARUM_DB_PATH)
    state_db = config.EXTRACTOR_STATE_DB

    print(f"Substrate DB:      {db_path}")
    print(f"State DB:          {state_db}")
    print()

    init_state_db(state_db)
    print(f"[state] initialized {state_db}")

    total_kinds = 0
    for studio_id, display_name, kinds in STUDIOS:
        summary = register_studio(
            db_path,
            studio_id=studio_id,
            display_name=display_name,
            manifest_path=f"modules/extractor/studios/{studio_id}/manifest.py",
            kinds=kinds,
        )
        print(f"[catalog] {studio_id:12s}  kinds_in_manifest={len(kinds):2d}  newly_registered={summary['kinds_registered']}")
        total_kinds += len(kinds)

    print()
    print(f"Done. {len(STUDIOS)} studios, {total_kinds} kinds across all manifests.")
    print("Verify with: sag_catalog (via Declarum MCP) — expect at least 11 new owner_studio entries")
    print("in {git, plan, handoff, transcript}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
