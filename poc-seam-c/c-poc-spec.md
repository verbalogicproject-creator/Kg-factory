# Seam C POC — Contract Spec

**Document:** `poc-seam-c/c-poc-spec.md`
**Version:** `seam-c-contract/1.0`
**Date:** 2026-06-12
**Audience:** Opus (builder, in-session with user) + future-Opus reviewing the result

This is a **frozen build contract**. Every §3 MUST/MUST NOT and every §10 AC is load-bearing. Read it end to end before writing code. The Pre-Implementation Clarification Loop in `START-HERE.md` §7 has already been run; this doc encodes its locked decisions.

---

## §0 — Mission Statement

Build a minimal standalone POC that empirically demonstrates one specific architectural property: **an LLM-backed studio can coexist on the SAG bus with a deterministic studio, exchanging typed events under the same protocol contract as any pair of deterministic studios, with the LLM's interpretation step recorded as a separately-auditable fact and the LLM's non-determinism contained within its boundary**.

The POC is not a working app. It is an *encapsulation prover*. Success is defined entirely by §10. The UI is intentionally minimal. A polished UI that fails §10 is a failed POC. A spartan UI that passes §10 is a passed POC.

### What success specifically looks like

After exercising the four paths in §7, the `GET /api/events` log must contain event sequences proving:

1. The Gemini studio's interpretation became a typed fact *before* any downstream action.
2. The downstream (SkillCatalog) studio acted only on confirmed suggestions, never on raw input.
3. Both studios are addressable as peers — the SAG bus carried typed messages between them via shared `trace_id`.
4. A Gemini API failure produced a typed `api_error` event, not a crash. The deterministic studio kept running.

If any of those four invariants is unprovable from the event log alone, the POC failed regardless of what the UI shows.

---

## §0.5 — Working Directory Scope

You **MUST** confine all file writes to:

```
/data/data/com.termux/files/home/kg-factory/poc-seam-c/
```

You **MUST NOT** modify:
- `backend/` (immutable dependency)
- `hub/`, `frontend/`, `modules/`, `poc-seam-b/`
- `CLAUDE.md`, root configs

You **MAY** read any file. Required reads before coding:

- `backend/sag.py` — canonical SAG implementation (especially `_BOOTSTRAP_CATALOG`, `operation_call`, `record_event`)
- `backend/auth.py` — `X-Agent-Key` requirement
- `poc-seam-b/sonnet-poc-handoff.md` §4 — backend API contract (identical for C; reuse it)
- `poc-seam-b/bootstrap.py` — pattern to mirror for C's catalog seed
- `gemini-sdk/sdk-docs/basic/3.5-flash.md` — function-calling SDK reference

If you believe a backend change is necessary, **STOP**. Document the gap in `REVIEW.md` and proceed with a workaround — never edit backend code from this POC.

---

## §1 — The Three Seams (recap)

```
User intent (natural language or structured trigger)
        │
        ▼
┌───────────────────────────────────────────────────────┐
│  SEAM A  [ANTI-PATTERN — do not build]                │
│                                                       │
│  Gemini is IN the dispatch path.                      │
│  Breaks fact-arbitration.                             │
└───────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────┐
│  SEAM B  [parallel POC at poc-seam-b/]                │
│                                                       │
│  Gemini is ABOVE the dispatch path, advisory only.    │
│  Triple-fact: suggestion + decision + result.         │
└───────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────┐
│  SEAM C  [THIS POC]                                   │
│                                                       │
│  Gemini AS a studio, encapsulated within the bus.     │
│                                                       │
│  user → GeminiSuggester studio →                      │
│         emits typed suggested_op event →              │
│         SkillCatalog studio reads, confirms (via UI), │
│         emits skills_selected event.                  │
│                                                       │
│  Both studios obey the same SAG contract.             │
│  The LLM's non-determinism is contained inside        │
│  GeminiSuggester. SkillCatalog never knows there is   │
│  an LLM upstream — only a typed event.                │
└───────────────────────────────────────────────────────┘
```

This POC is Seam C only. Do not implement or reference A or B behavior beyond protocol-shape parity with B.

---

## §2 — The Studio-Encapsulation Property

The architectural claim C must prove, decomposed into testable sub-claims:

