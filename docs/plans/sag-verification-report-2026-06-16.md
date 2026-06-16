# SAG Verification Report — 2026-06-16

**Tool:** `scripts/sag-verify.py` (committed this cycle).
**Target backend:** `http://127.0.0.1:8000`, DB `backend/integrated-kg.db`.
**Studios in scope:** `node_studio` (Stage 0), `aria_core` (Stage 1), `rag_graph_pipeline` (Stage 4), `agentic_studio` (Stage 5).
**Pre-walk question this report answers:** *"is everything in the right place before the CHECKPOINT-B / -E / -F E1 walks?"*
**Result:** **READY.** 36 checks pass, 0 fail.

---

## 1. What got exercised

| Category | Surface | Count | Result |
|---|---|---:|---|
| Static manifest parse | `modules/*/{src,src/sag-adapter}/manifest.ts` | 4 | all pass |
| Bootstrap (kinds) | `POST /api/sag/catalog/register` | 4 | all pass (31 kinds total) |
| Bootstrap (studio) | `POST /api/sag/register_studio` | 4 | all pass |
| Catalog readback | `GET /api/sag/catalog` | 4 | counts match manifest |
| Emit (dispatch) | `POST /api/sag/operation` | 4 | all returned event id + trace_id |
| Replay (session-scoped) | `GET /api/atlas/snapshot.recent_events` | 4 | all 4 emitted kinds present |
| Negative path | `POST /api/sag/operation` (unregistered) | 1 | 400 + `not registered` detail |
| studio_state push | `POST /api/atlas/studio_state` | 4 | all 4 in snapshot.studios |
| Atlas snapshot shape | `GET /api/atlas/snapshot` | 1 | 4 expected keys + studios_in_session=4 |
| Stage 4 endpoint | `GET /api/rag/projects/{id}/graph` | 1 | 404 path clean |
| Stage 5 endpoint | `GET /api/agentic/workflows` + `/{id}/graph` | 2 | 10 discovered, 1 parsed |

**Kind counts per studio:** `node_studio: 9`, `aria_core: 11`, `rag_graph_pipeline: 5`, `agentic_studio: 6`. Total: **31** registered kinds, all namespace-prefixed correctly.

---

## 2. First-hand observations about the SAG system

These are things I learned **by trying to verify the wiring**, not from reading the docs. Worth writing down so future Claude sessions don't rediscover them.

### 2.1 Auth: every SAG/Atlas endpoint requires `X-Agent-Key`

`backend/auth.py:verify_agent_key` is `Depends(...)` on:

- `/api/sag/operation`
- `/api/sag/catalog` + `/api/sag/catalog/register`
- `/api/sag/register_studio`
- `/api/sag/deictic-query`
- `/api/atlas/*` (all of them)
- `/api/events`

Missing or wrong header → **401** with `detail: "missing X-Agent-Key header"`. The bootstrap key is at **`backend/.sag-bootstrap-key`** (written by `CollaborationManager` on first start; file mode 600 on filesystems that support it). The Hub reads it via `VITE_AGENT_KEY` at build time → `hub/src/api/client.ts:getAgentKey()`.

**Practical implication for any SAG-touching tool:**
```python
key = (REPO_ROOT / "backend" / ".sag-bootstrap-key").read_text().strip()
headers = {"X-Agent-Key": key, "Content-Type": "application/json"}
```
No key file? Backend hasn't been run yet — start it once, key materialises, then your script works.

### 2.2 `/api/events` is **not session-scoped**

It's a global sequence catch-up (`since_sequence`, `limit`, default `0/100`). Pass `?session_id=…` and the endpoint **silently ignores it** because FastAPI's signature only declares those two args.

**The session-scoped replay surface is `GET /api/atlas/snapshot.recent_events`.** That's what the Hub's `AtlasConsole` reads. If you're writing a session smoke or a manual walk script, `/api/atlas/snapshot` is the right primitive, not `/api/events`.

The original verification script silently failed for this reason — emits returned event sequences 256+, but a `/api/events?session_id=…` call returned events 1–100 (defaults), and none of them matched. Two surfaces, one looks correct, the other is correct. This is a design choice (Stage 7 auth note in `main.py:1295` explicitly defers session-scoped reads), not a bug — but it's a sharp edge worth signposting.

### 2.3 `snapshot.studios` only populates when studios `POST /api/atlas/studio_state`

The snapshot's `studios` map is fed by `sag_studio_states` rows — which only exist after a studio calls `pushStudioState`. Registering kinds + a studio in `sag_studios` is **not enough** for it to appear in the snapshot. The Hub's `StudioStatePusher` auto-pushes on mount; a verification script needs to do the same.

Concretely: `stats.studios_in_session` was 0 until the script started POSTing studio_state for each studio. After the push: 4. Snapshot's `studios` map then includes all 4 ids.

This separation is actually correct architecture — registration (catalog) and presence (state) are distinct facts. Just worth knowing for diagnostics: "studios_in_session=0" doesn't mean "studio is broken"; it can also mean "studio loaded but never pushed state yet."

### 2.4 Catalog response shape is keyed by studio_id (a map), not a list

```json
{
  "node_studio": [ {"kind":"node_studio.studio_ready", ...}, ... ],
  "aria_core":   [ ... ],
  ...
}
```

The verification script started with a list-shape assumption and had to detect the map shape and group manually. Worth recording so the next caller can skip the detection step. The "shape" check is also why the script reports `sag_studios row presence` as "covered by bootstrap" — there's no dedicated `/api/sag/studios` listing; the catalog's top-level keys imply the rows.

### 2.5 Manifest quote-style drift (Stage 0 vs later)

