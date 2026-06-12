#!/usr/bin/env python3
"""Bootstrap SAG catalog with poc-seam-d event kinds via the HTTP API.

Unlike C's bootstrap.py (which wrote directly to SQLite), this script uses the
POST /api/sag/catalog/register endpoint introduced in this cycle. The backend
becomes the single source of truth for catalog state; bootstrap scripts no
longer need DB-path knowledge.

Run once before `npm run dev`:
  python3 bootstrap.py

Idempotent — re-running reports already-registered kinds in the API response's
`skipped` field.

Registers 8 kinds across two studios:
  - gemini_suggester.{studio_ready, received_input, suggested_op,
                      suggestion_rejected, suggestion_ambiguous, api_error}
  - skill_catalog.{studio_ready, select_skills}

The skill_catalog.select_skills kind is the DISPATCH input — emitted by SAG
itself when GeminiSuggester dispatches to SkillCatalog via target.studio.
"""

import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
POC_DIR = Path(__file__).resolve().parent

# Load dotenv chain (same order + last-wins semantics as backend/main.py).
for env_file in [
    REPO_ROOT / "backend" / ".env",
    REPO_ROOT / "frontend" / "knowledge-graph-factory" / ".env.local",
    REPO_ROOT / ".env.local",
    REPO_ROOT / "backend" / ".env.local",
    POC_DIR / ".env.local",
]:
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ[k.strip()] = v.strip()

BACKEND_URL = os.environ.get("POC_BACKEND_URL", "http://127.0.0.1:8000")
AGENT_KEY = os.environ.get("VITE_AGENT_KEY", "")

if not AGENT_KEY or AGENT_KEY == "your-agent-key-here":
    print("ERROR: VITE_AGENT_KEY missing or unset.", file=sys.stderr)
    print("Edit poc-seam-d/.env.local (copy from .env.local.example).", file=sys.stderr)
    sys.exit(1)


GEMINI_KINDS = [
    {
        "kind": "gemini_suggester.studio_ready",
        "schema_version": "1.0",
        "payload_schema": {
            "studio_id": {"type": "string", "required": True},
            "kinds": {"type": "list", "required": True},
        },
    },
    {
        "kind": "gemini_suggester.received_input",
        "schema_version": "1.0",
        "payload_schema": {
            "raw_text": {"type": "string", "required": True},
        },
    },
    {
        "kind": "gemini_suggester.suggested_op",
        "schema_version": "1.0",
        "payload_schema": {
            "target": {"type": "string", "required": True},
            "op": {"type": "string", "required": True},
            "ids": {"type": "list", "required": True},
            "confidence": {"type": "number", "required": True},
            "raw_text": {"type": "string", "required": True},
        },
    },
    {
        "kind": "gemini_suggester.suggestion_rejected",
        "schema_version": "1.0",
        "payload_schema": {
            "target": {"type": "string", "required": True},
            "op": {"type": "string", "required": True},
            "ids": {"type": "list", "required": True},
            "reason": {"type": "string", "required": True},
        },
    },
    {
        "kind": "gemini_suggester.suggestion_ambiguous",
        "schema_version": "1.0",
        "payload_schema": {
            "raw_text": {"type": "string", "required": True},
            "reason": {"type": "string", "required": True},
            "alternatives": {"type": "list", "required": False},
        },
    },
    {
        "kind": "gemini_suggester.api_error",
        "schema_version": "1.0",
        "payload_schema": {
            "reason": {"type": "string", "required": True},
            "original_input": {"type": "string", "required": True},
        },
    },
]

SKILL_KINDS = [
    {
        "kind": "skill_catalog.studio_ready",
        "schema_version": "1.0",
        "payload_schema": {
            "studio_id": {"type": "string", "required": True},
            "kinds": {"type": "list", "required": True},
            "available_ids": {"type": "list", "required": True},
        },
    },
    {
        "kind": "skill_catalog.select_skills",
        "schema_version": "1.0",
        "payload_schema": {
            "ids": {"type": "list", "required": True},
            "source_trace_id": {"type": "string", "required": False},
        },
    },
]


def register_studio_kinds(studio_id: str, kinds: list) -> dict:
    """POST to /api/sag/catalog/register and return the parsed response."""
    body = json.dumps({"studio_id": studio_id, "kinds": kinds}).encode("utf-8")
    req = urllib.request.Request(
        f"{BACKEND_URL}/api/sag/catalog/register",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Agent-Key": AGENT_KEY,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body_text = e.read().decode("utf-8", errors="replace")
        print(f"HTTP {e.code} from {studio_id} register: {body_text}", file=sys.stderr)
        raise
    except urllib.error.URLError as e:
        print(f"Connection error to {BACKEND_URL}: {e.reason}", file=sys.stderr)
        print("Is the backend running? Start it with ./start-backend.sh first.", file=sys.stderr)
        raise


def summarize(studio_id: str, result: dict) -> None:
    for entry in result.get("registered", []):
        print(f"  REGISTERED  {entry['kind']}")
    for entry in result.get("skipped", []):
        print(f"  ALREADY     {entry['kind']}")
    for err in result.get("errors", []):
        print(f"  ERROR       {err['kind']}: {err['error']}", file=sys.stderr)
    if result.get("errors"):
        sys.exit(2)
    n = len(result.get("registered", [])) + len(result.get("skipped", []))
    print(f"  -> {studio_id}: {n} kinds OK")


if __name__ == "__main__":
    print(f"Backend: {BACKEND_URL}")
    print("Registering gemini_suggester kinds...")
    summarize("gemini_suggester", register_studio_kinds("gemini_suggester", GEMINI_KINDS))
    print("Registering skill_catalog kinds...")
    summarize("skill_catalog", register_studio_kinds("skill_catalog", SKILL_KINDS))
    print("OK — Seam D catalog registered via HTTP.")