| # | Sub-claim | Test |
|---|---|---|
| **E1** | LLM non-determinism is contained within the GeminiSuggester boundary. | Every event GeminiSuggester emits is typed and conforms to a declared payload schema. No event emitted by GeminiSuggester carries free-form LLM output as the primary structure. |
| **E2** | The studio contract is symmetric — SkillCatalog and GeminiSuggester are addressable as peers. | Both studios register the same way (catalog entry with kinds + lifecycle). Both emit typed events. Both subscribe to event kinds. Nothing in SkillCatalog code references "LLM" or "Gemini". |
| **E3** | The interpretation step is a recorded fact, prior to any downstream effect. | `gemini_suggester.suggested_op` event appears in `/api/events` BEFORE any `skill_catalog.skills_selected` event with the same trace_id. |
| **E4** | Lifecycle states (loaded, errored) are observable. | The lifecycle UI shows both studios' current states. Forcing an API error transitions GeminiSuggester to `errored` visibly. |
| **E5** | The bus survives encapsulated failure. | When GeminiSuggester emits `gemini_suggester.api_error`, the bus continues to operate, SkillCatalog stays loaded, and the next user attempt works. |

If any of E1–E5 fails, the studios architecture has a gap that must be resolved before scaling to seven studios. Surface every failure in `REVIEW.md`.

### Anti-pattern warnings

- **Do not let GeminiSuggester directly mutate SkillCatalog state via React props or shared context.** All cross-studio influence must be via SAG events. If you find yourself passing a callback from one studio to the other, you are violating the contract.
- **Do not have SkillCatalog read GeminiSuggester's internal state.** Each studio's internal state is private to it. The only shared substrate is `/api/events`.
- **Do not skip the trace_id linkage.** If the suggestion event and the downstream event don't share `trace_id`, the audit replay property breaks — that is the property C is proving.

---

## §3 — MUST / MUST NOT Clauses

RFC 2119 semantics. This build is conformant only if every clause is satisfied.

**3.1** The POC **MUST** operate as a standalone Vite + React 19 + TypeScript app at `/data/data/com.termux/files/home/kg-factory/poc-seam-c/`.

**3.2** The POC **MUST NOT** be wired into `hub/`, `frontend/knowledge-graph-factory/`, or `poc-seam-b/`. It is standalone.

**3.3** Every SAG API call **MUST** include the `X-Agent-Key` header. The value comes from a registered agent key (see §4.3). Without this header all SAG endpoints return 401.

**3.4** The POC **MUST** implement exactly **two studios** as separate React modules within the single Vite app: `GeminiSuggester` and `SkillCatalog`. Neither studio may directly import or reference the other studio's module.

**3.5** GeminiSuggester **MUST** record `gemini_suggester.suggested_op` to SAG BEFORE rendering the preview card. The interpretation event must land before the UI shows anything.

**3.6** SkillCatalog **MUST NOT** emit `skill_catalog.skills_selected` unless a `gemini_suggester.suggested_op` event with the same `trace_id` has already been recorded in this session AND the user has confirmed it via the UI.

**3.7** When the user confirms a suggestion, the POC **MUST** emit `skill_catalog.skills_selected` with the same `trace_id` as the suggestion event. The payload contains the `ids` from the suggestion.

**3.8** When the user rejects, the POC **MUST** emit `gemini_suggester.suggestion_rejected` with the same `trace_id`. No `skill_catalog.skills_selected` follows.

**3.9** When Gemini returns confidence below 0.6 OR returns multiple alternatives, the POC **MUST** treat the result as ambiguous, emit `gemini_suggester.suggestion_ambiguous`, and the SkillCatalog **MUST NOT** become actionable. The Confirm button is disabled.

**3.10** When the Gemini API call fails (network, quota, malformed response), the POC **MUST** emit `gemini_suggester.api_error` with `{reason, original_input}` payload. The studio lifecycle indicator transitions to `errored`. SkillCatalog must remain `loaded` and operational. No silent retry — failure is a fact.

**3.11** Each studio **MUST** subscribe to events via decentralized polling — each studio independently polls `GET /api/events` with a session_id filter applied client-side. There is **NO** central router component. Cross-studio addressing is via `payload.target = "<studio_id>"` on suggestion events. Note: the POC does *not* exercise SAG's built-in `sag.signal_routed` dispatch path (which would require `POST /api/sag/operation` with `target.studio = "skill_catalog"`); this is a deliberate scope reduction recorded in REVIEW.md.

**3.12** All studio event kinds **MUST** be registered in the SAG catalog (via `bootstrap.py`, see §6) before the first frontend request. Catalog kinds: `gemini_suggester.suggested_op`, `gemini_suggester.suggestion_rejected`, `gemini_suggester.suggestion_ambiguous`, `gemini_suggester.api_error`, `gemini_suggester.received_input`, `skill_catalog.skills_selected`, `skill_catalog.studio_ready`, `gemini_suggester.studio_ready`.

