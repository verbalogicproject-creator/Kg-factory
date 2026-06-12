# Seam B POC — Handoff Contract

**Document:** `poc-seam-b/sonnet-poc-handoff.md`
**Version:** `seam-b-contract/1.0`
**Date:** 2026-06-12
**Target agent:** Sonnet 4.6 (cold start, no prior context)

This is a **build contract**, not documentation. Every section is load-bearing. Read all of it before writing code.

---

## §0 — Mission Statement

Build a minimal standalone POC that empirically demonstrates one specific architectural property: that SAG records Gemini's interpretation step AS A FACT, separately from — and prior to — the operation it recommends, making the interpretation itself auditable alongside the execution and any rejection. The POC is not a working studio. It is an audit trail prover. Success is defined entirely by §10. A beautiful UI that fails §10 is a failed POC. A plain UI that passes §10 is a passed POC.

---

## §0.5 — Working Directory Scope

You **MUST** confine all file writes to exactly:

```
/data/data/com.termux/files/home/kg-factory/poc-seam-b/
```

You **MUST NOT** modify any file outside that directory. Specifically:
- Do not edit `backend/` — the existing backend is a dependency, not your target.
- Do not edit `hub/`, `frontend/`, `modules/`, `CLAUDE.md`, or any root-level config.
- Do not edit `backend/sag.py` or `backend/main.py`.

You **MAY** read any file in the repository. The following reads are required before writing code:
- `/data/data/com.termux/files/home/kg-factory/backend/sag.py` — canonical SAG implementation.
- `/data/data/com.termux/files/home/kg-factory/backend/auth.py` — `X-Agent-Key` header requirement.
- `/data/data/com.termux/files/home/kg-factory/hub/package.json` — exact dependency versions to mirror.
- `/data/data/com.termux/files/home/kg-factory/hub/vite.config.ts` — proxy pattern to mirror.

If you believe a backend change is necessary, stop. Write the gap to the billboard (`§16`) and report it in build notes (`§11`). Do not make the change.

---

## §1 — The Three Seams

This POC exists because the project is paused to empirically validate architectural choices before committing to studio architecture. Three parallel POC lines are under study:

```
User intent (natural language)
        │
        ▼
┌───────────────────────────────────────────────────────┐
│  SEAM A  [ANTI-PATTERN — do not build]                │
│                                                       │
│  user → Gemini interprets → operation_call → SAG      │
│                                                       │
│  Gemini is IN the dispatch path. The operation that   │
│  gets recorded as a fact is Gemini's choice, not the  │
│  user's confirmed choice. Interpretation is           │
│  load-bearing. This breaks fact-arbitration.          │
└───────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────┐
│  SEAM B  [THIS POC]                                   │
│                                                       │
│  user → Gemini suggests → human confirms/rejects      │
│       → operation_call (or rejection) → SAG           │
│                                                       │
│  Gemini is ABOVE the dispatch path, advisory only.    │
│  The confirmation step makes the operation a fact.    │
│  Gemini's suggestion itself is also a recorded fact.  │
│  Triple-fact structure: suggestion + decision + result│
└───────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────┐
│  SEAM C  [OTHER POC — not this one]                   │
│                                                       │
│  Gemini AS a studio, encapsulated within the bus.     │
│  Out of scope for this build entirely.                │
└───────────────────────────────────────────────────────┘
```

This POC is Seam B only. Do not implement or reference Seam A or Seam C behavior.

---

## §2 — The Fact-Arbitration Property

kg-factory's load-bearing methodology: **interpretations drift; only recorded facts are arbitrable.**

In Seam A, Gemini's interpretation is what generates the operation call. The SAG record shows "this operation ran." It does not record "Gemini suggested this, which could have been different, and the user never had a gate." The interpretation becomes invisible load-bearing infrastructure.

In Seam B, the interpretation is explicitly recorded as its own fact (`gemini.suggestion_emitted`) before any operation fires. The user's confirmation or rejection is a second fact. The operation result (if confirmed) is a third fact. All three are queryable. You can replay: "what did Gemini think this meant, and did the user agree?" That question is answerable from the event log.

**Anti-pattern warning for Seam A:** Never let Gemini's function call result directly trigger a `POST /api/sag/operation` without an intervening user confirmation step. If you find yourself wiring Gemini's `functionCall` response directly to a SAG operation call without rendering a preview + Confirm button, you are building Seam A. Stop.

---

## §3 — MUST / MUST NOT Clauses

RFC 2119 semantics. This build is conformant only if every clause is satisfied.

**3.1** The POC **MUST** operate as a standalone Vite + React 19 + TypeScript app at `/data/data/com.termux/files/home/kg-factory/poc-seam-b/`.

**3.2** The POC **MUST NOT** be wired into `hub/` or `frontend/knowledge-graph-factory/`. It is standalone.

**3.3** Every SAG API call **MUST** include the `X-Agent-Key` header. The value comes from a registered agent key (see §4.3). Without this header all SAG endpoints return 401.

**3.4** The POC **MUST** record `gemini.suggestion_emitted` to SAG BEFORE rendering the preview card to the user. The event must land in the SAG log before the UI shows anything.

