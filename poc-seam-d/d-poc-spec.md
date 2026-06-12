# Seam D POC — Contract Delta from Seam C

**Document:** `poc-seam-d/d-poc-spec.md`
**Version:** `seam-d-contract/1.0`
**Date:** 2026-06-12
**Base:** Inherits `poc-seam-c/c-poc-spec.md` verbatim except for the deltas declared below.

This POC isolates **one** new variable on top of Seam C: replace the reserved-namespace event emission for cross-studio communication with **SAG's actual studio-dispatch path**, and verify the routing itself becomes a fact via `sag.signal_routed`.

If you have not read `poc-seam-c/c-poc-spec.md`, read it first. Every section there applies here unless a delta below overrides it.

---

## Δ0 — Mission Statement (replaces C §0)

Build a minimal standalone POC that empirically demonstrates the **routing-as-fact** property of SAG's studio dispatch path: when one studio invokes another via `POST /api/sag/operation` with `target.studio` + `input`, the backend emits a `sag.signal_routed` event *before* the receiving studio's input kind event, sharing the same `trace_id`. The routing layer is now auditable, not just inferred.

**The Seam D claim:** the encapsulation property C proved + the dispatch path C deliberately skipped = a full architectural test of "AI studio + deterministic studio as peers, mediated by SAG's typed routing, with every step a fact."

---

## Δ1 — The Three Seams (clarification)

D is a strict refinement of C, not a separate seam. The frame stays:
- Seam A — anti-pattern, do not build
- Seam B — Gemini above the bus (parallel POC at `poc-seam-b/`)
- Seam C — Gemini AS a studio, using reserved-namespace event emission (parallel POC at `poc-seam-c/`)
- **Seam D — Seam C + studio-dispatch path** (this POC)

C and D together exhaust the "Gemini as a studio" question.

---

## Δ2 — Encapsulation Property (adds E6)

C's E1–E5 still apply. Adds:

| # | Sub-claim | Test |
|---|---|---|
| **E6** | The routing layer itself is observable as a fact, not inferred from event neighbors. | Every Path 1 Confirm produces a `sag.signal_routed` event with `payload.{from_studio, to_studio, input}` immediately before the receiving studio's input kind, sharing the same `trace_id`. |

---

## Δ3 — MUST / MUST NOT Clauses (replaces C §3.11, §3.12; adds 3.21)

**3.11 (REPLACES C 3.11)** The POC **MUST** use SAG's studio-dispatch path for the Confirm action: `POST /api/sag/operation` with `target = { studio: "skill_catalog" }`, `input = "select_skills"`, `from_studio = "gemini_suggester"`. The reserved-namespace path (`target.system = "sag"`) is used ONLY for `gemini_suggester.*` self-emitted events (received_input, suggested_op, suggestion_rejected, suggestion_ambiguous, api_error) and `*.studio_ready` lifecycle events. The cross-studio confirmation MUST go through dispatch.

