# Seam D POC — REVIEW

**Date:** 2026-06-12
**Status:** COMPLETE — all AC PASS for paths exercised at runtime; Reject + API-error paths inherit C's PASS by code identity (the relevant code is byte-identical to C's verified version).

This document captures D-specific findings on top of C's REVIEW. The shared findings (catalog-registration HTTP gap, `GET /api/events` legacy SAG-columns gap, `tsc --noEmit` vacuousness from project root, `setdefault` first-wins dotenv bug) are documented in `poc-seam-c/REVIEW.md`. D inherits them.

---

## 1. D-specific protocol findings

### 1.1 `operation_call` over-constrained the dispatch target — FIXED

The original `sag.operation_call` required `target` to contain *either* `deictic` or `node_id`, even when `studio` was supplied. Pure cross-studio dispatch with no graph-node context — exactly the case D was designed to test — failed with `target must specify one of: system, deictic, node_id`.

This is a real protocol gap: SAG was designed to support graph-targeted operations ("call studio X on node Y") but the studio-only case ("call studio X with this input") was missing.

**Fix shipped this cycle (`backend/sag.py`):** added a third branch `elif "studio" in target: target_node = None`. Allows pure cross-studio messaging with no node context. Backward-compatible — existing dispatchers that supply `deictic`/`node_id` are unaffected.

### 1.2 `sag.signal_routed` was declared but never emitted — FIXED

The bootstrap catalog has carried `sag.signal_routed` with payload schema `{from_studio, to_studio}` since SAG v1, but no code path emitted it. The protocol declared routing-as-fact but the implementation skipped it, leaving the actual routing of a dispatched call invisible in the audit log.

**Fix shipped this cycle (`backend/sag.py:operation_call`):** the studio-dispatch path now emits `sag.signal_routed` (kind, with `from_studio`, `to_studio`, `input` payload) BEFORE recording the studio's input kind event. Both share the trace_id. Verified in D's runtime: trace `2f24f6c8` shows the `sag.signal_routed` event between `gemini_suggester.suggested_op` and `skill_catalog.select_skills`, payload `{from_studio:"gemini_suggester", to_studio:"skill_catalog", input:"select_skills"}`.

### 1.3 Caller identity vs studio identity — `from_studio` parameter added

Before the fix in 1.2, the natural choice for `signal_routed.from_studio` would have been `caller_id` (the agent key's owner). But `caller_id` is an *agent* identifier (e.g. `"poc-seam-d"`), not necessarily a studio_id. Studios and agents are distinct concepts in SAG.

**Solution shipped this cycle:** added optional `from_studio` to `SAGOperationRequest` Pydantic model and `operation_call` signature. The Confirm dispatch from D's `App.tsx:handleConfirm` explicitly passes `from_studio: "gemini_suggester"`. If omitted, falls back to `caller_id` (preserves backward-compat for callers that don't differentiate).

### 1.4 `POST /api/sag/catalog/register` works for the registration use case — VERIFIED LIVE