**3.13** The Gemini integration **MUST** use function-calling, not free-text parsing. The function declared is `select_skills` (see §5.2). The `confidence` field is an optional parameter on the function and is extracted from Gemini's args.

**3.14** The POC **MUST NOT** use streaming (`stream_generate_content`). Single-shot `generateContent` only.

**3.15** `VITE_GEMINI_API_KEY` and `VITE_AGENT_KEY` **MUST** be read from `import.meta.env`, never hardcoded.

**3.16** All four event paths (Path 1 Confirm, Path 2 Reject, Path 3 Ambiguous, Path 4 API Error — see §7) **MUST** be reachable from the UI. The §10 AC verify each.

**3.17** The backend at `http://127.0.0.1:8000` is a running dependency. The POC **MUST NOT** start or modify the backend. If unreachable, show a clear error state.

**3.18** Each studio **MUST** emit its own `studio_ready` event on app mount, recording its `studio_id` and registered kinds. This makes the lifecycle observable from the event log alone.

**3.19** The session_id **MUST** be generated once via `crypto.randomUUID()` on app mount, stored in React state, and included on every event emitted by either studio.

**3.20** trace_id propagation: the POC **MUST** generate a fresh `trace_id` (UUIDv4 via `crypto.randomUUID()`) only at the moment GeminiSuggester receives user input. That trace_id propagates unchanged through `suggested_op`, then through `skills_selected` OR `suggestion_rejected`. One user interaction = one trace_id across both studios. Ambiguous and api_error events use their own fresh trace_ids.

---

## §4 — Backend SAG Integration Contract

The backend contract is identical to Seam B's — same endpoints, same auth, same payload shapes. C is intentionally identical to B everywhere except the seam itself, so `seam-comparison.md` can isolate one variable.

### 4.1 Base URL

```
http://127.0.0.1:8000
```

Vite proxies `/api` to this URL (see §12).

### 4.2 Authentication

All SAG endpoints require `X-Agent-Key`. Issue an agent key via:

```sh
curl -s -X POST http://127.0.0.1:8000/api/agents/register \
  -H "Content-Type: application/json" \
  -d '{"agent_id": "poc-seam-c", "capabilities": ["read", "write"]}'
```

Store the returned `api_key` as `VITE_AGENT_KEY` in `poc-seam-c/.env.local`.

### 4.3 POST /api/sag/operation — single mutation endpoint

Request body shape (`SAGOperationRequest`):

```json
{
  "target": { "system": "sag", "kind": "gemini_suggester.suggested_op" },
  "input": "record_event",
  "payload": { ... kind-specific ... },
  "session_id": "poc-seam-c-<uuid>",
  "intent_user": { "raw_text": "load the rag ones" },
  "intent_ai": { "model": "gemini-3.5-flash", "confidence": 0.82 },
  "trace_id": "<uuid>"
}
```

Field notes (identical to B's §4.4):
- `target.system = "sag"` + `target.kind = "<studio_id>.<event_name>"` uses the reserved-namespace path that bypasses studio dispatch and emits the event directly. Both studios use this path for all their events.
- `input = "record_event"` for all `system=sag` calls. Informational.
- `payload` = kind-specific. See §6.
- `session_id` = stable per app mount.
- `intent_user` = user's raw text. Required on `suggested_op`, `suggestion_ambiguous`, `received_input`. Optional/omitted on `skills_selected`, `suggestion_rejected`, `api_error`, `studio_ready`.
- `intent_ai` = Gemini's `{ model, confidence }`. Required on `suggested_op`, `suggestion_ambiguous`. Omitted on SkillCatalog events.
- `trace_id` = shared across one interaction's chain.

Response: same as B §4.4 — returns the persisted event with `sequence`, `id`, etc.

### 4.4 GET /api/events — poll for event stream

```
GET /api/events?since_sequence=0&limit=50
X-Agent-Key: <key>
```

Response payload contains `events[]` where `payload`, `intent_user`, `intent_ai` are **JSON strings** (serialized twice). Parse with `JSON.parse()` before rendering. (Same gotcha B documented in §4.5.)

### 4.5 GET /api/sag/catalog

Use once at startup to verify catalog registration. Should return all eight event kinds from §3.12. If any kind is missing, halt and show error: "Catalog not seeded — run `python3 bootstrap.py`."

---

## §5 — Gemini 3.5 Flash Integration

### 5.1 Model and SDK

Model ID: `gemini-3.5-flash`
SDK: `@google/genai`

```typescript
import { GoogleGenAI } from "@google/genai";

const ai = new GoogleGenAI({ apiKey: import.meta.env.VITE_GEMINI_API_KEY });

const response = await ai.models.generateContent({
  model: "gemini-3.5-flash",
  contents: userText,
  config: {
    tools: [{ functionDeclarations: [SELECT_SKILLS_FN] }],
    systemInstruction: SYSTEM_INSTRUCTION,
    thinkingConfig: { thinkingLevel: "LOW" },
  },
});
```

### 5.2 The Declared Function — `select_skills`

C's POC has exactly one function (in contrast to B's four), reflecting C's narrower vertical:

