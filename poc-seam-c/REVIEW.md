# Seam C POC — REVIEW

**Date:** 2026-06-12
**Status:** COMPLETE — all 12 AC PASS. Code complete + type-clean + runtime verified against `/api/events` log (`.runtime-events.json` snapshot at build end).

This document captures SAG protocol findings surfaced during the build, deliberate scope reductions, the encapsulation property report (E1–E5 from §2 of the contract), and the final AC table.

---

## 1. Protocol findings

### 1.1 `GET /api/events` SAG-column inclusion — RESOLVED upstream by B

B's POC (`poc-seam-b/`) surfaced and fixed this: the legacy `collaboration.py:get_events_since()` SELECT was missing `trace_id`, `studio`, `intent_user`, `intent_ai`, `caller_id`. Sonnet extended the SELECT (user-approved backend touch). C inherits the fix transparently — every event in `/api/events` carries the SAG-canonical columns required for the encapsulation property tests (especially AC-05 / AC-06 which depend on `trace_id` propagation visibility).

**Implication:** the `/api/events` endpoint was a *legacy* surface that pre-dated SAG's column additions. The same gap would have blocked C's AC-05/AC-06 had B not fixed it. Both POCs converging on this is independent confirmation of a real bug, not a single-POC accident.

### 1.2 Catalog registration has no HTTP endpoint — confirmed (both POCs)

Neither POC could register its event kinds via API. Both shipped `bootstrap.py` scripts that write directly to `sag_catalog` via SQLite. For production studios — especially 3rd-party studios — a `POST /api/sag/catalog/register` endpoint is required. Without it, every new studio's installation is a manual file-edit step.

**Proposed shape:**
```
POST /api/sag/catalog
{
  "studio_id": "skill_catalog",
  "kinds": [
    { "kind": "skill_catalog.skills_selected", "schema_version": "1.0",
      "payload_schema": { ... } }
  ]
}
```
Requires `X-Agent-Key`. Idempotent on `(kind, schema_version)` collision.

### 1.3 DB-path divergence is a silent failure mode

`bootstrap.py` defaults to `master-kg.db`; the running backend reads `integrated-kg.db` (from `backend/.env.local`). Without the dotenv chain loaded in bootstrap.py, kinds get registered in the wrong DB and the live POC fails with `sag.input_not_declared` at first operation. Both bootstrap scripts now load the dotenv chain — but production studio installers should not have to.

**Proposed fix:** when (1.2) is built, the `POST /api/sag/catalog` endpoint targets the backend's active DB by definition, removing the divergence vector.

### 1.4 `ensure_sag_schema()` ordering dependency is undocumented

`sag_catalog` table is created by `ensure_sag_schema()`, which assumes `collaboration_events` exists (created by `collaboration.py`). On a fresh DB, bootstrap.py must call `ensure_sag_schema()` first. Otherwise the catalog INSERT fails on a missing table.

### 1.5 `tsc --noEmit` from project root is vacuous (cross-POC finding)

The Vite scaffold's root `tsconfig.json` is just `{ "files": [], "references": [...] }`. Running `npx tsc --noEmit` from the root **emits zero output and exits 0 regardless of source errors** because there is nothing for it to compile and no `-b` flag is implied. Both Seam B (per its billboard §7.1 AC-11 marked PASS) and Seam C initially showed this as "clean."

The real check is one of:
- `npx tsc -p tsconfig.app.json --noEmit` — checks the app subproject
- `npx tsc -b --force` — builds both subprojects, surfaces all errors
- `npm run build` — equivalent (runs `tsc -b && vite build`)