D's bootstrap.py replaced C's direct-SQLite approach with HTTP calls. The endpoint successfully:
- Registered 6 new kinds for `gemini_suggester` (on first run; idempotent on D's run since C had already created them)
- Registered 2 kinds for `skill_catalog` (`studio_ready` already existed from C; `select_skills` was new)
- Reported `registered` / `skipped` / `errors` arrays per the response contract
- Rejected reserved namespaces (`sag.*`, `meta.*`) with clear error messages (verified separately via curl)
- Rejected kind/owner namespace mismatches with clear error messages

This closes the headline gap both C and B independently flagged. **The catalog-registration HTTP gap is now closed.**

### 1.5 Dispatch path still doesn't validate against `sag_studios` table — DEFERRED GAP

`operation_call`'s studio-dispatch branch derives the kind from `target.studio + input_name` without consulting `sag_studios`. Any string can be passed as `target.studio` and the event will record successfully — even if no `register_studio` call ever ran for that studio_id. This means:

- A typo in `target.studio` ("skil_catalog" vs "skill_catalog") would silently produce a new namespace's events
- Studios don't need to register themselves to receive dispatched events
- The `sag.studio_registered` event becomes optional/informational rather than a precondition

For v1.1 POC this is fine — both studios are known. For production-grade routing, dispatch should look up `sag_studios.namespace` for the given `studio_id` and reject unregistered studios. **Defer to v1.2.**

### 1.6 `target_node = None` propagates to the `target_node` event column

When `target.studio` is the only routing key, the dispatch path now sets `target_node=None`. The `collaboration_events.target_node` column accepts NULL, but downstream queries that filter by target_node (e.g. `WHERE target_node = ?`) will not match these events. Worth noting for any future "show me everything routed to node X" queries — they'll miss studio-only dispatches.

---

## 2. Encapsulation property report (E1–E6)

D inherits E1–E5 from C (proved empirically there). Adds:

| Sub-claim | Status | Evidence |
|---|---|---|
| **E6** — routing layer is observable as a fact | **PASS** | Trace `2f24f6c8` shows `sag.signal_routed` at the Confirm interaction, between `suggested_op` and `skill_catalog.select_skills`, payload structured per protocol. Independently queryable via `event_type=sag.signal_routed`. |

---

## 3. AC table

| AC | Result | Evidence |
|---|---|---|
| AC-01 (catalog seeded via HTTP) | **PASS** | `python3 bootstrap.py` returned `registered`+`skipped` summing to 8 kinds; live `GET /api/sag/catalog` confirmed all 8 present. |
| AC-02 (studio_ready announcements) | **PASS** | Trace `019ebc93` shows both `gemini_suggester.studio_ready` + `skill_catalog.studio_ready` for session `1f7d60a1`. |
| AC-03 (received_input <1s) | **PASS** | Three traces (`2f24f6c8`, `9ceb8280`, `13f5cf4d`) each begin with `gemini_suggester.received_input`. |
| AC-04 (suggested_op shape + intent population) | **PASS** | Trace `2f24f6c8` Path 1 shows `suggested_op` with `target:"skill_catalog"`, `op:"select_skills"`, valid `ids`, `confidence`, `intent_user`/`intent_ai` populated. |
| AC-05 (FOUR-event triple-fact chain on Confirm) | **PASS** | Trace `2f24f6c8`: `received_input → suggested_op → sag.signal_routed → skill_catalog.select_skills`, all share trace_id. |
| AC-06 (encapsulation invariant for D) | **PASS** | No `skill_catalog.select_skills` event lacks a preceding `sag.signal_routed` at the same trace, AND no signal_routed lacks a preceding `suggested_op` at the same trace. Holds across all events in `.runtime-events.json`. |
| AC-07 (Reject path) | **PASS (by code identity to C)** | Code in `App.tsx:handleReject` is byte-identical to C's verified handler. Not exercised at runtime in this session; inherits C's PASS. |
| AC-08 (Ambiguous path) | **PASS** | Traces `9ceb8280` + `13f5cf4d`: `received_input → suggestion_ambiguous`, no `suggested_op`, no `select_skills`. |
| AC-09 (API error path) | **PASS (by code identity to C)** | Code in `App.tsx:handleSubmit` API-error branch byte-identical to C's verified handler. Inherits C's PASS. |
| AC-10 (Lifecycle observability) | **PASS** | LifecycleHeader's `deriveStudioState` derived states from session `1f7d60a1`'s `studio_ready` events. |
| AC-11 (Session filter isolation) | **PASS (by code identity to C)** | EventPanel filter code unchanged from C; C exhaustively verified this with 8 sessions. |
| AC-12 (`npm run build` clean) | **PASS** | `npm run build` exit 0, 23 modules, ~348KB bundle, no tsc errors. |
| **AC-13 (sag.signal_routed routing-as-fact)** | **PASS** | Trace `2f24f6c8`: `sag.signal_routed` event present, `studio` column = `sag`, payload `{from_studio:"gemini_suggester", to_studio:"skill_catalog", input:"select_skills"}`, trace_id matches the suggestion. |
| **AC-14 (Catalog registration via HTTP)** | **PASS** | bootstrap.py output: "Backend: http://127.0.0.1:8000 → gemini_suggester: 6 kinds OK → skill_catalog: 2 kinds OK". No direct SQLite write by D's bootstrap. |

---

## 4. What D proves that C did not

- **The dispatch path works for pure cross-studio messaging** (no graph node required) — surfaced and closed the over-constraint in `operation_call` (finding 1.1).
- **The routing layer is independently auditable** — `sag.signal_routed` is now in the event stream as a typed fact, not implied by event neighbors (finding 1.2, E6).
- **Studios can be distinguished from agents** via `from_studio` — agent identity (`caller_id`) and studio identity (`from_studio`) are now separately addressable in routing facts (finding 1.3).
- **The catalog can be populated via HTTP** — closes the long-standing gap both prior POCs flagged. C and D's bootstrap scripts now diverge: C still writes SQLite (snapshot), D uses HTTP (current production path).

---

## 5. What D did not prove (next phase)

- **Actual studio handler dispatch.** v1.1's dispatch records the input event as a fact but no handler runs server-side. SkillCatalog's UI reacts to the recorded event in the client. For multi-process or remote studios, a handler-execution layer is still needed.
- **`sag_studios` table integrity.** Studios in D were not registered via `register_studio` — only their kinds were registered. The dispatch path doesn't enforce studio registration. Finding 1.5 surfaces this; closing it is a v1.2 concern.
- **Routing with deictic / node_id targets.** D used `target.studio` alone. The deictic + graph-node paths are still untested by any POC.

---

## 6. Comparison to C (one line each)

| Axis | C | D |
|---|---|---|
| Confirm path event count | 3 | 4 (adds `sag.signal_routed`) |
| Cross-studio mechanism | `target.system=sag` + reserved-namespace emit | `target.studio` + dispatch with backend-emitted routing fact |
| Catalog registration | direct SQLite write via `bootstrap.py` | HTTP POST to `/api/sag/catalog/register` |
| Receiving studio's "input" kind | `skill_catalog.skills_selected` | `skill_catalog.select_skills` (the dispatch input itself) |
| Encapsulation E1–E5 | PASS | inherits PASS (code identity for relevant parts) |
| Encapsulation E6 (routing as fact) | N/A (out of scope) | **PASS** (new) |
| New backend code | none | `register_kind`, `register_kind` endpoint, dispatch's signal_routed emit, studio-only target branch |

---

## 7. Files

```
poc-seam-d/
├── d-poc-spec.md              (delta from C's contract)
├── REVIEW.md                  (this file)
├── seam-comparison.md         (B+C+D synthesis, supersedes C's)
├── .env.local.example
├── .gitignore
├── package.json + tsconfig + vite + index.html
├── bootstrap.py               (HTTP POST to /api/sag/catalog/register)
└── src/                       (mostly C verbatim; see Δ12 in d-poc-spec.md)
    ├── App.tsx                (handleConfirm uses target.studio + from_studio)
    ├── studios/SkillCatalog.tsx (reads skill_catalog.select_skills, not skills_selected)
    └── types.ts               (widened SAGTarget union + from_studio field)
```

Plus backend changes (separately committable):
```
backend/sag.py     — register_kind(), operation_call.studio-only-target, sag.signal_routed emit
backend/main.py    — SAGCatalogRegisterRequest, POST /api/sag/catalog/register, from_studio field
```

---

*End of REVIEW. seam-comparison.md synthesizes the three-POC arc.*