```typescript
const SELECT_SKILLS_FN = {
  name: "select_skills",
  description: "Select one or more mock skills from the SkillCatalog by their IDs.",
  parameters: {
    type: "object",
    properties: {
      ids: {
        type: "array",
        items: { type: "string" },
        description: "List of skill IDs to select. Available IDs: rag_basic, rag_advanced, kg_extract, kg_visualize, doc_summarize, doc_qna.",
      },
      confidence: {
        type: "number",
        description: "Confidence (0.0–1.0) that the selected IDs correctly match the user's intent. Lower this if the user's intent is unclear.",
      },
    },
    required: ["ids", "confidence"],
  },
};
```

### 5.3 System Instruction

```
You are the GeminiSuggester studio. You translate natural-language requests into a select_skills tool call. Only the six skill IDs listed are valid. If the user's request matches one or more IDs clearly, return them with high confidence (>= 0.7). If the request is vague or could map to multiple distinct skill sets, return confidence below 0.6 — the system will treat this as ambiguous and ask the user to clarify. Never invent IDs that are not in the listed set.
```

### 5.4 Where Gemini Is Called

**Direct from frontend** via `@google/genai`. Same approach as B's §5.4. No proxy server.

### 5.5 Parsing Gemini's Response — Confidence and Ambiguity Rules

After `generateContent`:

- If `response.candidates[0].content.parts` contains exactly one `functionCall` part with `name = "select_skills"` and valid args:
  - If `confidence >= 0.6` AND `ids.length >= 1` AND all `ids` are in the valid set: **Path 1 Confirm-eligible** → emit `gemini_suggester.suggested_op`.
  - If `confidence < 0.6`: **Path 3 Ambiguous** → emit `gemini_suggester.suggestion_ambiguous`.
  - If `ids.length === 0`: **Path 3 Ambiguous** → emit with `reason: "no_skills_selected"`.
  - If any `id` is not in the valid set: **Path 3 Ambiguous** → emit with `reason: "invalid_id_returned"`.
- If zero `functionCall` parts: **Path 3 Ambiguous** → emit with `reason: "no_function_call"`.
- If more than one `functionCall` part: **Path 3 Ambiguous** → emit with `reason: "multiple_function_calls"`.
- If `generateContent` throws (network, quota, 4xx, 5xx): **Path 4 API Error** → emit `gemini_suggester.api_error` with `{reason: <error_message>, original_input}`.

---

## §6 — SAG Catalog Registration

Use a `poc-seam-c/bootstrap.py` script that registers all eight kinds via direct SQLite write to `sag_catalog`. Mirror B's `bootstrap.py` pattern (Option B in B's §6).

### Payload schemas

```python
KINDS = [
    ("gemini_suggester.studio_ready",       "1.0", {"studio_id": "string", "kinds": "list"}),
    ("gemini_suggester.received_input",     "1.0", {"raw_text": "string"}),
    ("gemini_suggester.suggested_op",       "1.0", {"target": "string", "op": "string", "ids": "list", "confidence": "number", "raw_text": "string"}),
    ("gemini_suggester.suggestion_rejected","1.0", {"target": "string", "op": "string", "ids": "list", "reason": "string"}),
    ("gemini_suggester.suggestion_ambiguous","1.0",{"raw_text": "string", "reason": "string", "alternatives": "list"}),
    ("gemini_suggester.api_error",          "1.0", {"reason": "string", "original_input": "string"}),
    ("skill_catalog.studio_ready",          "1.0", {"studio_id": "string", "kinds": "list", "available_ids": "list"}),
    ("skill_catalog.skills_selected",       "1.0", {"ids": "list", "source_trace_id": "string"}),
]
```

The bootstrap script must be **idempotent** — re-running it after a backend restart should not duplicate entries. Check `SELECT 1 FROM sag_catalog WHERE kind = ? AND schema_version = ?` before inserting.

### Owner studio mapping

- `gemini_suggester.*` → `owner_studio = "gemini_suggester"`
- `skill_catalog.*` → `owner_studio = "skill_catalog"`

---

## §7 — The Four Event Paths