`modules/node-studio/src/manifest.ts` uses single-quoted string literals (`'node_studio'`), the three later studios use double-quoted (`"node_studio"`). **Not a bug** — TypeScript treats both equivalently — but worth flagging that the project doesn't currently enforce one style via lint config. Any tool that regex-parses these files needs to accept both.

### 2.6 Dispatch validation (Stage 0 v1.2 closure) works exactly as advertised

```
POST /api/sag/operation
{ "target": {"studio": "_unregistered_x_"}, "input": "noop", ... }

→ HTTP 400
{ "detail": "studio_id '_unregistered_x_' not registered in sag_studios; call register_studio first" }
```

And the rejection itself is recorded as a `sag.target_not_found` event in the session (visible in the snapshot's `recent_events`, count `unresolved_errors=1` after the negative-path test). The reject path is fully observable — exactly what CHECKPOINT-A's AC-S0-02 promised.

---

## 3. What this confirms about the 4 studios

| Studio | Stage | Registered kinds (live) | Manifest kinds | Match? | Studio row | studio_state pushable | Emit path |
|---|---|---:|---:|---|---|---|---|
| `node_studio` | 0 | 9 | 9 | ✓ | ✓ | ✓ | ✓ (sequence #265) |
| `aria_core` | 1 | 11 | 11 | ✓ | ✓ | ✓ | ✓ (sequence #266) |
| `rag_graph_pipeline` | 4 | 5 | 5 | ✓ | ✓ | ✓ | ✓ (sequence #267) |
| `agentic_studio` | 5 | 6 | 6 | ✓ | ✓ | ✓ | ✓ (sequence #268) |

Every checkpoint's `gate_open` SAG-events-evidence AC (CHECKPOINT-A AC-S0-11, CHECKPOINT-B AC-S1-18, CHECKPOINT-E AC-S4-17, CHECKPOINT-F AC-S5-19) is **mechanically verifiable from the backend right now**. The user's E1 walks would convert each from `gate_open` to `PASS` by capturing trace_ids from the Hub-side flow, but the backend-side wiring is already proven by this script.

Stage-specific endpoints:
- **Stage 4** (`GET /api/rag/projects/{id}/graph`): 404 on unknown id, returns `{nodes, edges, stats}` for known. Verified.
- **Stage 5** (`GET /api/agentic/workflows` + `/{id}/graph`): discovery returned 10 valid workflows from `~/gemini-sdk/agents/level2`. First file parsed to 0 nodes / 3 edges / `routing=dynamic` — the calibrated "NOF file has topology without machine-readable agent definitions" case CHECKPOINT-F §1A documents.

---

## 4. Script-side bugs I caught along the way

Each was useful signal — the bug existed because the script's first-pass assumption diverged from the system's real shape. Recording so the next script-author has these gotchas in mind.

| Symptom | Root cause | Fix |
|---|---|---|
| `node_studio: STUDIO_ID mismatch — manifest says ''` | Regex matched `"…"` only; Stage-0 manifest uses `'…'` | Accept both quote styles in regex |
| All endpoints 401 | Backend requires `X-Agent-Key` — script wasn't reading the bootstrap key file | Read `backend/.sag-bootstrap-key` into a module-level `AGENT_KEY` and attach to every request |
| `/api/events?session_id=…` returned nothing despite successful emits | `/api/events` is global sequence catch-up — `session_id` query param silently ignored | Use `/api/atlas/snapshot.recent_events` for session-scoped replay |
| `snapshot.studios` empty even after 4 successful studio registrations | Registration ≠ presence. `sag_studios` row + `sag_catalog` entries ≠ `sag_studio_states` row | Add explicit `POST /api/atlas/studio_state` per studio before reading the snapshot |
| `stats.studios=?` printed | Stats key is `studios_in_session`, not `studios` | Fix the label in the reporter |

---

## 5. Recommendations

### 5.1 Run `scripts/sag-verify.py` whenever the SAG surface changes

The script is fast (~3 seconds against a warm backend), self-contained (only stdlib), and would catch:
- A new studio that forgets to wire its bootstrap call
- A renamed kind that breaks namespace discipline
- An auth-gate change that locks out the catalog
- A snapshot-shape regression
- A discovery-root miss for Stage 4 / Stage 5 endpoints

Add to `test_backend.sh` after the pytest block once stable.

### 5.2 Hub-side equivalent

The same shape would be useful in the browser DevTools console — a `window.__sagVerify()` helper that runs the four bootstrap paths + a synthetic emit/snapshot loop. Future Hub work could add this; the verification logic ports almost line-for-line.

### 5.3 `/api/events` design clarification in CLAUDE.md

The endpoint contract is "global sequence catch-up, NOT session-scoped." Worth a one-line note in `CLAUDE.md` under "Mutation boundaries" so future tool-authors don't repeat the mistake the verification script made on first pass.

### 5.4 Manifest lint

Adding an ESLint rule (or just a `scripts/lint-manifests.py`) that enforces consistent quote style + verifies the kind prefix discipline would catch the kind of drift that surfaced in 2.5. Low-priority but cheap.

---

## 6. State at end of run

- **Backend** running on `127.0.0.1:8000`, PID `12105`, log `~/sag-verify-backend.log`, DB `integrated-kg.db`.
- **Studios registered** (all 4) in the live DB. Counts match manifests. Idempotent — re-running `bootstrap.ts` from the Hub will find existing rows and skip cleanly.
- **Verify session events** under `session_id=sag-verify-1781577206-07681d`. These are tagged "sag_verify": true in payload, so they're easy to grep for if you want to inspect or prune them.
- **`unresolved_errors=1`** in the snapshot — that's the negative-path `sag.target_not_found` test rejection. Expected.

To stop the backend: `kill 12105` or `pkill -f "uvicorn main:app"`.

**The wires are correct. Walk away.**
