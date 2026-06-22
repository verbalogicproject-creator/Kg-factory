#!/usr/bin/env python3
"""
sag-dogfood-demo.py — pilots the Hub via the SAG protocol.

Cycle 5.5 demonstration. Eyal's framing: "the substrate has to drive its
own UI for it to be a real substrate, not just observability theater."

This script emits a sequence of `meta.ui_directive` SAG events. The Hub
receives them via WebSocket (via useSAGEvents → useUIDirectives), turns
each into a window CustomEvent, and the agentic-studio + NarrationBanner
respond by piloting the canvas. The user watches with their own eyes.

Same protocol that the substrate uses to OBSERVE (events → AtlasConsole)
now also DIRECTS (events → UI actions). Two directions, one event log,
zero coupling between sender and receiver.

Usage:
  ./scripts/sag-dogfood-demo.py
  ./scripts/sag-dogfood-demo.py --interval 3  # speed it up
  ./scripts/sag-dogfood-demo.py --backend http://127.0.0.1:8000

Prerequisites:
  - backend running
  - Hub vite running (port doesn't matter; CORS regex covers any)
  - You manually navigate the Hub to the agentic-studio first (this script
    pilots within the studio, not across studios — switching studios is
    a Stage-7 OS-shell concern)
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


def load_agent_key(backend_dir: Path) -> str:
    """Match the resolution surfaces used by the FE: env var, then file."""
    env = os.environ.get("KG_AGENT_KEY") or os.environ.get("VITE_AGENT_KEY")
    if env:
        return env.strip()
    key_file = backend_dir / ".sag-bootstrap-key"
    if key_file.exists():
        return key_file.read_text().strip()
    raise SystemExit(
        f"No agent key found. Set KG_AGENT_KEY env or place key at {key_file}"
    )


def emit_directive(
    backend: str,
    key: str,
    session_id: str,
    action: str,
    params: dict,
) -> dict:
    """POST a meta.ui_directive event via /api/sag/operation."""
    body = {
        "target": {"system": "sag", "kind": "meta.ui_directive"},
        "input": "ui_directive",
        "payload": {"action": action, "params": params},
        "session_id": session_id,
    }
    req = urllib.request.Request(
        url=f"{backend}/api/sag/operation",
        method="POST",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Agent-Key": key,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise SystemExit(f"emit {action} failed: HTTP {e.code} — {body[:200]}")


def narrate(backend: str, key: str, session_id: str, text: str, duration_ms: int = 4500) -> None:
    emit_directive(backend, key, session_id, "narrate", {"text": text, "duration_ms": duration_ms})


# ─── The demo sequence ────────────────────────────────────────────────
# (sleep_before_seconds, action, params, log_line)
# Tune sleep_before so each step lands with enough breathing room for the
# user to see, read, anticipate, then watch the action execute.

SEQUENCE = [
    (0, "narrate", {
        "text": "Starting SAG-driven dogfood. The Hub is about to pilot itself via SAG events.",
        "duration_ms": 4500,
    }, "── start"),
    (5, "switch_mode", {"mode": "template"},
        "switch to TEMPLATES tab"),
    (1, "narrate", {
        "text": "Mode switched to TEMPLATES — the new .agent.md surface.",
        "duration_ms": 3500,
    }, "narrate mode change"),
    (5, "open_template", {"path": "templates/sag-event-notifier.agent.md"},
        "open sag-event-notifier (simplest template — 6 nodes)"),
    (1, "narrate", {
        "text": "Loaded SAG-Event Notifier. The amber nodes are boundary primitives.",
        "duration_ms": 4000,
    }, "narrate first template"),
    (5, "open_template", {"path": "templates/code-implementer.agent.md"},
        "open code-implementer (medium complexity)"),
    (1, "narrate", {
        "text": "Now showing Code Implementer. Watch the 'tdd' node — about to drill in.",
        "duration_ms": 4000,
    }, "narrate drill-in announce"),
    (5, "drill_in", {"node_id": "tdd"},
        "drill into TDD enforcer skill"),
    (1, "narrate", {
        "text": "Drilled into TDD Enforcer. This is a sub-graph reached by reference.",
        "duration_ms": 4000,
    }, "narrate drill landed"),
    (5, "drill_back", {},
        "back to parent"),
    (1, "narrate", {
        "text": "Back to parent. Now opening the largest template — Multi-Agent Coordinator.",
        "duration_ms": 4000,
    }, "narrate next"),
    (5, "open_template", {"path": "templates/multi-agent-coordinator.agent.md"},
        "open multi-agent-coordinator (8 nodes, 3 skill refs)"),
    (1, "narrate", {
        "text": "Multi-Agent Coordinator. The animated edges are subagent dispatches.",
        "duration_ms": 4000,
    }, "narrate coordinator"),
    (5, "drill_in", {"node_id": "cp"},
        "drill into cascade-plan skill"),
    (1, "narrate", {
        "text": "Inside the cascade-plan skill. Recursive composition: agent → skill → workflow.",
        "duration_ms": 4500,
    }, "narrate cascade-plan"),
    (5, "drill_back", {},
        "back to coordinator"),
    (1, "narrate", {
        "text": "Demo complete. Every action you saw was a SAG event. The substrate just drove itself.",
        "duration_ms": 6000,
    }, "── done"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--backend", default="http://127.0.0.1:8000",
                        help="backend URL (default 127.0.0.1:8000)")
    parser.add_argument("--session-id", default="hub",
                        help="SAG session_id to emit under (default 'hub', matches Hub's session)")
    parser.add_argument("--interval", type=float, default=1.0,
                        help="multiplier on sleep durations (default 1.0; use 0.5 for fast)")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the sequence without emitting")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    backend_dir = repo_root / "backend"
    key = load_agent_key(backend_dir)

    print(f"SAG-driven dogfood demo")
    print(f"  backend:    {args.backend}")
    print(f"  session:    {args.session_id}")
    print(f"  steps:      {len(SEQUENCE)}")
    print(f"  duration:   ~{sum(s[0] for s in SEQUENCE) * args.interval:.0f}s")
    print(f"")
    print(f"OPEN HUB → AGENTIC STUDIO before continuing. (You'll watch the canvas pilot itself.)")
    if not args.dry_run:
        print(f"")
        try:
            input("Press Enter to begin (Ctrl-C to abort) >>> ")
        except KeyboardInterrupt:
            print("\naborted")
            return

    for i, (sleep_s, action, params, log_line) in enumerate(SEQUENCE, 1):
        if sleep_s > 0:
            time.sleep(sleep_s * args.interval)
        ts = time.strftime("%H:%M:%S")
        print(f"  [{ts}] step {i:2d}/{len(SEQUENCE)} · {action:14s} · {log_line}")
        if args.dry_run:
            continue
        emit_directive(args.backend, key, args.session_id, action, params)

    print("")
    print(f"  done — {len(SEQUENCE)} SAG events emitted.")
    print(f"  Snapshot: curl -sS '{args.backend}/api/atlas/snapshot?session_id={args.session_id}&limit_events=30' \\")
    print(f"            -H 'X-Agent-Key: $KEY' | python3 -m json.tool | grep meta.ui_directive")


if __name__ == "__main__":
    main()