Every user interaction follows exactly one of these. All four MUST be demonstrably reachable in the UI.

### Path 1 — Suggest → Confirm (happy path)

Precondition: Gemini returns one `functionCall` with `confidence >= 0.6` and valid `ids`.

Event sequence (must appear in this order in `/api/events`):

```
1. gemini_suggester.received_input        trace_id=T1  payload.raw_text="load the rag ones"
2. gemini_suggester.suggested_op          trace_id=T1  payload.{target:"skill_catalog", op:"select_skills", ids:["rag_basic","rag_advanced"], confidence:0.82}
3. skill_catalog.skills_selected          trace_id=T1  payload.{ids:["rag_basic","rag_advanced"], source_trace_id:"T1"}
```

The **triple-fact-across-studios** structure: three events, two studios, one trace_id. The interpretation (Event 2) and the action (Event 3) are independently auditable.

### Path 2 — Suggest → Reject

Same as Path 1 through Event 2. User clicks Reject.

```
1. gemini_suggester.received_input        trace_id=T2
2. gemini_suggester.suggested_op          trace_id=T2
3. gemini_suggester.suggestion_rejected   trace_id=T2  payload.{..., reason:"user_rejected"}
```

No `skill_catalog.skills_selected` event for this trace. The rejection is a fact.

### Path 3 — Suggest → Ambiguous

Precondition: low confidence, no function call, multiple calls, or invalid ids.

```
1. gemini_suggester.received_input        trace_id=T3
2. gemini_suggester.suggestion_ambiguous  trace_id=T3  payload.{raw_text, reason, alternatives:[]}
```

Two events, same trace. Confirm button disabled. SkillCatalog remains untouched. No `suggested_op`, no `skills_selected`.

### Path 4 — API Error (Gemini fails)

Precondition: `generateContent` throws.

```
1. gemini_suggester.received_input        trace_id=T4
2. gemini_suggester.api_error             trace_id=T4  payload.{reason, original_input}
```

GeminiSuggester lifecycle indicator transitions to `errored`. The next user input attempt resets it to `loaded`. SkillCatalog stays `loaded` throughout.

---

## §8 — UI Surface Specification

### 8.1 Overall Layout

Single-page Vite app, single column with three stacked regions:

```
┌─────────────────────────────────────────────────────────┐
│  Lifecycle Header                                       │
│  [GeminiSuggester ●loaded]  [SkillCatalog ●loaded]      │
│  Session: poc-seam-c-<truncated>                        │
├─────────────────────────────────────────────────────────┤
│  Studio Region                                          │
│  ┌────────────────┐  ┌────────────────────────────────┐│
│  │ GeminiSuggester│  │ SkillCatalog                   ││
│  │ ────────────── │  │ ──────────────                 ││
│  │ [textarea]     │  │ Available skills:              ││
│  │ [Ask Gemini]   │  │   • rag_basic                  ││
│  │                │  │   • rag_advanced               ││
│  │ Suggestion:    │  │   • kg_extract                 ││
│  │ select_skills  │  │   • kg_visualize               ││
│  │ ids: [...]     │  │   • doc_summarize              ││
│  │ conf: 0.82     │  │   • doc_qna                    ││
│  │ [Confirm][Rej] │  │                                ││
│  │                │  │ Selected: (none yet)           ││
│  └────────────────┘  └────────────────────────────────┘│
├─────────────────────────────────────────────────────────┤
│  Event Panel (filtered to current session)              │
│  [seq] [kind]                            [trace] [time] │
└─────────────────────────────────────────────────────────┘
```

### 8.2 Lifecycle Header

- Strip at the top showing both studios with a colored dot:
  - **green** = `loaded`
  - **red** = `errored`
  - **gray** = `loading` (initial state before `studio_ready` event lands)
- Studio name + state derived **from the event log**, not from internal state. Lifecycle is observable.
- Session ID truncated to 8 chars (e.g., `poc-seam-c-a1b2c3d4`).

### 8.3 GeminiSuggester Region

