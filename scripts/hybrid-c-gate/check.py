"""hybrid-c-gate/check.py — substrate-proved deprecation gate (F7).

M10b+M10e Phase F7 (2026-07-01) of lazy-coalescing-abelson.

Counts `canvas_os.claude_tool_loaded` events. When the count crosses a
threshold (default 10) the gate opens — meaning the M4 stub claude_{skill,
agent,command,hook} node components in canvas-os can be retired in favor
of the M10b-driven live install surface.

This is the Hybrid-C pattern (Cycle 3): retire by SQL proof of replacement
adoption, not by calendar. The script is intended to run nightly (cron).
Each invocation emits `canvas_os.deprecation_gate_check` so SAG carries
the gate's open/closed history as data.

Usage:
    python3 ~/kg-factory/scripts/hybrid-c-gate/check.py [--threshold N]

Cron example (nightly at 03:30):
    30 3 * * * cd ~/kg-factory && python3 scripts/hybrid-c-gate/check.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path
from urllib import request as urlrequest


KGF_BACKEND = os.environ.get("KGF_BACKEND_URL", "http://127.0.0.1:8000")
DB_PATH = Path(__file__).resolve().parents[2] / "backend" / "integrated-kg.db"
AGENT_KEY_FILE = Path(__file__).resolve().parents[2] / "backend" / ".sag-bootstrap-key"

DEFAULT_THRESHOLD = 10
KIND_OBSERVED = "canvas_os.claude_tool_loaded"
TARGET_ARTIFACT = "canvas-os/src/components/M4-stub-claude-skill-node"


def _agent_key() -> str:
    return AGENT_KEY_FILE.read_text(encoding="utf-8").strip()


def _count_observed() -> int:
    """SQL-count `claude_tool_loaded` events directly. No HTTP — works
    even when the backend is offline (cron may run before uvicorn boots).
    """
    import sqlite3
    if not DB_PATH.exists():
        raise FileNotFoundError(f"db not found: {DB_PATH}")
    conn = sqlite3.connect(str(DB_PATH))
    try:
        # Try `collaboration_events` first (canonical SAG events table).
        # Some test DBs may use a different table — failover to events.
        for table in ("collaboration_events", "events", "sag_events"):
            try:
                count_row = conn.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE event_type = ?",
                    (KIND_OBSERVED,),
                ).fetchone()
                return int(count_row[0]) if count_row else 0
            except sqlite3.OperationalError:
                continue
        return 0
    finally:
        conn.close()


def _emit_gate_check(observed: int, threshold: int, gate_open: bool) -> dict:
    """Emit canvas_os.deprecation_gate_check via /api/sag/operation. Returns
    the SAG envelope, or {} when the backend is unreachable (we still
    print the verdict so cron output captures it)."""
    session_id = f"hybrid-c-gate-{uuid.uuid4()}"
    trace_id = str(uuid.uuid4())
    request_id = str(uuid.uuid4())
    body = {
        "target": {"system": "sag", "kind": "canvas_os.deprecation_gate_check"},
        "input": "emit",
        "payload": {
            "request_id": request_id,
            "trace_id": trace_id,
            "parent_event_id": None,
            "target_artifact": TARGET_ARTIFACT,
            "threshold": threshold,
            "observed_count": observed,
            "gate_open": gate_open,
            "kind_observed": KIND_OBSERVED,
        },
        "session_id": session_id,
    }
    try:
        req = urlrequest.Request(
            f"{KGF_BACKEND}/api/sag/operation",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-Agent-Key": _agent_key(),
            },
            method="POST",
        )
        with urlrequest.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"WARN: gate-check emit failed ({e}); verdict recorded locally only", file=sys.stderr)
        return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Hybrid-C deprecation gate check (F7)")
    parser.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD,
                        help=f"Open the gate when observed >= threshold (default {DEFAULT_THRESHOLD})")
    parser.add_argument("--quiet", action="store_true", help="Suppress informational output")
    args = parser.parse_args()

    observed = _count_observed()
    gate_open = observed >= args.threshold

    if not args.quiet:
        verdict = "OPEN — M4 stub claude_{skill,agent,command,hook} components ready for retirement" if gate_open else "CLOSED — keep M4 stubs live"
        print(f"Hybrid-C gate: observed={observed} threshold={args.threshold} → {verdict}")

    result = _emit_gate_check(observed, args.threshold, gate_open)
    if result and not args.quiet:
        print(f"SAG event recorded: id={result.get('event', {}).get('id', '?')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