**3.12 (REPLACES C 3.12)** Studio event kinds **MUST** be registered via `POST /api/sag/catalog/register` (added in this cycle; see `backend/sag.py:register_kind` and `backend/main.py`). The bootstrap.py script calls the HTTP endpoint, NOT direct SQLite writes. Required kinds:
- `gemini_suggester.studio_ready`
- `gemini_suggester.received_input`
- `gemini_suggester.suggested_op`
- `gemini_suggester.suggestion_rejected`
- `gemini_suggester.suggestion_ambiguous`
- `gemini_suggester.api_error`
- `skill_catalog.studio_ready`
- `skill_catalog.select_skills` *(the dispatch input kind, replaces C's `skill_catalog.skills_selected`)*

**3.21 (NEW)** When dispatching on Confirm, the request body **MUST** include `from_studio = "gemini_suggester"`. The backend uses this to populate the `sag.signal_routed` payload. Without it, `from_studio` defaults to `caller_id` (the agent key's owner) and the routing fact becomes ambiguous about which studio initiated the call.

---

## Δ6 — Catalog Registration (replaces C §6)

`poc-seam-d/bootstrap.py` calls `POST /api/sag/catalog/register` once per studio (two POSTs total: one for `gemini_suggester`'s kinds, one for `skill_catalog`'s kinds). Idempotent — re-running it reports already-registered kinds in the response's `skipped` field.

No direct SQLite writes. The script needs only the running backend + an agent key.

```python
# Pseudocode
url = "http://127.0.0.1:8000/api/sag/catalog/register"
post(url, {"studio_id": "gemini_suggester", "kinds": [...]}, headers={"X-Agent-Key": KEY})
post(url, {"studio_id": "skill_catalog",   "kinds": [...]}, headers={"X-Agent-Key": KEY})
```

The agent key is read from `VITE_AGENT_KEY` in `.env.local` (loaded via the same dotenv chain semantics as C's bootstrap — last wins).

---

## Δ7 — Event Paths (replaces C §7 Path 1; Reject/Ambiguous/Error unchanged)

### Path 1 — Suggest → Confirm (FOUR events, including `sag.signal_routed`)

```
1. gemini_suggester.received_input        trace_id=T1
2. gemini_suggester.suggested_op          trace_id=T1
3. sag.signal_routed                      trace_id=T1  payload.{from_studio:"gemini_suggester", to_studio:"skill_catalog", input:"select_skills"}
4. skill_catalog.select_skills            trace_id=T1  payload.{ids, source_trace_id:T1}
```

Four events, one trace_id. Event 3 is the new fact — **routing is now in the log**. Event 4's kind is `skill_catalog.select_skills` (the dispatch input), not `skill_catalog.skills_selected` (C's reserved-namespace emission). The studio's UI reacts to event 4 to highlight the selected IDs.

### Path 2 (Reject), Path 3 (Ambiguous), Path 4 (API Error) — UNCHANGED from C

Reject still emits `gemini_suggester.suggestion_rejected`. Ambiguous + API error stay internal to GeminiSuggester. No dispatch happens on these paths.

---

## Δ9 — Auditability Requirement (adds R7)

**R7:** Every Confirm interaction produces a `sag.signal_routed` event whose `trace_id` matches the suggestion's `trace_id` AND whose payload's `to_studio` equals the next event's `studio` field. This is verifiable from `GET /api/events` alone — pick any `skill_catalog.select_skills` event, take its `trace_id`, and find the preceding `sag.signal_routed` event with payload routing from `gemini_suggester` to `skill_catalog`.

---

## Δ10 — Mechanical Acceptance Criteria

C's AC-01 through AC-12 all apply with these substitutions:
- **AC-05** — the chain is now FOUR events (`received_input → suggested_op → sag.signal_routed → skill_catalog.select_skills`), all same trace_id
- **AC-06** — invariant becomes: every `skill_catalog.select_skills` event has a preceding `sag.signal_routed` AT THE SAME TRACE, AND that signal_routed has a preceding `gemini_suggester.suggested_op` at the same trace

**AC-13 (NEW) — `sag.signal_routed` routing-as-fact.** For every Path 1 Confirm in the session log, a `sag.signal_routed` event exists at the suggestion's trace_id with payload `{from_studio: "gemini_suggester", to_studio: "skill_catalog", input: "select_skills"}`. The routing fact is independently queryable.

**AC-14 (NEW) — Catalog registration via HTTP.** `python3 bootstrap.py` succeeds against the running backend and returns a payload listing the 8 kinds as `registered` (on first run) or `skipped` (idempotent re-run). No direct SQLite write occurs from bootstrap.py.

---

## Δ12 — File Structure (D-specific)

Same as C with these renames / additions:
- `c-poc-spec.md` → `d-poc-spec.md` (this file)
- New: `REVIEW.md` (D-specific findings)
- New: `seam-comparison.md` (B + C + D synthesis, supersedes C's)
- `bootstrap.py` rewritten to POST to `/api/sag/catalog/register`
- `src/App.tsx` `handleConfirm` rewritten to dispatch via `target.studio`
- `src/studios/SkillCatalog.tsx` reads `skill_catalog.select_skills` (not `skill_catalog.skills_selected`)
- `vite.config.ts` port 3002 (not 3001) — avoid collision with C

---

## Δ15 — What NOT to Build (additions to C's list)

- **Studio-side handler logic.** v1.1's dispatch records the input kind as a fact but does not run an actual handler. SkillCatalog's UI reacts to the fact (the recorded input event), not to a handler return value. Building handlers is a future-architecture concern out of POC scope.
- **`sag_studios` registration of the two studios.** The dispatch path does not currently validate against `sag_studios`. Registering the studios there is a separate concern (another endpoint we did not build this cycle). Calling out the gap in REVIEW.md.
- **A separate `skills_selected` output event.** D collapses input + output into the dispatch-input event. SkillCatalog's "action" IS receiving the typed signal. Avoids fake symmetry.

---

*End of delta. Everything not overridden above is per `poc-seam-c/c-poc-spec.md`. Build against C's §3 MUST clauses + the Δ3 substitutions, run the §10 AC + AC-13/14, report in REVIEW.md.*