- `<textarea>` placeholder "Describe what skills to load…"
- "Ask Gemini" button — disabled while a suggestion is pending decision OR while the studio is `errored`.
- Suggestion preview card (shown when `gemini_suggester.suggested_op` is the latest event for the current trace):
  - `operation:` `select_skills`
  - `ids:` `["rag_basic", "rag_advanced"]`
  - `confidence:` `0.82` (color: green ≥0.8, amber 0.6–0.79, hidden when <0.6 since that's ambiguous)
  - `trace_id:` truncated to 8 chars
  - `[Confirm]` `[Reject]`
- Ambiguous state card (when latest event is `gemini_suggester.suggestion_ambiguous`):
  - "Ambiguous — confidence X.X" or "Ambiguous — `<reason>`"
  - `[Clear]` button only (no Confirm)
- Error state card (when latest event is `gemini_suggester.api_error`):
  - "Gemini API error: `<reason>`"
  - `[Retry]` button — clears the error and re-enables input.

### 8.4 SkillCatalog Region

- Static list of six mock skill IDs with names:
  - `rag_basic` — Basic RAG
  - `rag_advanced` — Advanced RAG
  - `kg_extract` — Knowledge graph extraction
  - `kg_visualize` — Knowledge graph visualization
  - `doc_summarize` — Document summarization
  - `doc_qna` — Document Q&A
- "Selected" indicator below the list — shows the IDs from the most recent `skill_catalog.skills_selected` event in the current session.
- Selected skills get a visual highlight (border + background tint).
- When SkillCatalog sees `gemini_suggester.suggestion_rejected` for a trace it was about to act on, it does nothing (rejection is purely informational to it).

### 8.5 Event Panel

- Right-most or bottom region (responsive).
- Polls `GET /api/events?since_sequence=<max>&limit=50` every 800ms.
- Filters client-side to `event.session_id === currentSessionId`.
- Each row:
  - sequence number
  - kind (color-coded by studio: indigo for `gemini_suggester.*`, teal for `skill_catalog.*`)
  - trace_id (truncated to 8 chars)
  - timestamp (HH:MM:SS)
- Click row to expand JSON payload.
- Auto-scroll to bottom on new events.

### 8.6 Empty State

If the filtered event list is empty: "No events yet. Type a request above to start."

### 8.7 Backend-unreachable State

Top banner: "Backend unavailable at http://127.0.0.1:8000". All input disabled.

---

## §9 — Auditability Requirement

**R1:** Every user input that triggers a Gemini call MUST produce at minimum two SAG events (`gemini_suggester.received_input` followed by one of `suggested_op`, `suggestion_ambiguous`, or `api_error`) before the UI updates with any result.

**R2:** `skill_catalog.skills_selected` MUST NOT fire unless a `gemini_suggester.suggested_op` event with the same `trace_id` was previously recorded in the same session.

**R3:** Confirm reuses the suggestion's `trace_id` for the `skills_selected` event. Reject reuses it for the `suggestion_rejected` event.

**R4:** `studio_ready` events MUST fire on app mount for both studios, recording `studio_id` and the kinds they own. The lifecycle header derives state from these events alone — there is no in-memory "are you loaded?" flag.

**R5:** Constraints R1–R4 are verifiable from `GET /api/events` alone. The event log is the source of truth.

**R6:** When GeminiSuggester emits `api_error`, the SkillCatalog studio must continue to receive and parse the event panel polls. The bus is not affected by one studio's failure.

---

## §10 — Mechanical Acceptance Criteria

The POC is accepted if and only if every AC below passes. Each is verifiable from `GET /api/events` or by interacting with the UI.

**AC-01 — Catalog seeded.** After `python3 bootstrap.py` runs against the running backend, `GET /api/sag/catalog` returns all eight kinds from §3.12, each with `owner_studio` matching its namespace.

**AC-02 — Studios announce themselves on mount.** Within 2 seconds of app mount, two `studio_ready` events appear in `/api/events` for the current session — one for each studio. Each carries the studio's `studio_id` and `kinds` list.

**AC-03 — NL submit emits received_input within 1s.** Typing "load the rag ones" + Submit causes one `gemini_suggester.received_input` event with `payload.raw_text` matching the input, within 1 second.

**AC-04 — Suggestion event appears with correct shape within 5s.** Within 5 seconds of AC-03, a `gemini_suggester.suggested_op` event appears with:
- `payload.target = "skill_catalog"`
- `payload.op = "select_skills"`
- `payload.ids` is a non-empty array of valid skill IDs
- `payload.confidence` is a number in `[0, 1]`
- `trace_id` matches the AC-03 event's trace_id
- `intent_user.raw_text` matches the input
- `intent_ai.model = "gemini-3.5-flash"`

**AC-05 — Triple-fact across studios on Confirm.** Clicking Confirm produces the linked event chain `received_input → suggested_op → skill_catalog.skills_selected`, all with the same `trace_id`. The `skills_selected` event's `payload.ids` matches the `suggested_op`'s `payload.ids`. The SkillCatalog UI shows the selected skills highlighted.

**AC-06 — Studio-encapsulation invariant.** Inspecting `/api/events` for the current session: no `skill_catalog.skills_selected` event exists without a preceding `gemini_suggester.suggested_op` at the matching `trace_id`. This is the load-bearing invariant.

**AC-07 — Reject path is a fact, not silence.** Clicking Reject produces `gemini_suggester.suggestion_rejected` with the same `trace_id` as the suggestion. No `skills_selected` for that trace. SkillCatalog highlight does not change.

**AC-08 — Ambiguous path reachable.** Submitting a vague phrase (e.g. "do something useful") produces `gemini_suggester.suggestion_ambiguous` with `reason` populated and no `suggested_op`. Confirm is disabled. SkillCatalog untouched.

**AC-09 — API error is a typed event, not a crash.** Forcing a Gemini failure (e.g. invalid API key or unplugging network) produces `gemini_suggester.api_error` with `{reason, original_input, trace_id}`. The lifecycle header shows GeminiSuggester as `errored`. SkillCatalog remains `loaded`. Submitting again after clicking Retry transitions GeminiSuggester back to `loaded`.

**AC-10 — Lifecycle observability.** The lifecycle header derives `loaded` / `errored` state from the event log. Forcing AC-09 visibly flips the indicator. Restarting the backend (then waiting for next poll cycle) shows both studios returning to `loaded` once `studio_ready` events are re-emitted on remount.

**AC-11 — Session filter isolates events.** Open the POC in two browser tabs. Each tab generates a fresh session_id and only displays its own session's events. Verified by inspecting both panels after exercising Path 1 in each.

**AC-12 — TypeScript builds without errors.** `cd poc-seam-c && npx tsc --noEmit` exits 0.

---

## §11 — Build Notes (track inline)

Track AC pass/fail inline as you build:

```
AC-01 catalog seeded:           [ ]
AC-02 studio_ready emitted:     [ ]
AC-03 received_input <1s:       [ ]
AC-04 suggested_op shape:       [ ]
AC-05 triple-fact Confirm:      [ ]
AC-06 encapsulation invariant:  [ ]
AC-07 reject is a fact:         [ ]
AC-08 ambiguous reachable:      [ ]
AC-09 api_error typed:          [ ]
AC-10 lifecycle observable:     [ ]
AC-11 session filter:           [ ]
AC-12 tsc --noEmit clean:       [ ]
```

Record deviations from the contract in `REVIEW.md` with the section they affect.

---

## §12 — File Structure

Build these files and no others. Deviations only with REVIEW.md justification.

```
poc-seam-c/
├── c-poc-spec.md                       (this file — do not modify)
├── START-HERE.md                       (existing — do not modify)
├── REVIEW.md                           (write at the end — protocol findings)
├── seam-comparison.md                  (write after B reaches completed)
├── .env.local                          (VITE_GEMINI_API_KEY, VITE_AGENT_KEY — do not commit)
├── .gitignore
├── package.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── vite.config.ts
├── index.html
├── bootstrap.py                        (catalog seed — idempotent)
└── src/
    ├── main.tsx
    ├── App.tsx                         (composes LifecycleHeader + two studios + EventPanel)
    ├── types.ts                        (SAGEvent, GeminiSuggestion, StudioState DTOs)
    ├── session.ts                      (sessionId React context provider)
    ├── api/
    │   ├── sag.ts                      (postOperation, getEvents — includes X-Agent-Key)
    │   └── gemini.ts                   (callGemini → typed result with confidence)
    ├── studios/
    │   ├── GeminiSuggester.tsx         (textarea, suggestion card, owns gemini_suggester.* events)
    │   └── SkillCatalog.tsx            (skill list, highlight on skills_selected event)
    └── components/
        ├── LifecycleHeader.tsx         (reads event log, shows studio states)
        └── EventPanel.tsx              (polling, session-filtered, click-to-expand)
```

### vite.config.ts

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 3001,
    allowedHosts: ['.trycloudflare.com', '.ngrok-free.dev', '.ngrok.io', 'localhost'],
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
```

Port `3001` to avoid clash with B's `3000`.

### package.json — key deps (mirror hub/ + B exactly)

```json
{
  "dependencies": {
    "react": "^19.2.6",
    "react-dom": "^19.2.6",
    "@google/genai": "^0.14.0"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^6.0.1",
    "typescript": "~6.0.2",
    "vite": "^8.0.12",
    "@types/react": "^19.2.14",
    "@types/react-dom": "^19.2.3"
  }
}
```

Check `@google/genai`'s resolved version at install time; record any drift in REVIEW.md.

---

## §13 — Build Sequence

1. Read required files per §0.5.
2. Create `.gitignore`, `package.json`, `tsconfig*.json`, `index.html`, `vite.config.ts`.
3. `cd poc-seam-c && npm install`.
4. Write `bootstrap.py` (mirror B's pattern; eight kinds).
5. (User action) Backend running + agent key registered + `.env.local` populated.
6. Run `python3 bootstrap.py`. Verify with `curl GET /api/sag/catalog` — all eight kinds present.
7. Create `src/types.ts`, `src/session.ts`, `src/api/sag.ts`, `src/api/gemini.ts`.
8. Create `src/studios/GeminiSuggester.tsx`, `src/studios/SkillCatalog.tsx`.
9. Create `src/components/LifecycleHeader.tsx`, `src/components/EventPanel.tsx`.
10. Create `src/App.tsx`, `src/main.tsx`.
11. Run `npx tsc --noEmit` — must exit 0 (AC-12).
12. Run `npm run dev`. Manually exercise all four paths (AC-02 through AC-11).
13. Write `REVIEW.md` — findings on SAG protocol (catalog gap, dispatch path skip, activationEvents gap, anything that surprised the build).
14. After B's billboard shows `completed`: write `seam-comparison.md` synthesizing B + C findings.

---

## §14 — Edge Cases

- **Gemini API errors** → Path 4 (§7). No fallback, no retry, failure-as-fact.
- **Malformed Gemini args** (missing `ids`, wrong type) → treat as Path 3 ambiguous with `reason: "malformed_args"`. No repair attempt.
- **SAG POST returns 400 `sag.input_not_declared`** → bootstrap was not run or the kind name is wrong. Halt with error banner; do not auto-retry.
- **SAG POST returns 401** → `X-Agent-Key` missing or wrong. Halt with error banner.
- **Rapid resubmission** while a suggestion is pending: Submit button is disabled until current trace closes (Confirm / Reject / Ambiguous / Error path completes).
- **Backend restart mid-session**: poll resumes on next 200 response. If `sag_catalog` was reset, bootstrap.py must be re-run. Do not silently recover — surface the error.
- **Session persistence**: React state only. Refresh = new session = new IDs. This is acceptable for the POC and required for AC-11.
- **Both studios sharing the React tree but not state**: enforce by giving each studio its own internal React state. The shared substrate is `/api/events` polled by both, plus the session_id context (read-only).

---

## §15 — What NOT to Build

- A central Bus/Router component. Studios poll independently.
- Studio dispatch via `target.studio` (proper SAG dispatch). This POC deliberately uses the reserved-namespace path; the proper path is REVIEW.md material.
- `activationEvents` declarations on studios. Deferred per §7 Q8.
- Internal Gemini retries. Failure-as-fact per §7 Q9.
- Real skill loading logic. SkillCatalog is a shell that shows highlighted IDs.
- Streaming Gemini responses. `generateContent` only.
- Multi-step chaining (Gemini suggests, then suggests something else). One suggestion per trace.
- Cross-session memory.
- WebSocket event streaming. Poll only.
- Dark/light theme toggle.
- Behavior trees, workflow automation.
- Any UI beyond the four components in §12 (LifecycleHeader, GeminiSuggester, SkillCatalog, EventPanel).
- Any backend changes.
- Any files outside `poc-seam-c/`.

---

## §16 — REVIEW.md template

At build end, write `poc-seam-c/REVIEW.md` covering:

- **Protocol findings.** What about SAG's contract fought you. Specifically: catalog registration (no HTTP endpoint), event-log JSON double-serialization, trace_id propagation, missing `activationEvents`, anything else.
- **Deliberate scope reductions.** Studio-dispatch-via-target-studio not exercised — note the implication. activationEvents deferred — note.
- **Encapsulation property report.** E1–E5 (§2) — pass / fail / partial / not-tested. Evidence.
- **What would change for production studios.** Concrete next steps for the studios architecture.
- **AC table.** All 12 AC PASS/FAIL with one-line evidence each.

---

## §17 — seam-comparison.md (write after B is `completed`)

Two columns: B's findings vs C's findings. Categories:
- Triple-fact structure — B proves triple-fact within one studio; C proves triple-fact across studios.
- Catalog registration friction — both POCs surfaced the missing HTTP endpoint; alignment confirmed.
- Event JSON double-serialization — both POCs hit it; surface as a backend tidiness ticket.
- trace_id propagation — B uses it within one Gemini interaction; C uses it across two studios.
- Anti-patterns avoided — what both POCs deliberately did not build.
- What B proves that C does not, and vice versa.
- Combined recommendation for studios architecture.

---

*End of contract. Build against §10. Report in REVIEW.md.*