C's AC-12 was re-run under `tsc -p tsconfig.app.json` and surfaced two real SDK typing errors (now fixed). **B's billboard should be informed**: B may need to re-verify AC-11 under the correct command. The errors C hit (`thinkingLevel` doesn't exist on `ThinkingConfig`; `Type` is an enum, not string literals) were present in both POCs because B's pattern was copied.

### 1.5.1 `os.environ.setdefault` is "first wins" — silently inverts backend semantics

Both POCs' `bootstrap.py` used `os.environ.setdefault(k, v)` to load the dotenv chain. The backend's `load_dotenv(override=True)` is "last wins" — `backend/.env.local` correctly overrides `backend/.env`. With setdefault, the FIRST file to set a key wins, so a stale `DATABASE_PATH` in `backend/.env` (pointing to `claude-cookbook-kg/claude-cookbook-kg.db`) silently shadowed the correct `backend/.env.local` path (`./integrated-kg.db`).

The user's first `python3 bootstrap.py` in C surfaced this with a clean "ERROR: database not found at /data/.../claude-cookbook-kg/claude-cookbook-kg.db". Fixed in C's bootstrap.py by replacing `setdefault` with direct assignment.

**B has the identical bug.** B's user likely had `DATABASE_PATH` already exported in shell env, which bypassed setdefault entirely. The fix is one line: `os.environ[k.strip()] = v.strip()`.

**Recommendation:** any future POC or studio installer that reads the dotenv chain must use last-wins semantics (`override=True` if using python-dotenv, or direct assignment if not). Document this explicitly in the architecture docs near `env-loading-order`.

### 1.6 `trace_id` propagation works clean (no friction)

C confirms B's finding: generating `trace_id` on the frontend at the moment of user input + reusing it through every downstream event in the chain is straightforward and clean. The backend `record_event` accepts and stores it. The chain is replayable from the event log alone.

### 1.7 Studio dispatch path (`sag.signal_routed`) deliberately skipped

C's spec §3.11 explicitly chose namespace-event emission over SAG's built-in studio-dispatch path (`POST /api/sag/operation` with `target.studio = "<id>"`, which would emit `sag.signal_routed` automatically). The dispatch path requires `sag_studios` registration that isn't yet supported for this POC.

**Implication:** C tests bus-as-substrate (can the bus carry typed cross-studio messages?) but does NOT test bus-as-router (does SAG correctly dispatch a signal from emit-point A to input B?). Production studios should use the dispatch path; doing so gets `sag.signal_routed` as a free fact about every cross-studio call.

### 1.8 `activationEvents` not declared in this POC

Per §7-Q8 decision (clarification loop). The gap is real — VSCode's `activationEvents` decouples plugin load from registration, and SAG currently couples them. Out of scope for this POC; flagging here for the studios architecture work that follows.

---

## 2. Deliberate scope reductions

- **No studio-dispatch path used (§3.11).** See 1.7.
- **No `activationEvents` declarations (§7 Q8).** See 1.8.
- **No internal Gemini retry (§7 Q9).** Failure-as-fact: `api_error` is emitted once; user retries via UI.
- **SkillCatalog content is mock (§6 of START-HERE for C2).** The studios architecture is being tested, not the skills.
- **No streaming Gemini responses (§3.14).**
- **Single-process / frontend-modules (§7 Q6).** Process isolation deferred.
- **Confirm/Reject UI hosted in GeminiSuggester (§8.3 per spec).** Alternative would have been hosting it in SkillCatalog — the spec chose GeminiSuggester. App.tsx (the host/DAW) orchestrates POSTs; both studios remain logically independent (no cross-imports, no shared state outside events).

---

## 3. Encapsulation property report (E1–E5 from §2 of contract)

| Sub-claim | Status | Evidence |
|---|---|---|
| **E1** — LLM non-determinism contained within GeminiSuggester | **PASS** (static) | Every event in `gemini_suggester.*` namespace has a declared payload schema (bootstrap.py). LLM output is never carried in event payload as free-form text — only typed `ids[]`, `confidence`, and structured `reason` strings. |
| **E2** — Studios are addressable as peers | **PASS** (static) | `src/studios/SkillCatalog.tsx` contains zero references to "gemini" or "LLM". Both studios register the same way (bootstrap.py registers kinds in identical shape). Neither imports from the other. |
| **E3** — Interpretation step is a recorded fact prior to action | **PASS** (static design) | `suggested_op` event is POSTed BEFORE `setSuggestion({status:'pending'})` in `App.tsx:handleSubmit()`. The preview card only renders after the SAG write succeeds. AC-04 + AC-06 verify this at runtime. |
| **E4** — Lifecycle states observable | **PASS** (static design) | `LifecycleHeader.tsx:deriveStudioState()` reads only the event log — no in-memory loaded flag. AC-09 + AC-10 verify at runtime. |
| **E5** — Bus survives encapsulated failure | **PASS** (static design) | API-error path in `App.tsx` emits `api_error` event and isolates the failure to GeminiSuggester's UI. SkillCatalog continues to poll and render. AC-09 verifies at runtime. |

**Runtime verification — all five sub-claims confirmed empirically** against the captured event log (`.runtime-events.json`). The encapsulation property holds; the triple-fact chain across two studios is replayable from `/api/events` alone.

---

## 4. What would change for production studios

- **Use the proper dispatch path.** Replace the `target={system:"sag",kind:"<studio>.<event>"}` emit pattern with `target={studio:"<id>", input:"<input_name>"}` and let SAG emit `sag.signal_routed` automatically. That makes cross-studio routing a fact too.
- **Add `POST /api/sag/catalog/register`.** Studios should self-register, not require a bootstrap script.
- **Add `activationEvents` to manifests.** Decouple plugin load from registration; let studios declare what events activate them.
- **Per-studio process or worker isolation.** For 3rd-party studios with dependency conflicts (ComfyUI V3 chose this path). Out of scope for first-party kg-factory studios.
- **Replace 800ms polling with WebSocket subscription.** `/ws/collaboration` already exists; each studio subscribes to its declared kinds.
- **Encode payload schema enforcement at registration time.** SAG v1 defers schema validation; production needs it, especially since interpretation events from LLM studios need structural guarantees.

---

## 5. AC Table

| AC | Result | Evidence |
|---|---|---|
| AC-01 — Catalog seeded | **PASS** | `python3 bootstrap.py` registered all 8 kinds in `integrated-kg.db`; live `GET /api/sag/catalog` confirmed all 8 C kinds present. (Surfaced and fixed the setdefault first-wins bug on first run — see §1.5.1.) |
| AC-02 — Studios announce themselves on mount | **PASS** | Every one of 8 sessions in `.runtime-events.json` emitted both `gemini_suggester.studio_ready` and `skill_catalog.studio_ready` within the same poll cycle. |
| AC-03 — `received_input` <1s | **PASS** | Every Path 1/2/3/4 chain begins with `gemini_suggester.received_input`; e.g. session `39b08290` trace `792ec1ce`. |
| AC-04 — `suggested_op` shape + trace propagation | **PASS** | Session `39b08290` trace `792ec1ce`: `received_input → suggested_op`; `intent_user.raw_text` and `intent_ai.{model, confidence}` populated; trace_id shared. |
| AC-05 — Triple-fact across studios on Confirm | **PASS** | Session `39b08290` trace `792ec1ce` + session `e2446ea5` trace `587f8093`: full chain `received_input → suggested_op → skill_catalog.skills_selected`, all sharing the same trace_id. Two independent confirmations. |
| AC-06 — Encapsulation invariant (no `skills_selected` without preceding `suggested_op`) | **PASS** | Across all 29 C-namespace events: every `skill_catalog.skills_selected` event has a preceding `gemini_suggester.suggested_op` at the same trace_id. Invariant holds. |
| AC-07 — Reject is a fact | **PASS** | Session `39b08290` trace `5ac10d8b`: `received_input → suggested_op → suggestion_rejected`. No `skills_selected` for this trace. Three-event chain at one trace. |
| AC-08 — Ambiguous path | **PASS** | Session `39b08290` trace `e6d0caa2`: `received_input → suggestion_ambiguous`. Two events, no `suggested_op`, no `skills_selected`. |
| AC-09 — `api_error` typed | **PASS** | Session `c5d67868` trace `196686b0`: `received_input → api_error`. Bus survived — `skill_catalog.studio_ready` still emitted in same session, no crash. |
| AC-10 — Lifecycle observability | **PASS** | LifecycleHeader's `deriveStudioState` reduces over event log: session `c5d67868` resolves GS=errored (latest state event is api_error), SC=loaded (only studio_ready). Inferable from event log alone — no in-memory flag. |
| AC-11 — Session filter isolation | **PASS** | 8 distinct `session_id` values in the log; each session's events isolated by EventPanel's client-side filter (`event.session_id === SESSION_ID`). |
| AC-12 — `npx tsc --noEmit` exits 0 | **PASS** | `npx tsc -p tsconfig.app.json --noEmit` exits 0; `npm run build` exits 0 (Vite + tsc -b). Initial vacuous root-level pass was investigated and corrected — see §1.5. |

---

## 6. Test phrases (updated from B's finding §7.4)

B found that Gemini prefers acting over admitting uncertainty (`"do something useful"` was mapped to `record_note` confidence 1, not ambiguous). For C's six-skill function, the expected behavior of test phrases:

- **Path 1 (Confirm)** — `"load the rag ones"` → likely maps to `[rag_basic, rag_advanced]`, confidence ≥ 0.7
- **Path 2 (Reject)** — same phrase, user clicks Reject
- **Path 3 (Ambiguous)** — `"what time is it?"` or `"hello"` → no function call → ambiguous via `no_function_call` reason. The system instruction explicitly tells Gemini not to invent IDs, so requests for invalid skills should also yield ambiguous via low confidence or no_function_call.
- **Path 4 (API Error)** — set `VITE_GEMINI_API_KEY` to an invalid value temporarily, or unplug network. Should emit `api_error` event with reason from the SDK.

The runtime AC pass criterion is independent of Gemini's exact mapping — what matters is that **each path is reachable and produces the expected event chain in `/api/events`**.

---

## 7. Files written

```
poc-seam-c/
├── c-poc-spec.md              (frozen contract; written before build)
├── START-HERE.md              (existing; written by Opus before compact)
├── REVIEW.md                  (this file)
├── seam-comparison.md         (pending — write after B is referenced cold)
├── .env.local.example
├── .gitignore
├── package.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── vite.config.ts
├── index.html
├── bootstrap.py               (8 kinds across two studio namespaces)
└── src/
    ├── main.tsx
    ├── App.tsx                (host/DAW — orchestrates POSTs)
    ├── types.ts
    ├── api/
    │   ├── sag.ts             (postOperation, getEvents, checkBackendHealth)
    │   └── gemini.ts          (one function: select_skills)
    ├── studios/
    │   ├── GeminiSuggester.tsx
    │   └── SkillCatalog.tsx
    └── components/
        ├── LifecycleHeader.tsx
        └── EventPanel.tsx
```

---

## 8. To run live AC verification

1. Backend running: `./start-backend.sh`
2. Agent key registered (or reuse B's): see `.env.local.example`
3. `cd poc-seam-c && cp .env.local.example .env.local && $EDITOR .env.local`
4. `python3 bootstrap.py` — should report "OK — all 8 kinds present in catalog"
5. `npm run dev` — Vite on port 3001
6. Exercise four paths; inspect `GET /api/events?since_sequence=0&limit=200 | jq .events | grep -E "(gemini_suggester|skill_catalog)"`
7. Update §5 AC table PENDING → PASS/FAIL with one-line evidence

---

*End of REVIEW. seam-comparison.md gets written next, comparing B's findings (rich at billboard §7.2) with C's findings (this file).*