**3.5** The POC **MUST NOT** fire a SAG operation call (`POST /api/sag/operation` with the actual operation payload) unless a `gemini.suggestion_emitted` event has already been recorded in this session with a matching `trace_id`.

**3.6** On user confirmation, the POC **MUST** fire the actual operation via `POST /api/sag/operation` using the `{"system": "sag", "kind": "<kind>"}` target shape (see §4.4) with the `trace_id` from the suggestion event.

**3.7** On user rejection, the POC **MUST** fire `gemini.suggestion_rejected` via `POST /api/sag/operation` with the suggestion's `trace_id` as the `trace_id` field. No operation call fires.

**3.8** When Gemini returns confidence below 0.6 OR returns multiple alternatives, the POC **MUST** treat the result as ambiguous, fire `gemini.suggestion_ambiguous`, disable the Confirm button, and show an explicit "ambiguous — cannot confirm" state.

**3.9** The event panel **MUST** poll `GET /api/events` every 800ms and render the resulting stream. Auto-scroll to the latest event. The panel **MUST** show at minimum: `sequence`, `kind`, `trace_id` (truncated), and `timestamp`.

**3.10** The three event kinds `gemini.suggestion_emitted`, `gemini.suggestion_rejected`, and `gemini.suggestion_ambiguous` **MUST** be registered in the SAG catalog (via the mini-server's startup sequence — see §6) before the first frontend request.

**3.11** The Gemini integration **MUST** use function-calling (not free-text parsing) to produce structured suggestions. The four declared functions must map exactly to the operation set in §5.2.

**3.12** The POC **MUST NOT** send the Gemini function call result directly to SAG. It **MUST** route through the preview card + Confirm/Reject UI.

**3.13** The POC **MUST NOT** use streaming (`stream_generate_content`). Single-shot `generateContent` only.

**3.14** `GEMINI_API_KEY` **MUST** be read from environment, never hardcoded. See §5.3.

**3.15** All three event paths (Path 1 Confirm, Path 2 Reject, Path 3 Ambiguous — see §7) **MUST** be reachable from the UI. The test phrases in §10 must exercise all three paths.

**3.16** The POC **MUST** update the billboard file at `/data/data/com.termux/files/home/kg-factory/poc-seam-b/instructions-and-communication-billboard.md` per the protocol in §16. This is not optional.

**3.17** The backend at `http://127.0.0.1:8000` is treated as a running dependency. The POC **MUST NOT** start or modify the backend. If the backend is not running, show a clear error state.

---

## §4 — Backend SAG Integration Contract

### 4.1 Base URL

```
http://127.0.0.1:8000
```

The Vite dev server proxies `/api` to this URL (see §12 for `vite.config.ts` shape). All API calls from the frontend use relative paths (`/api/...`).

### 4.2 Authentication

All SAG endpoints require the `X-Agent-Key` header:

```
X-Agent-Key: <registered agent key>
```

An agent must be registered in the backend before the POC can call SAG. The mini-server startup script (see §12) should register an agent or you must instruct the user to do so manually. The key is not the same as `GEMINI_API_KEY`. It is a separate token issued by the kg-factory backend via `POST /api/agents/register` (check `backend/main.py` for the exact endpoint). Store the issued key in an env var (e.g. `POC_AGENT_KEY`) and read it in the frontend via `import.meta.env.VITE_AGENT_KEY`.

### 4.3 Agent Registration (one-time setup)

If no agent key exists, run:
```sh
curl -s -X POST http://127.0.0.1:8000/api/agents/register \
  -H "Content-Type: application/json" \
  -d '{"agent_id": "poc-seam-b", "capabilities": ["read", "write"]}'
```
The response contains the `api_key`. Write it to `poc-seam-b/.env.local` as `VITE_AGENT_KEY=<value>`.

Verify by calling:
```sh
curl -s http://127.0.0.1:8000/api/sag/catalog \
  -H "X-Agent-Key: <value>"
```
If you get a 200 with a catalog list, auth works.

### 4.4 POST /api/sag/operation

This is the single mutation endpoint. All SAG event writes go through here.

Request body (`SAGOperationRequest`):
```json
{
  "target": { "system": "sag", "kind": "gemini.suggestion_emitted" },
  "input": "record_event",
  "payload": { ... },
  "session_id": "poc-seam-b-<uuid>",
  "intent_user": { "raw_text": "load the rag-graph-pipeline studio" },
  "intent_ai": { "model": "gemini-3.5-flash", "confidence": 0.9 },
  "trace_id": "<uuid-of-this-suggestion>"
}
```

Field notes:
- `target.system` = `"sag"` and `target.kind` = the full `"<namespace>.<event_name>"` kind string. This is the SAG v1 "reserved namespace path" in `sag.py:operation_call()`. It bypasses studio dispatch and emits the event directly.
- `input` = `"record_event"` for all `system=sag` calls. It is informational only per sag.py v1.
- `payload` = the event-kind-specific payload. See §6 for each kind's schema.
- `session_id` = a stable string for this POC session (generate once on app mount, store in React state).
- `intent_user` = the user's raw natural language text (always present for suggestion events).
- `intent_ai` = Gemini's model name + confidence (present on suggestion events; the suggestion payload itself goes in `payload`).
- `trace_id` = a UUIDv7 or UUID4 you generate on the frontend. Link all three events in a confirm/reject chain by reusing the same `trace_id`. The suggestion event creates the trace; the confirm/reject event closes it.

Response:
```json
{
  "event": {
    "id": "<uuid>",
    "timestamp": "2026-06-12T10:01:23.456789+00:00",
    "session_id": "poc-seam-b-<uuid>",
    "trace_id": "<uuid>",
    "kind": "gemini.suggestion_emitted",
    "schema_version": "1.0",
    "studio": "gemini",
    "source_node": null,
    "target_node": null,
    "payload": { ... },
    "intent_user": { "raw_text": "..." },
    "intent_ai": { "model": "gemini-3.5-flash", "confidence": 0.9 },
    "caller_id": "poc-seam-b",
    "sequence": 42
  }
}
```

On error (400 = rejected by SAG, 401 = missing/bad key, 500 = internal):
```json
{ "detail": "<error message>" }
```

**The kind must be in the SAG catalog or the call returns 400 with `sag.input_not_declared`.** This is why §6's catalog registration must happen before the first frontend request.

### 4.5 GET /api/events

Poll this to display the event stream.

```
GET /api/events?since_sequence=0&limit=50
X-Agent-Key: <key>
```

Query params:
- `since_sequence` (int, default 0): return only events with sequence > this value. Use the max sequence from the last poll to paginate forward efficiently.
- `limit` (int, default 100): max events to return.

Response:
```json
{
  "events": [
    {
      "event_id": "<uuid>",
      "event_type": "gemini.suggestion_emitted",
      "sequence": 42,
      "timestamp": "2026-06-12T10:01:23.456789+00:00",
      "session_id": "poc-seam-b-<uuid>",
      "trace_id": "<uuid>",
      "payload": "{ ... }",
      "studio": "gemini",
      "intent_user": "{ ... }",
      "intent_ai": "{ ... }",
      "caller_id": "poc-seam-b"
    }
  ]
}
```

Note: `payload`, `intent_user`, `intent_ai` are JSON strings in this response (serialized twice). Parse them with `JSON.parse()`.

**Filter to POC session**: the events endpoint returns all events. In the UI, filter to `session_id === currentSessionId` client-side, or display all (acceptable for a POC).

### 4.6 GET /api/sag/catalog

Use this to verify catalog registration at startup. Not polled; call once.

```
GET /api/sag/catalog
X-Agent-Key: <key>
```

Response:
```json
{
  "catalog": [
    {
      "kind": "gemini.suggestion_emitted",
      "schema_version": "1.0",
      "payload_schema": { ... },
      "owner_studio": "gemini",
      "registered_at": "..."
    }
  ]
}
```

---

## §5 — Gemini 3.5 Flash Integration

### 5.1 Model and SDK

Model ID: `gemini-3.5-flash`

Use the `@google/genai` JavaScript SDK:

```sh
npm install @google/genai
```

The relevant API from `gemini-sdk/sdk-docs/basic/3.5-flash.md`:

```typescript
import { GoogleGenAI } from "@google/genai";

const ai = new GoogleGenAI({ apiKey: import.meta.env.VITE_GEMINI_API_KEY });

const response = await ai.models.generateContent({
  model: "gemini-3.5-flash",
  contents: userText,
  config: {
    tools: [{ functionDeclarations: OPERATION_FUNCTIONS }],
    thinkingConfig: { thinkingLevel: "LOW" },  // low = faster, cheaper for this use case
  },
});
```

### 5.2 The Four Declared Functions

These map exactly to the operation set the POC proves. Declare them as `FunctionDeclaration` objects:

```typescript
const OPERATION_FUNCTIONS = [
  {
    name: "load_studio",
    description: "Load a studio into the active session so the user can work with it.",
    parameters: {
      type: "object",
      properties: {
        studio_id: {
          type: "string",
          description: "The identifier of the studio to load, e.g. 'rag-graph-pipeline', 'node-studio'.",
        },
      },
      required: ["studio_id"],
    },
  },
  {
    name: "unload_studio",
    description: "Unload a currently loaded studio from the active session.",
    parameters: {
      type: "object",
      properties: {
        studio_id: {
          type: "string",
          description: "The identifier of the studio to unload.",
        },
      },
      required: ["studio_id"],
    },
  },
  {
    name: "register_studio",
    description: "Register a new studio with the SAG bus so it becomes available for loading.",
    parameters: {
      type: "object",
      properties: {
        studio_id: {
          type: "string",
          description: "The identifier of the studio to register.",
        },
        namespace: {
          type: "string",
          description: "The SAG namespace (lowercase letters and underscores only) for this studio.",
        },
      },
      required: ["studio_id", "namespace"],
    },
  },
  {
    name: "record_note",
    description: "Record a free-text note in the SAG event log for the current session.",
    parameters: {
      type: "object",
      properties: {
        text: {
          type: "string",
          description: "The note text to record.",
        },
      },
      required: ["text"],
    },
  },
];
```

### 5.3 Environment Variables

`VITE_GEMINI_API_KEY` — the Google Gemini API key. Read from `poc-seam-b/.env.local`. Never commit it.

The backend reads `GEMINI_API_KEY` from its own env chain (irrelevant to this POC). This POC calls Gemini directly from the frontend or from a thin proxy. See §5.4.

### 5.4 Where Gemini Is Called

**Preferred approach (simpler):** Call Gemini directly from the frontend using `@google/genai`. The API key is in `VITE_GEMINI_API_KEY`. No proxy server needed. CORS is not a concern because `generativelanguage.googleapis.com` allows browser requests with an API key in the URL or header.

**Alternative:** A thin FastAPI mini-server at `poc-seam-b/server.py` that handles the Gemini call and also registers the catalog kinds (§6) on startup. Use this only if the direct browser approach has CORS problems with the Gemini API.

If you use the mini-server, it should be a separate process from the main backend (e.g. port 8001) and the frontend proxies `/gemini` to it, keeping `/api` proxied to port 8000.

### 5.5 Parsing Gemini's Response

After `generateContent`, check `response.candidates[0].content.parts`:
- If a part has `functionCall`, Gemini chose a function. Extract `functionCall.name` and `functionCall.args`.
- If no `functionCall` part exists, Gemini did not map the input to any function. Treat as ambiguous.

Extract confidence: Gemini's `generateContent` does not return a numeric confidence by default. To get a confidence signal, use one of:
- Request a JSON-schema structured output alongside function calling (possible in Gemini 3.x).
- Add a system instruction asking Gemini to include a `confidence` field (0.0–1.0) in its function arguments. Add `confidence` as a parameter to all four functions with `description: "Confidence level from 0.0 to 1.0 that this is the correct interpretation."`.
- Alternatively, treat "no alternatives" as confidence 1.0 and "multiple function calls returned" as ambiguous.

**Recommended simplification for POC:** Add `confidence` as an optional float parameter to all four functions. If `confidence < 0.6` in the returned args, mark as ambiguous. If Gemini returns zero function calls, mark as ambiguous. If Gemini returns more than one `functionCall` part, mark as ambiguous.

---

## §6 — SAG Catalog Registration

The three POC event kinds are in the `gemini` namespace and must be registered in `sag_catalog` before the first operation call. There is no HTTP endpoint for catalog registration in the current backend. Use one of:

**Option A (recommended for mini-server approach):** The `server.py` startup sequence imports `sag` from `backend/sag.py` (adjust `sys.path`) and calls the internal catalog insert directly:

```python
import sqlite3, json, sys
sys.path.insert(0, "/data/data/com.termux/files/home/kg-factory/backend")
import sag as sag_module

DB_PATH = "/data/data/com.termux/files/home/kg-factory/backend/master-kg.db"

def register_gemini_kinds(db_path: str) -> None:
    now = sag_module._now_utc_iso()
    kinds = [
        ("gemini.suggestion_emitted", "1.0",
         {"operation": {"type": "string", "required": True},
          "args": {"type": "object", "required": True},
          "confidence": {"type": "number", "required": True},
          "raw_text": {"type": "string", "required": True}},
         "gemini"),
        ("gemini.suggestion_rejected", "1.0",
         {"operation": {"type": "string", "required": True},
          "reason": {"type": "string", "required": False}},
         "gemini"),
        ("gemini.suggestion_ambiguous", "1.0",
         {"raw_text": {"type": "string", "required": True},
          "reason": {"type": "string", "required": True}},
         "gemini"),
    ]
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    for kind, version, payload_schema, owner in kinds:
        cursor.execute(
            "SELECT 1 FROM sag_catalog WHERE kind = ? AND schema_version = ?",
            (kind, version)
        )
        if cursor.fetchone():
            continue
        cursor.execute(
            "INSERT INTO sag_catalog "
            "(kind, schema_version, payload_schema, intent_user_schema, intent_ai_schema, owner_studio, registered_at) "
            "VALUES (?, ?, ?, NULL, NULL, ?, ?)",
            (kind, version, json.dumps(payload_schema), owner, now)
        )
    conn.commit()
    conn.close()
```

**Option B (direct frontend approach, no mini-server):** Create a `bootstrap.py` script in `poc-seam-b/` that registers the kinds and is run once before the dev server. Document in `§11` that the user must run `python3 bootstrap.py` before `npm run dev`.

**Payload schemas** (these are the canonical shapes for each kind):

### gemini.suggestion_emitted

```json
{
  "operation": "load_studio",
  "args": { "studio_id": "rag-graph-pipeline", "confidence": 0.92 },
  "confidence": 0.92,
  "raw_text": "load the rag-graph-pipeline studio"
}
```

`intent_user`: `{ "raw_text": "load the rag-graph-pipeline studio" }`
`intent_ai`: `{ "model": "gemini-3.5-flash", "confidence": 0.92 }`

### gemini.suggestion_rejected

```json
{
  "operation": "load_studio",
  "args": { "studio_id": "rag-graph-pipeline" },
  "reason": "user rejected"
}
```

`trace_id` = same as the corresponding `suggestion_emitted` trace_id.

### gemini.suggestion_ambiguous

```json
{
  "raw_text": "do the thing",
  "reason": "confidence below threshold (0.42 < 0.6)"
}
```

`trace_id` = generated fresh for this event (no downstream events will close it).

---

## §7 — The Three Event Paths

Every user flow through the POC follows exactly one of these paths. All three MUST be demonstrably reachable.

### Path 1 — Suggest → Confirm (happy path)

Precondition: Gemini returns a `functionCall` with `confidence >= 0.6`.

Event sequence (must appear in this order in `GET /api/events`):
```
1. gemini.suggestion_emitted   trace_id=T1   payload.operation="load_studio"
2. sag.studio_loaded           trace_id=T1   (or the equivalent kind for the confirmed op)
```

Actually, for the four operations in §5.2, the confirmed operation is recorded as:
- For `record_note`: `POST /api/sag/operation` with `target={"system":"sag","kind":"meta.system_notice"}` and payload `{"text": <note>, "severity": "info"}`. `meta.system_notice` is in the bootstrap catalog.
- For `load_studio`: `POST /api/sag/operation` with `target={"system":"sag","kind":"sag.studio_loaded"}` and payload `{"studio_id": <id>}`. `sag.studio_loaded` is in the bootstrap catalog.
- For `unload_studio`: `POST /api/sag/operation` with `target={"system":"sag","kind":"sag.studio_unloaded"}` and payload `{"studio_id": <id>}`.
- For `register_studio`: `POST /api/sag/operation` with `target={"system":"sag","kind":"sag.studio_registered"}` and payload `{"studio_id": <id>}`.

All four operation kinds (`sag.studio_loaded`, `sag.studio_unloaded`, `sag.studio_registered`, `meta.system_notice`) are in the bootstrap catalog already. No extra registration needed for the confirmed operations.

**The triple-fact structure for Path 1:**
```
Event 1: gemini.suggestion_emitted  — "Gemini thought this is what you meant"
Event 2: (the actual confirmed op)  — "User confirmed; the operation ran"
```
Both linked by the same `trace_id`. The interpretation (Event 1) and the execution (Event 2) are separate, auditable facts.

### Path 2 — Suggest → Reject

Precondition: Gemini returns a `functionCall` with `confidence >= 0.6`, but user clicks Reject.

Event sequence:
```
1. gemini.suggestion_emitted   trace_id=T2   payload.operation="load_studio"
2. gemini.suggestion_rejected  trace_id=T2   payload.operation="load_studio" payload.reason="user rejected"
```

No operation call fires. Two events, same `trace_id`. The rejection is a fact.

### Path 3 — Suggest → Ambiguous

Precondition: Gemini returns `confidence < 0.6` OR zero `functionCall` parts OR multiple `functionCall` parts.

Event sequence:
```
1. gemini.suggestion_ambiguous   trace_id=T3   payload.raw_text="..." payload.reason="confidence below threshold (0.42 < 0.6)"
```

One event. Confirm button is disabled. The user cannot confirm. They can only clear the input and try again.

---

## §8 — UI Surface Specification

### 8.1 Overall Layout

Single-page app, two columns on desktop, stacked on mobile:
- Left column (60%): Input area + suggestion preview card
- Right column (40%): Event panel (scrolling log)

### 8.2 Input Area

- `<textarea>` with placeholder "Describe what you want to do..." (full width, 3-4 rows)
- Submit button: "Ask Gemini" (disabled while a suggestion is pending confirmation)
- Session ID display (small text, top-right of input area): `Session: poc-seam-b-<truncated-uuid>`
- Status indicator: a colored dot — green = backend healthy, red = backend unreachable, amber = pending

### 8.3 Suggestion Preview Card

Shown only when a suggestion is available. Hidden when no suggestion is pending.

Contents:
```
┌─────────────────────────────────────────────────────┐
│ SUGGESTED OPERATION                    [confidence] │
│                                                     │
│ Operation:  load_studio                             │
│ Arguments:  { studio_id: "rag-graph-pipeline" }     │
│                                                     │
│ Your text:  "load the rag-graph-pipeline studio"    │
│                                                     │
│ Trace ID:   01927a4b-...  (truncated)               │
│                                                     │
│  [Confirm]   [Reject]                               │
│                                                     │
│  (or, if ambiguous:)                                │
│  AMBIGUOUS — confidence 0.42 < threshold 0.6        │
│  Reason: confidence below threshold                 │
│  [Confirm — disabled]  [Clear]                      │
└─────────────────────────────────────────────────────┘
```

Colors: dark background (`#0a0a0f`), indigo/purple accent for Confirm, amber for Reject, red/rose for Ambiguous state.

### 8.4 Confirm / Reject Buttons

- **Confirm**: visible when confidence >= 0.6. Clicking fires the confirmed operation (§7 Path 1) then clears the card.
- **Reject**: visible when confidence >= 0.6. Clicking fires `gemini.suggestion_rejected` (§7 Path 2) then clears the card.
- **Clear**: visible when ambiguous. No SAG event fires on Clear — the ambiguous event was already recorded when the suggestion was processed.
- Both Confirm and Reject are disabled while any SAG operation is in-flight.

### 8.5 Event Panel

Right column, full height, scrollable.

Header: "SAG Event Log" with a "session only" filter toggle (default: show all).

Each row:
```
[seq] [kind]                    [trace_id prefix]   [timestamp]
 42   gemini.suggestion_emitted  01927a4b…           10:01:23
 43   sag.studio_loaded          01927a4b…           10:01:24
```

- Rows are color-coded by kind prefix:
  - `gemini.*` = indigo
  - `sag.*` = teal
  - `meta.*` = gray
- Click a row to expand the full JSON payload inline.
- Auto-scroll to bottom when new events arrive (toggle off if user scrolls up).

### 8.6 Empty State

If no events in log: "No events yet. Type a command above to start."

### 8.7 Error State

If backend unreachable: banner across top — "Backend unavailable at http://127.0.0.1:8000. Start the backend to continue." All input is disabled.

If SAG operation returns 400/500: show an inline error below the suggestion card without clearing it. Allow retry.

---

## §9 — Auditability Requirement

This section is the architectural heart of the POC. It is not UI guidance — it is a hard constraint.

**R1:** Every user interaction that results in a Gemini call MUST produce at minimum one SAG event (`gemini.suggestion_emitted` or `gemini.suggestion_ambiguous`) before the UI updates to show any result. The suggestion event is the source of truth that the interaction happened. If the SAG write fails, the UI MUST NOT show the preview card.

**R2:** No operation may fire (no `POST /api/sag/operation` with a non-gemini kind) unless a `gemini.suggestion_emitted` event was previously recorded in this session with the same `trace_id`. Enforce this client-side by storing the `trace_id` from the suggestion event and only using it to construct the confirmed operation call.

**R3:** The confirmed operation call MUST reuse the `trace_id` from the suggestion event. This links Events 1 and 2 in Path 1 as a trace in SAG's query system.

**R4:** The rejected event MUST reuse the `trace_id` from the suggestion event. This links Events 1 and 2 in Path 2.

**R5:** These constraints are verifiable from `GET /api/events` alone. No operation event should appear in the log without a preceding suggestion event with the same `trace_id`.

---

## §10 — Mechanical Acceptance Criteria

The POC is accepted if and only if every test below passes. Each test is verifiable by inspecting `GET /api/events` or by interacting with the UI. No other success measure applies.

**AC-01 — Catalog seeded.** After startup, `GET /api/sag/catalog` (with X-Agent-Key) returns entries for `gemini.suggestion_emitted`, `gemini.suggestion_rejected`, and `gemini.suggestion_ambiguous`. **PASS** condition: all three kinds present in the catalog response.

**AC-02 — Suggestion recorded before preview.** User submits "load the rag-graph-pipeline studio". Inspect `GET /api/events` immediately after the preview card appears. A `gemini.suggestion_emitted` event must be present with `payload.operation = "load_studio"`. **PASS** condition: event present in the log with correct payload.

**AC-03 — Confirm fires triple-fact (Path 1).** After AC-02, user clicks Confirm. Inspect `GET /api/events`. Three conditions: (a) `gemini.suggestion_emitted` is present; (b) `sag.studio_loaded` (or equivalent) is present; (c) both events share the same `trace_id`. **PASS** condition: all three conditions true.

**AC-04 — Reject fires two-event sequence (Path 2).** User submits "unload the text-editor studio", Gemini returns a suggestion, user clicks Reject. Inspect `GET /api/events`. Two events present: `gemini.suggestion_emitted` and `gemini.suggestion_rejected` with matching `trace_id`. No `sag.studio_unloaded` event present for this trace. **PASS** condition: exactly two events for this trace, second is the rejection.

**AC-05 — No operation fires without suggestion.** Inspect `GET /api/events`. Every event with kind in `{sag.studio_loaded, sag.studio_unloaded, sag.studio_registered, meta.system_notice}` must have a corresponding `gemini.suggestion_emitted` event with the same `trace_id` that appears earlier in the sequence. **PASS** condition: no operation event lacks a preceding suggestion event with the same trace.

**AC-06 — Ambiguous path reachable (Path 3).** User submits a phrase that triggers low confidence or no function call from Gemini (test phrase: "do something useful"). A `gemini.suggestion_ambiguous` event is recorded. The Confirm button is disabled. The event panel shows the ambiguous event. **PASS** condition: event present, Confirm disabled.

**AC-07 — Event panel updates within 1.5s.** After any SAG operation, the event panel updates (new row visible) within 1.5 seconds without user interaction. **PASS** condition: new event row appears within the 800ms poll cycle + render time.

**AC-08 — trace_id links correctly.** Pick any confirmed or rejected suggestion from the event log. Take its `trace_id`. Filter `GET /api/events` by that trace (or inspect the panel). Exactly two events should share the trace (suggestion + confirmation, or suggestion + rejection). **PASS** condition: trace contains exactly the expected events.

**AC-09 — Session ID is stable within a session.** Reload the POC app. The session ID in the header matches the one in the event panel's events. Refresh again without clearing state — same session ID is used. **PASS** condition: session ID consistent across reloads within a session (localStorage or in-memory is acceptable).

**AC-10 — Backend-unreachable state is surfaced.** With the backend stopped, load the POC. The error banner appears. The "Ask Gemini" button is disabled or shows an error when clicked. **PASS** condition: no silent failures; error state visible.

**AC-11 — TypeScript builds without errors.** `cd poc-seam-b && npx tsc --noEmit` exits 0. **PASS** condition: zero type errors.

**AC-12 — All three paths exercisable without code changes.** An observer unfamiliar with the codebase can exercise Path 1 (Confirm), Path 2 (Reject), and Path 3 (Ambiguous) using only the UI, without editing any source file. **PASS** condition: all three paths reachable from the UI, visibly distinct.

---

## §11 — Build Notes Template

Sonnet appends here as it builds. Do not delete this section header.

```markdown
## Build Notes

### Sources Read
- [ ] backend/sag.py
- [ ] backend/auth.py
- [ ] backend/main.py (SAG endpoints)
- [ ] hub/package.json
- [ ] hub/vite.config.ts
- [ ] poc-seam-b/sonnet-poc-handoff.md (this document)

### Approach Chosen: Gemini Integration
[ ] Direct from frontend (VITE_GEMINI_API_KEY)
[ ] Mini-server proxy (server.py, port 8001)

### Catalog Registration Approach
[ ] bootstrap.py (run once)
[ ] server.py startup

### Gaps / Blockers
(list anything that required deviation from the contract)

### Ambiguities Resolved
(list any interpretation calls made)

### AC Status
- [ ] AC-01 Catalog seeded
- [ ] AC-02 Suggestion recorded before preview
- [ ] AC-03 Confirm fires triple-fact
- [ ] AC-04 Reject fires two-event sequence
- [ ] AC-05 No operation fires without suggestion
- [ ] AC-06 Ambiguous path reachable
- [ ] AC-07 Event panel updates within 1.5s
- [ ] AC-08 trace_id links correctly
- [ ] AC-09 Session ID stable
- [ ] AC-10 Backend-unreachable state surfaced
- [ ] AC-11 TypeScript builds without errors
- [ ] AC-12 All three paths exercisable
```

---

## §12 — File Structure

Build these files and no others. Deviations are allowed if justified in §11.

```
poc-seam-b/
├── sonnet-poc-handoff.md             (this file — do not modify)
├── instructions-and-communication-billboard.md   (§16 — create and update)
├── .env.local                        (VITE_GEMINI_API_KEY, VITE_AGENT_KEY — do not commit)
├── .gitignore                        (node_modules, dist, .env.local)
├── package.json                      (mirror hub/package.json deps; add @google/genai)
├── tsconfig.json                     (mirror hub/tsconfig.json)
├── tsconfig.app.json                 (mirror hub/tsconfig.app.json)
├── vite.config.ts                    (proxy /api → 127.0.0.1:8000)
├── index.html
├── bootstrap.py                      (registers gemini.* catalog kinds; run once before dev)
└── src/
    ├── main.tsx
    ├── App.tsx                       (layout: left=input+card, right=event panel)
    ├── types.ts                      (SAGEvent, SuggestionState, GeminiSuggestion DTOs)
    ├── api/
    │   ├── sag.ts                    (postOperation, getEvents — always includes X-Agent-Key)
    │   └── gemini.ts                 (callGemini: calls @google/genai, returns GeminiSuggestion)
    └── components/
        ├── InputArea.tsx             (textarea + submit button)
        ├── SuggestionCard.tsx        (preview card + confirm/reject buttons)
        └── EventPanel.tsx            (polling log display)
```

**`vite.config.ts` shape:**

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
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

**`package.json` key deps** (mirror hub/ versions exactly, add `@google/genai`):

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

Note: `@google/genai` version — check the latest. As of the contract date the Gemini JS SDK is `@google/genai`. If the package name or version differs from the above, use whatever `npm install @google/genai` resolves to and record it in §11.

---

## §13 — Build Sequence

Execute in order. Do not skip steps.

1. Read the four required files listed in §0.5 before writing any code.
2. Update the billboard (`§16`) with "work started".
3. Create `poc-seam-b/.gitignore`, `package.json`, `tsconfig.json`, `tsconfig.app.json`, `index.html`.
4. Create `vite.config.ts` with the proxy from §12.
5. Run `npm install` in `poc-seam-b/`.
6. Create `src/types.ts` with all DTOs: `SAGEvent`, `SuggestionState` (pending/confirmed/rejected/ambiguous), `GeminiSuggestion`.
7. Create `src/api/sag.ts` with `postOperation()` and `getEvents()`. Both must include `X-Agent-Key` from `import.meta.env.VITE_AGENT_KEY`. Verify `getEvents` parses the double-serialized JSON fields (§4.5).
8. Create `src/api/gemini.ts` with `callGemini(userText: string): Promise<GeminiSuggestion>`. Declare the four functions from §5.2. Return a typed result with `operation`, `args`, `confidence`, `rawText`, and `isAmbiguous`.
9. Create `bootstrap.py` that registers the three gemini.* catalog kinds (§6 Option B).
10. Run `python3 poc-seam-b/bootstrap.py` (backend must be running). Verify with `GET /api/sag/catalog` — all three kinds present. Update billboard: "catalog seeded".
11. Create `src/components/InputArea.tsx`, `SuggestionCard.tsx`, `EventPanel.tsx`.
12. Create `src/App.tsx` wiring all components. Implement the three paths from §7: suggestion → emit `gemini.suggestion_emitted` → show card → confirm/reject/ambiguous.
13. Create `src/main.tsx`.
14. Run `npm run dev` and manually test all three paths. Update billboard with test results.
15. Run `npx tsc --noEmit`. Fix all type errors. Update billboard: "TypeScript clean".
16. Mark AC status in §11. Update billboard: "build complete".

---

## §14 — Edge Cases and Special Instructions

**Gemini API errors:** If `generateContent` throws (network error, quota exceeded, invalid API key), do NOT record a suggestion event. Show an inline error in the input area: "Gemini call failed: [error message]". No SAG events.

**SAG operation fails (400/500):** If `POST /api/sag/operation` for `gemini.suggestion_emitted` fails, do NOT show the preview card. Show an inline error. The suggestion is not a fact if it is not in the log.

**Malformed Gemini response:** If `functionCall` args are missing required fields (e.g. `studio_id` missing from `load_studio`), treat as ambiguous. Record `gemini.suggestion_ambiguous` with `reason: "malformed function args"`.

**Multiple function calls from Gemini:** If Gemini returns more than one `functionCall` in the response, treat as ambiguous. Record `gemini.suggestion_ambiguous` with `reason: "multiple operations suggested"`.

**Rapid submission:** While a Gemini call is in-flight or a suggestion is pending confirmation, disable the submit button. Do not allow concurrent suggestion states.

**Session persistence:** Session ID is generated once per app mount (`crypto.randomUUID()`). It persists in React state, not localStorage — a refresh creates a new session. This is acceptable for the POC.

**Backend restart mid-session:** The event panel resumes polling automatically on next successful response. If backend was restarted, catalog kinds may need to be re-registered (bootstrap.py must be re-run). Document this in §11.

**`GET /api/events` filter:** The events endpoint returns all events in the DB, not just this session's. For the POC, either display all events (acceptable) or filter client-side by `session_id`. If filtering, use the `session_id` stored in React state.

---

## §15 — What NOT to Build

Do not build any of the following. Each is explicitly out of scope.

- Multi-step chaining (Gemini suggests Op1, then suggests Op2 based on Op1's result). One suggestion at a time only.
- Streaming responses from Gemini. Single-shot `generateContent` only.
- Cross-session memory. The POC has no concept of prior sessions.
- Studio lifecycle management. The POC records events that REPRESENT studio operations but does not actually load/unload/register studios.
- Behavior trees or workflow automation.
- WebSocket event streaming. Poll only.
- Dark/light theme toggle.
- Deictic addressing.
- User authentication UI (the X-Agent-Key is a static env var, not a login flow).
- Any UI beyond the three components in §12 (InputArea, SuggestionCard, EventPanel).
- Any backend changes.
- Any files outside `poc-seam-b/`.

---

## §16 — Live Communication Protocol

Sonnet MUST maintain the billboard file at:

```
/data/data/com.termux/files/home/kg-factory/poc-seam-b/instructions-and-communication-billboard.md
```

Update the billboard at these checkpoints (append, do not replace, use timestamps):

**(a) Start of work:**
```markdown
## [TIMESTAMP] STARTED
Beginning build. Reading required files per §0.5.
```

**(b) Any time stuck or has a question:**
```markdown
## [TIMESTAMP] BLOCKED
Issue: [description of blocker]
Blocking on: [specific question or missing piece]
Waiting for: human review / attempted resolution
```

**(c) Each major milestone:**
Milestones: files scaffolded, npm install done, catalog seeded, Gemini integration working, SAG integration working, all three paths tested, TypeScript clean.

```markdown
## [TIMESTAMP] MILESTONE: [name]
Status: [what passed / what is pending]
```

**(d) End of build:**
```markdown
## [TIMESTAMP] COMPLETE
AC status: [AC-01 through AC-12, PASS/FAIL/SKIP]
Blockers remaining: [none, or list]
Notes for reviewer: [anything the Opus dispatcher should know]
```

Opus reads the billboard periodically. Questions asked in the billboard WILL be answered in the billboard. Check it before proceeding if you have been blocked.

If the billboard file does not exist, create it. Its content is append-only during the build.

---

*End of contract. Build against §10. Report in §11.*
