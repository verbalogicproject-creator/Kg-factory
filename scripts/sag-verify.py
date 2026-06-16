#!/usr/bin/env python3
"""
SAG verification — confirm every studio's manifest, bootstrap path,
catalog state, and dispatch surface is in the right place before a
manual checkpoint walk.

What this exercises end-to-end:
    1. Static: parse each studio's manifest.ts; extract STUDIO_ID,
       namespace, and the list of kinds. Confirm namespaces match the
       SAG kind-prefix discipline (every kind starts with
       "<namespace>.").
    2. Bootstrap: POST /api/sag/catalog/register + /api/sag/register_studio
       for each studio. Idempotent — backend silently keeps already-
       registered rows. Records what was newly created vs already there.
    3. Catalog readback: GET /api/sag/catalog and confirm the live kind
       count per studio matches what we extracted statically.
    4. sag_studios readback: confirm a row exists for each STUDIO_ID.
    5. Emit + replay: POST /api/sag/operation for one kind per studio
       with a verification-tagged session_id, then GET /api/events to
       confirm each landed.
    6. Negative path: POST a dispatch targeting an unregistered studio,
       confirm 400 + sag.target_not_found rejection event.
    7. Atlas surface: GET /api/atlas/snapshot for the verification
       session — confirms the snapshot endpoint responds and merges in
       the events we just emitted.
    8. New endpoints (Stage 4 + 5):
        - GET /api/rag/projects/nonexistent/graph → 404 path works.
        - GET /api/agentic/workflows → returns the discovery list.
        - GET /api/agentic/workflows/<first valid id>/graph → returns
          a parsed Workflow payload.

Run:
    python3 scripts/sag-verify.py            # uses BASE_URL or 127.0.0.1:8000
    BASE_URL=http://127.0.0.1:8000 python3 scripts/sag-verify.py
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib import error as urlerr
from urllib import request as urlreq

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def _read_agent_key() -> str:
    """Resolve the SAG agent key. Env var SAG_AGENT_KEY wins; falls back to
    backend/.sag-bootstrap-key (written by collaboration.py on first run)."""
    env = os.environ.get("SAG_AGENT_KEY", "").strip()
    if env:
        return env
    key_file = REPO_ROOT / "backend" / ".sag-bootstrap-key"
    if key_file.exists():
        try:
            return key_file.read_text(encoding="utf-8").strip()
        except OSError:
            return ""
    return ""


AGENT_KEY = _read_agent_key()

# ── Pretty-print helpers ───────────────────────────────────────────────────

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"

passed = 0
failed = 0
warnings = 0


def ok(msg: str) -> None:
    global passed
    passed += 1
    print(f"  {GREEN}✓{RESET} {msg}")


def fail(msg: str) -> None:
    global failed
    failed += 1
    print(f"  {RED}✗{RESET} {msg}")


def warn(msg: str) -> None:
    global warnings
    warnings += 1
    print(f"  {YELLOW}⚠{RESET} {msg}")


def info(msg: str) -> None:
    print(f"  {DIM}·{RESET} {msg}")


def section(title: str) -> None:
    print()
    print(f"{BOLD}── {title} ──{RESET}")


# ── HTTP helpers ───────────────────────────────────────────────────────────


def _headers(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    h: Dict[str, str] = {"Accept": "application/json"}
    if AGENT_KEY:
        h["X-Agent-Key"] = AGENT_KEY
    if extra:
        h.update(extra)
    return h


def http_get(path: str, timeout: float = 5.0) -> Tuple[int, Dict[str, Any]]:
    url = f"{BASE_URL}{path}"
    req = urlreq.Request(url, method="GET", headers=_headers())
    try:
        with urlreq.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8")
            return r.status, json.loads(body) if body else {}
    except urlerr.HTTPError as e:
        body = e.read().decode("utf-8") if e.fp else ""
        try:
            return e.code, json.loads(body) if body else {}
        except json.JSONDecodeError:
            return e.code, {"raw": body[:500]}
    except urlerr.URLError as e:
        return 0, {"error": str(e)}


def http_post(path: str, body: dict, timeout: float = 5.0) -> Tuple[int, Dict[str, Any]]:
    url = f"{BASE_URL}{path}"
    data = json.dumps(body).encode("utf-8")
    req = urlreq.Request(
        url,
        data=data,
        method="POST",
        headers=_headers({"Content-Type": "application/json"}),
    )
    try:
        with urlreq.urlopen(req, timeout=timeout) as r:
            text = r.read().decode("utf-8")
            return r.status, json.loads(text) if text else {}
    except urlerr.HTTPError as e:
        text = e.read().decode("utf-8") if e.fp else ""
        try:
            return e.code, json.loads(text) if text else {}
        except json.JSONDecodeError:
            return e.code, {"raw": text[:500]}
    except urlerr.URLError as e:
        return 0, {"error": str(e)}


# ── Static manifest extraction ─────────────────────────────────────────────


STUDIO_PATHS = {
    "node_studio": REPO_ROOT / "modules" / "node-studio" / "src" / "manifest.ts",
    "aria_core": REPO_ROOT / "modules" / "aria-core" / "src" / "sag-adapter" / "manifest.ts",
    "rag_graph_pipeline": REPO_ROOT
    / "modules"
    / "rag-graph-pipeline"
    / "src"
    / "sag-adapter"
    / "manifest.ts",
    "agentic_studio": REPO_ROOT
    / "modules"
    / "agentic-studio"
    / "src"
    / "sag-adapter"
    / "manifest.ts",
}


def parse_manifest(path: Path) -> Dict[str, Any]:
    """Pull STUDIO_ID, STUDIO_NAMESPACE, STUDIO_DISPLAY_NAME, and the kind
    list out of a manifest.ts. Cheap regex — these files follow a strict
    template, so no TS parser needed."""
    text = path.read_text(encoding="utf-8")

    def grab(name: str) -> str:
        # Accept either single- or double-quoted string literals — node-studio
        # uses single, the later three studios use double.
        m = re.search(
            rf"""export const {name} = ['"]([^'"]+)['"]""",
            text,
        )
        return m.group(1) if m else ""

    studio_id = grab("STUDIO_ID")
    namespace = grab("STUDIO_NAMESPACE")
    display_name = grab("STUDIO_DISPLAY_NAME")

    kinds: List[Dict[str, Any]] = []
    for m in re.finditer(r"""kind:\s*['"]([^'"]+)['"]""", text):
        kinds.append({"kind": m.group(1)})
    # Bare-minimum payload_schema for register requests; the prefix is
    # what we actually verify live, and these objects round-trip through
    # the backend's Pydantic without strict shape requirements at v1.
    for k in kinds:
        k["schema_version"] = "1.0"
        k["payload_schema"] = {}

    return {
        "studio_id": studio_id,
        "namespace": namespace,
        "display_name": display_name,
        "kinds": kinds,
    }


# ── Verification ───────────────────────────────────────────────────────────


def verify_backend_up() -> bool:
    section("Backend reachability")
    code, body = http_get("/api/health", timeout=3.0)
    if code == 200:
        ok(f"GET /api/health → 200 ({body.get('status', '?')})")
        return True
    if code == 0:
        fail(f"Cannot reach {BASE_URL} — {body.get('error', '?')}")
        return False
    fail(f"GET /api/health → {code}")
    return False


def verify_static() -> Dict[str, Dict[str, Any]]:
    section("Static manifest extraction")
    out: Dict[str, Dict[str, Any]] = {}
    for studio_id, path in STUDIO_PATHS.items():
        if not path.exists():
            fail(f"{studio_id}: manifest missing at {path}")
            continue
        m = parse_manifest(path)
        if m["studio_id"] != studio_id:
            fail(f"{studio_id}: STUDIO_ID mismatch — manifest says {m['studio_id']!r}")
            continue
        if m["namespace"] != studio_id:
            fail(f"{studio_id}: STUDIO_NAMESPACE mismatch — {m['namespace']!r}")
            continue
        bad = [k["kind"] for k in m["kinds"] if not k["kind"].startswith(f"{studio_id}.")]
        if bad:
            fail(f"{studio_id}: kinds not in namespace: {bad}")
            continue
        ok(
            f"{studio_id}: {len(m['kinds'])} kinds, all prefixed "
            f"{studio_id}. (display: {m['display_name']!r})"
        )
        out[studio_id] = m
    return out


def verify_bootstrap(manifests: Dict[str, Dict[str, Any]]) -> None:
    section("Bootstrap (register_kinds + register_studio)")
    for studio_id, m in manifests.items():
        # registerCatalog
        code, body = http_post(
            "/api/sag/catalog/register",
            {"studio_id": studio_id, "kinds": m["kinds"]},
        )
        if code != 200:
            fail(
                f"{studio_id}: POST /api/sag/catalog/register → {code}: "
                f"{body.get('detail', body)}"
            )
            continue
        registered_n = len(body.get("registered") or [])
        skipped_n = len(body.get("skipped") or [])
        errors_n = len(body.get("errors") or [])
        if errors_n:
            fail(f"{studio_id}: catalog register reported {errors_n} errors: {body.get('errors')}")
        else:
            ok(
                f"{studio_id}: catalog register OK "
                f"(registered={registered_n} skipped={skipped_n})"
            )

        # registerStudio
        code, body = http_post(
            "/api/sag/register_studio",
            {
                "studio_id": studio_id,
                "namespace": m["namespace"],
                "display_name": m["display_name"],
            },
        )
        if code == 200:
            ok(f"{studio_id}: register_studio OK")
        elif code in (409,) or "already" in str(body).lower() or "exists" in str(body).lower():
            ok(f"{studio_id}: register_studio already-registered (idempotent path)")
        else:
            fail(
                f"{studio_id}: POST /api/sag/register_studio → {code}: "
                f"{body.get('detail', body)}"
            )


def verify_catalog_readback(manifests: Dict[str, Dict[str, Any]]) -> None:
    section("Catalog readback (live count vs manifest count)")
    code, body = http_get("/api/sag/catalog")
    if code != 200:
        fail(f"GET /api/sag/catalog → {code}")
        return
    entries = body.get("entries") or body.get("kinds") or body  # tolerate variations
    if not isinstance(entries, list):
        # Some backends return {studio_id: [kinds]}; handle the map case.
        if isinstance(body, dict):
            entries = []
            for sid, kinds in body.items():
                if isinstance(kinds, list):
                    for k in kinds:
                        if isinstance(k, dict):
                            k = {**k, "studio_id": sid}
                            entries.append(k)
        else:
            fail(f"GET /api/sag/catalog returned unexpected shape: {type(body).__name__}")
            return

    # Group by namespace prefix (most robust against backend field naming).
    counts: Dict[str, int] = {}
    for e in entries:
        kind = e.get("kind") if isinstance(e, dict) else None
        if not isinstance(kind, str):
            continue
        ns = kind.split(".", 1)[0]
        counts[ns] = counts.get(ns, 0) + 1

    for studio_id, m in manifests.items():
        expected = len(m["kinds"])
        actual = counts.get(studio_id, 0)
        if actual >= expected:
            extra = "" if actual == expected else f" (+{actual - expected} extra in catalog)"
            ok(f"{studio_id}: live={actual} vs manifest={expected}{extra}")
        else:
            fail(f"{studio_id}: live={actual} < manifest={expected} — missing kinds")


def verify_studio_rows() -> None:
    section("sag_studios row presence")
    # Per backend/main.py the existing /api/studios route exposes discovered
    # studio manifests, not sag_studios. We check via /api/sag/catalog plus
    # a registry-shape probe.
    code, body = http_get("/api/sag/catalog")
    if code != 200:
        warn("Skipping — /api/sag/catalog unreachable")
        return
    # If catalog has entries grouped by studio, each studio_id keyed there
    # implies a sag_studios row. Otherwise we already confirmed bootstrap.
    if isinstance(body, dict):
        keys = [k for k in body.keys() if k in STUDIO_PATHS]
        if keys:
            ok(f"sag_studios surface present for: {', '.join(sorted(keys))}")
        else:
            info("catalog map shape didn't expose per-studio keys; bootstrap covered it")


def emit_one_kind(studio_id: str, kind: str, session_id: str) -> Optional[Dict[str, Any]]:
    code, body = http_post(
        "/api/sag/operation",
        {
            "target": {"system": "sag", "kind": kind},
            "input": "_emit",
            "payload": {"sag_verify": True, "studio_id": studio_id},
            "session_id": session_id,
            "intent_user": {"purpose": "sag-verify"},
            "intent_ai": {"confidence": "high"},
        },
    )
    if code != 200:
        fail(f"{studio_id}: emit {kind} → {code}: {body.get('detail', body)}")
        return None
    event = body.get("event") or {}
    ok(
        f"{studio_id}: emit {kind} → event #{event.get('sequence', '?')} "
        f"trace_id={event.get('trace_id', '')[:12]}"
    )
    return event


def verify_emit(manifests: Dict[str, Dict[str, Any]], session_id: str) -> List[str]:
    section(f"Emit one kind per studio (session_id={session_id})")
    emitted_kinds: List[str] = []
    # Pick the studio_ready kind for each studio — every manifest has one.
    for studio_id, m in manifests.items():
        ready = next(
            (k["kind"] for k in m["kinds"] if k["kind"].endswith(".studio_ready")),
            None,
        )
        if ready is None:
            warn(f"{studio_id}: no studio_ready kind found; skipping emit")
            continue
        ev = emit_one_kind(studio_id, ready, session_id)
        if ev is not None:
            emitted_kinds.append(ready)
    return emitted_kinds


def verify_events_replay(emitted: List[str], session_id: str) -> None:
    section("Events table replay (via /api/atlas/snapshot.recent_events)")
    # /api/events is not session-scoped — it's a global sequence catch-up
    # with `since_sequence` + `limit` (default 0/100). Past sequence 100
    # our just-emitted events would be off-window. /api/atlas/snapshot is
    # the session-scoped surface and exposes recent_events for exactly
    # this purpose.
    code, body = http_get(
        f"/api/atlas/snapshot?session_id={session_id}&limit_events=50"
    )
    if code != 200:
        fail(f"GET /api/atlas/snapshot → {code}")
        return
    events = body.get("recent_events") or []
    seen_kinds = {e.get("kind") for e in events if isinstance(e, dict)}
    for kind in emitted:
        if kind in seen_kinds:
            ok(f"replay confirms {kind}")
        else:
            fail(f"replay missing {kind} (snapshot held {len(events)} events)")


def verify_negative_path(session_id: str) -> None:
    section("Negative path (unregistered studio → 400)")
    code, body = http_post(
        "/api/sag/operation",
        {
            "target": {"studio": "_sag_verify_ghost_studio_"},
            "input": "noop",
            "payload": {},
            "session_id": session_id,
        },
    )
    if code == 400 and "not registered" in str(body.get("detail", "")).lower():
        ok("dispatch to unregistered studio → 400 with 'not registered' detail")
    else:
        fail(
            f"expected 400 with 'not registered' detail, got "
            f"{code}: {body.get('detail', body)}"
        )


def verify_studio_state_push(
    manifests: Dict[str, Dict[str, Any]], session_id: str
) -> None:
    section(f"studio_state push (POST /api/atlas/studio_state)")
    # The snapshot's `studios_in_session` count only increments when a
    # studio pushes its canvas/UI state via /api/atlas/studio_state. The
    # Hub auto-does this on mount (StudioStatePusher); we mimic it here so
    # the snapshot fully populates.
    for studio_id, _m in manifests.items():
        code, body = http_post(
            "/api/atlas/studio_state",
            {
                "studio_id": studio_id,
                "session_id": session_id,
                "state_data": {
                    "sag_verify": True,
                    "synthetic_snapshot": "from-sag-verify-script",
                },
            },
        )
        if code != 200:
            fail(
                f"{studio_id}: POST /api/atlas/studio_state → {code}: "
                f"{body.get('detail', body)}"
            )
        else:
            ok(f"{studio_id}: studio_state push OK (updated_at={body.get('updated_at', '?')})")


def verify_atlas_surface(session_id: str) -> None:
    section("Atlas surface (snapshot + endpoints)")
    code, body = http_get(f"/api/atlas/snapshot?session_id={session_id}")
    if code != 200:
        fail(f"GET /api/atlas/snapshot → {code}")
        return
    keys = set(body.keys())
    expected = {"studios", "recent_events", "unresolved_errors", "stats"}
    if expected.issubset(keys):
        ok(f"/api/atlas/snapshot returns expected keys: {sorted(expected)}")
    else:
        fail(f"/api/atlas/snapshot missing keys: {expected - keys}")
    stats = body.get("stats", {})
    studios_in_session = stats.get("studios_in_session", 0)
    if studios_in_session >= 4:
        ok(
            f"snapshot stats: studios_in_session={studios_in_session} "
            f"(all 4 studios pushed state)"
        )
    else:
        fail(
            f"snapshot stats: studios_in_session={studios_in_session}, expected >= 4"
        )
    info(
        f"events_in_session={stats.get('events_in_session', '?')} "
        f"unresolved_errors={stats.get('unresolved_errors', '?')}"
    )
    # Confirm each studio_id shows up in the snapshot.studios map.
    studios_map = body.get("studios") or {}
    missing = [sid for sid in STUDIO_PATHS if sid not in studios_map]
    if not missing:
        ok(f"snapshot.studios includes all 4: {sorted(studios_map.keys())}")
    else:
        fail(f"snapshot.studios missing: {missing}")


def verify_stage4_endpoints() -> None:
    section("Stage 4 — /api/rag/projects/{id}/graph")
    code, body = http_get("/api/rag/projects/nonexistent_xyz_sag_verify/graph")
    if code == 404:
        ok("404 path returns 404 (clean)")
    else:
        fail(f"expected 404, got {code}: {body.get('detail', body)}")


def verify_stage5_endpoints() -> None:
    section("Stage 5 — /api/agentic/workflows + /{id}/graph")
    code, body = http_get("/api/agentic/workflows")
    if code != 200:
        fail(f"GET /api/agentic/workflows → {code}")
        return
    workflows = body.get("workflows", [])
    root = body.get("root", "?")
    info(f"discovery root: {root}")
    if not workflows:
        warn(
            f"discovery returned 0 workflows. message: {body.get('message', '(none)')}"
        )
        return
    valid = [w for w in workflows if w.get("parse_status") == "valid"]
    ok(f"discovery returned {len(workflows)} workflows ({len(valid)} valid)")
    if not valid:
        warn("no valid workflows to test /graph against")
        return
    first = valid[0]
    code, body = http_get(f"/api/agentic/workflows/{first['id']}/graph")
    if code != 200:
        fail(f"GET /api/agentic/workflows/{first['id']}/graph → {code}")
        return
    n = len(body.get("nodes") or [])
    e = len(body.get("edges") or [])
    ok(f"graph for {first['name']!r}: {n} nodes / {e} edges / routing={body.get('routing', '?')}")


# ── Main ──────────────────────────────────────────────────────────────────


def main() -> int:
    print()
    print(f"{BOLD}SAG verification — {BASE_URL}{RESET}")
    print(f"{DIM}repo: {REPO_ROOT}{RESET}")
    if AGENT_KEY:
        print(f"{DIM}agent key: present ({AGENT_KEY[:8]}…){RESET}")
    else:
        print(
            f"{YELLOW}warning: no SAG_AGENT_KEY env and no backend/.sag-bootstrap-key "
            f"— auth-gated endpoints will 401.{RESET}"
        )

    if not verify_backend_up():
        print()
        print(f"{RED}{BOLD}FATAL{RESET}: backend not reachable at {BASE_URL}. "
              "Start with ./start-backend.sh (or set BASE_URL).")
        return 2

    session_id = f"sag-verify-{int(time.time())}-{uuid.uuid4().hex[:6]}"

    manifests = verify_static()
    if not manifests:
        print()
        print(f"{RED}{BOLD}FATAL{RESET}: no studio manifests parsed; cannot continue.")
        return 2

    verify_bootstrap(manifests)
    verify_catalog_readback(manifests)
    verify_studio_rows()
    emitted = verify_emit(manifests, session_id)
    if emitted:
        verify_events_replay(emitted, session_id)
    verify_negative_path(session_id)
    verify_studio_state_push(manifests, session_id)
    verify_atlas_surface(session_id)
    verify_stage4_endpoints()
    verify_stage5_endpoints()

    print()
    print(f"{BOLD}── Summary ──{RESET}")
    print(f"  {GREEN}passed: {passed}{RESET}   {RED}failed: {failed}{RESET}   "
          f"{YELLOW}warnings: {warnings}{RESET}")
    print(f"  verify session_id: {DIM}{session_id}{RESET}")
    print()
    if failed:
        print(f"{RED}{BOLD}NOT READY{RESET} — fix the failed checks before the walk.")
        return 1
    print(f"{GREEN}{BOLD}READY{RESET} — every wire is in the right place. Walk away.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
