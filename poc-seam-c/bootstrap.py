#!/usr/bin/env python3
"""Bootstrap SAG catalog with poc-seam-c event kinds.

Run once before `npm run dev`:
  python3 bootstrap.py

Idempotent — safe to re-run if the catalog gets cleared.

Registers eight kinds across two studio namespaces:
  - gemini_suggester.{studio_ready, received_input, suggested_op,
                      suggestion_rejected, suggestion_ambiguous, api_error}
  - skill_catalog.{studio_ready, skills_selected}
"""

import json
import os
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

try:
    import sag as sag_module
except ImportError as e:
    print(f"ERROR: Could not import sag module from {REPO_ROOT}/backend: {e}", file=sys.stderr)
    sys.exit(1)

# Load dotenv chain (same order as backend/main.py; last wins via override=True).
# Note: must NOT use setdefault — that's first-wins and lets stale backend/.env
# shadow the current backend/.env.local DATABASE_PATH.
for env_file in [
    REPO_ROOT / "backend" / ".env",
    REPO_ROOT / "frontend" / "knowledge-graph-factory" / ".env.local",
    REPO_ROOT / ".env.local",
    REPO_ROOT / "backend" / ".env.local",
]:
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ[k.strip()] = v.strip()

DB_PATH = os.environ.get(
    "DATABASE_PATH",
    str(REPO_ROOT / "backend" / "master-kg.db"),
)
if not os.path.isabs(DB_PATH):
    DB_PATH = str((REPO_ROOT / "backend" / DB_PATH).resolve())


# (kind, schema_version, payload_schema, owner_studio)
CATALOG_KINDS = [
    # GeminiSuggester (LLM-backed studio)
    (
        "gemini_suggester.studio_ready",
        "1.0",
        {
            "studio_id": {"type": "string", "required": True},
            "kinds": {"type": "list", "required": True},
        },
        "gemini_suggester",
    ),
    (
        "gemini_suggester.received_input",
        "1.0",
        {
            "raw_text": {"type": "string", "required": True},
        },
        "gemini_suggester",
    ),
    (
        "gemini_suggester.suggested_op",
        "1.0",
        {
            "target": {"type": "string", "required": True},
            "op": {"type": "string", "required": True},
            "ids": {"type": "list", "required": True},
            "confidence": {"type": "number", "required": True},
            "raw_text": {"type": "string", "required": True},
        },
        "gemini_suggester",
    ),
    (
        "gemini_suggester.suggestion_rejected",
        "1.0",
        {
            "target": {"type": "string", "required": True},
            "op": {"type": "string", "required": True},
            "ids": {"type": "list", "required": True},
            "reason": {"type": "string", "required": True},
        },
        "gemini_suggester",
    ),
    (
        "gemini_suggester.suggestion_ambiguous",
        "1.0",
        {
            "raw_text": {"type": "string", "required": True},
            "reason": {"type": "string", "required": True},
            "alternatives": {"type": "list", "required": False},
        },
        "gemini_suggester",
    ),
    (
        "gemini_suggester.api_error",
        "1.0",
        {
            "reason": {"type": "string", "required": True},
            "original_input": {"type": "string", "required": True},
        },
        "gemini_suggester",
    ),
    # SkillCatalog (deterministic studio)
    (
        "skill_catalog.studio_ready",
        "1.0",
        {
            "studio_id": {"type": "string", "required": True},
            "kinds": {"type": "list", "required": True},
            "available_ids": {"type": "list", "required": True},
        },
        "skill_catalog",
    ),
    (
        "skill_catalog.skills_selected",
        "1.0",
        {
            "ids": {"type": "list", "required": True},
            "source_trace_id": {"type": "string", "required": True},
        },
        "skill_catalog",
    ),
]


def register_kinds(db_path: str) -> None:
    now = sag_module._now_utc_iso()
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    registered = []
    skipped = []
    try:
        for kind, version, payload_schema, owner in CATALOG_KINDS:
            cursor.execute(
                "SELECT 1 FROM sag_catalog WHERE kind = ? AND schema_version = ?",
                (kind, version),
            )
            if cursor.fetchone():
                skipped.append(kind)
                continue
            cursor.execute(
                "INSERT INTO sag_catalog "
                "(kind, schema_version, payload_schema, intent_user_schema, intent_ai_schema, owner_studio, registered_at) "
                "VALUES (?, ?, ?, NULL, NULL, ?, ?)",
                (kind, version, json.dumps(payload_schema), owner, now),
            )
            registered.append(kind)
        conn.commit()
    finally:
        conn.close()

    for k in registered:
        print(f"  REGISTERED: {k}")
    for k in skipped:
        print(f"  ALREADY EXISTS: {k}")


def verify_catalog(db_path: str) -> bool:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT kind FROM sag_catalog "
            "WHERE kind LIKE 'gemini_suggester.%' OR kind LIKE 'skill_catalog.%'"
        )
        found = {row[0] for row in cursor.fetchall()}
    finally:
        conn.close()

    required = {k for k, _, _, _ in CATALOG_KINDS}
    missing = required - found
    if missing:
        print(f"MISSING from catalog: {missing}", file=sys.stderr)
        return False
    return True


if __name__ == "__main__":
    print(f"Database: {DB_PATH}")
    if not Path(DB_PATH).exists():
        print(f"ERROR: database not found at {DB_PATH}", file=sys.stderr)
        print("Is the backend running? Start it with ./start-backend.sh first.", file=sys.stderr)
        sys.exit(1)

    print("Ensuring SAG schema exists...")
    sag_module.ensure_sag_schema(DB_PATH)

    print("Registering poc-seam-c catalog kinds...")
    register_kinds(DB_PATH)

    print("Verifying catalog...")
    if verify_catalog(DB_PATH):
        print(f"OK — all {len(CATALOG_KINDS)} kinds present in catalog.")
    else:
        print("FAILED — catalog verification failed.", file=sys.stderr)
        sys.exit(1)
