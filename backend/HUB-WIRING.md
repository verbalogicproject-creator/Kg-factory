# Hub Wiring — Backend Surface for `modules/Hub/HUB-BUILD-PROMPT.md`

**Date:** 2026-06-11
**Backend module:** `backend/sag.py`
**Wired into:** `backend/main.py` (Hub / SAG endpoints section + startup)
**Spec authority:** `modules/SAG/SAG-EVENT-PROTOCOL.md` (sag-event-protocol/1.0)

This document is the wire-shape summary for the frontend agent (Antigravity). The SAG spec is the contract; this document is the practical map of which endpoints exist, what they accept, and what they return. When this document and the SAG spec disagree, the spec wins.

---

## Auth

Every endpoint below requires the `X-Agent-Key` header. The development bootstrap key lives in `backend/.sag-bootstrap-key`. The frontend should load this from configuration; do not hardcode.

---

## Endpoints

### `GET /api/studios`

Returns the list of studios discovered under `modules/*/`.

**Response:**
```json
{
  "studios": [
    {
      "studio_id": "agentic-studio",
      "directory": "modules/agentic-studio",
      "manifest_status": "informal",
      "manifest_path": "modules/agentic-studio/concept.md",
      "display_name": "agentic-studio",
      "description": "studio for cloude/local agentic workflows studio.",
      "registered": false
    }
  ]
}
```

`manifest_status` values:
- `"found"` — a `*.nof.md` file was located and parsed.
- `"informal"` — only a `concept.md` / `main-concept.md` was found (pre-NOF studio).
- `"missing"` — no manifest file. `manifest_path` is `null`.

`registered: true` means the studio has completed the §8.4 registration handshake and owns its SAG namespace. v1: no studios are registered yet — all rows show `registered: false`. This is expected.

---

### `GET /api/studios/{studio_id}/manifest`

Returns the parsed manifest of one studio.

**Response (200):**
```json
{
  "studio_id": "agentic-studio",
  "manifest_status": "informal",
  "directory": "modules/agentic-studio",
  "manifest_path": "modules/agentic-studio/concept.md",
  "raw_content": "...the full markdown text of the manifest...",
  "frontmatter": null,
  "sag_catalog": []
}
```

- `raw_content`: full text of the manifest file. Useful for rendering a studio description pane.
- `frontmatter`: parsed YAML frontmatter as a dict, or `null` if none.
- `sag_catalog`: list of `## SAG Catalog` entries from the manifest. v1 returns each as `{"raw": "<text block>"}`; structured parsing is deferred.

**Response (404):** studio_id does not match a directory under `modules/`.

---

### `POST /api/sag/operation`

Execute an operation call per SAG spec §5.

**Request:**
```json
{
  "target": { ... },
  "input": "<input_name>",
  "payload": { ... },
  "session_id": "<id>",
  "intent_user": { ... } | null,
  "intent_ai": { ... } | null,
  "trace_id": "<id>" | null
}
```

#### Target shapes

The Hub uses different target shapes for different operations:

**1. SAG-owned reserved-namespace emission (`meta.*`, `sag.*`)**

Use this for chat sends, system notices, and any direct event recording that doesn't dispatch to a studio.

```json
"target": { "system": "sag", "kind": "meta.user_message" }
```

`input` is informational; pass any short string (e.g., `"send_message"`). The recorded event's `kind` is taken from `target.kind`.

Allowed kinds in v1 (the bootstrap catalog):
- `meta.user_message` — payload `{ "text": string }`
- `meta.assistant_message` — payload `{ "text": string, "model": string | undefined }`
- `meta.system_notice` — payload `{ "text": string, "severity": "info"|"warn"|"error" }`

**2. Studio operation call (direct node target)**

```json
"target": { "node_id": "<id>", "studio": "<studio_id>" }
```

Recorded as `<studio_id>.<input>`. v1 does NOT dispatch to a studio handler (no studios have handlers yet). The event is recorded as a fact; the dispatch loop is v1.1.

**3. Studio operation call (deictic target)**

```json
"target": { "deictic": { "shortcut": "last_touch" }, "studio": "<studio_id>" }
```

SAG resolves the deictic query first, takes the first matching event's `target_node`, and uses it as the call's target. If the query matches nothing, SAG records a `sag.target_not_found` rejection event and returns HTTP 400.

#### Response (200)

```json
{
  "event": {
    "id": "<uuidv7>",
    "timestamp": "<iso8601-us>",
    "session_id": "<id>",
    "trace_id": "<id>",
    "kind": "meta.user_message",
    "schema_version": "1.0",
    "studio": "meta",
    "source_node": null,
    "target_node": null,
    "payload": { "text": "hello" },
    "intent_user": null,
    "intent_ai": null,
    "caller_id": "<from X-Agent-Key>",
    "sequence": 83
  }
}
```

`sequence` is an integer auto-incremented per write. Use it for ordering on the client — it matches the §8.6 single-writer total ordering guarantee.

#### Rejection (400)

The body's `detail` field describes the failure. SAG has already recorded a `sag.*` rejection event (per §5.5) with the same `trace_id` the caller supplied (if any). The frontend can query that rejection event via `/api/sag/deictic-query` if it needs the typed payload.

Examples:
- `"kind 'meta.x' is not in the SAG catalog"` → `sag.input_not_declared` event recorded.
- `"deictic target resolved to no event"` → `sag.target_not_found` event recorded.

---

### `POST /api/sag/deictic-query`

Resolve a deictic expression or run a general event query per SAG spec §7.

**Request:**
```json
{
  "query": { ... },
  "session_id": "<id>"
}
```

`session_id` is required even for trace-scoped queries (it provides the value for the `"current"` scope sentinel and for shortcuts that default to the current session).

#### Query forms

**Structured query** (§7.2):
```json
{
  "query": {
    "scope":   { "session": "current" },
    "filter":  { "kind": "meta.*" },
    "ordering": "desc",
    "limit": 10,
    "offset": 0
  }
}
```

`scope.session` may be `"current"` (substituted with the request's `session_id`), a concrete session_id string, or replaced with `"trace": "<trace_id>"`.

Filter keys: `kind` (exact or glob with `*`), `target_node`, `source_node`, `caller_id`, `time_window: { start, end }`, `intent_user`, `intent_ai`, `payload`.

For `intent_user`, `intent_ai`, `payload`: each named subfield is compared by equality. Numeric/timestamp fields may use operator objects `{ "lt": x, "ge": y }`.

**Named shortcut** (§7.6):
```json
{ "query": { "shortcut": "last_touch" } }
{ "query": { "shortcut": "last_n_touches",     "args": { "n": 5 } } }
{ "query": { "shortcut": "nth_last_touch",     "args": { "n": 2 } } }
{ "query": { "shortcut": "last_touch_of_kind", "args": { "kind": "meta.user_message" } } }
{ "query": { "shortcut": "last_touch_on_node", "args": { "node_id": "..." } } }
{ "query": { "shortcut": "events_in_trace",    "args": { "trace_id": "..." } } }
{ "query": { "shortcut": "events_in_session",  "args": { "session_id": "..." } } }
{ "query": { "shortcut": "last_touch_with_intent", "args": { "slot": "intent_user", "predicate": { "purpose": "test" } } } }
```

#### Response (200)

```json
{
  "events": [ /* zero or more event records per §2 */ ]
}
```

The response is always `{ "events": [...] }` — even for `limit: 1`. An empty list is a fact-of-record (§7.7), not an error.

---

### `GET /api/sag/catalog`

Return all registered `(kind, schema_version)` entries from the SAG catalog. Used by the Hub's Browser pane to surface discoverable event kinds.

**Response:**
```json
{
  "catalog": [
    {
      "kind": "meta.user_message",
      "schema_version": "1.0",
      "payload_schema": { "text": { "type": "string", "required": true } },
      "intent_user_schema": null,
      "intent_ai_schema": null,
      "owner_studio": "_sag",
      "registered_at": "2026-06-11T01:01:36+00:00",
      "deprecated_at": null
    }
  ]
}
```

v1: the catalog contains the SAG bootstrap entries (`meta.*` user-facing kinds + `sag.*` lifecycle + rejection kinds). Studios will append their own entries via the §8.4 registration handshake.

---

### Existing endpoints the Hub should also use

- `GET /api/health` — backend liveness.
- `GET /openapi.json` — the OpenAPI export (mechanical source of truth for the wire contract).
- `GET /api/events?since_sequence=N&limit=M` — paginated event log catch-up (ordered oldest-first by `sequence`). The Hub should use this for initial replay, then switch to `/ws/collaboration` for live tailing.
- `WS /ws/collaboration` — live event stream. (See existing collaboration WebSocket implementation.)

---

## Persistence summary

- All SAG events land in the `collaboration_events` table (existing). The SAG canonical columns (`trace_id`, `studio`, `source_node`, `target_node`, `intent_user`, `intent_ai`, `caller_id`) were added via additive `ALTER TABLE` in `sag.ensure_sag_schema()` — idempotent, safe to re-run.
- The catalog lives in `sag_catalog` (new). The studio registry lives in `sag_studios` (new).
- Event IDs are UUIDv7. The `sequence` column provides total ordering per §8.6.
- All writes are synchronous and durable before SAG returns.

---

## What is NOT yet implemented (v1 gaps documented)

1. **Studio dispatch (§5.4 step 10).** Operation calls into studios record the event but do not dispatch to a handler. v1.1 will add the handler-dispatch loop.
2. **Payload schema validation (§5.4 step 4, §9).** Catalog `payload_schema` is stored but not enforced at emit time. v1 accepts whatever shape the caller sends.
3. **Intent schema validation (§5.4 steps 5/6).** Same as above — schemas are stored, not enforced.
4. **Studio registration via NOF parse (§8.4 Phase 1).** Manifests are read raw; the `## SAG Catalog` block is not yet parsed into structured catalog entries. Add a NOF parser before any real studio registers.
5. **WebSocket event push for the new SAG events.** The existing `/ws/collaboration` channel broadcasts envelope events from `collab._emit_event`. The new `sag.record_event` path persists to the same table but does not currently broadcast over WebSocket. The Hub can poll `/api/events` or `/api/sag/deictic-query` for live updates; v1.1 will unify the broadcast path.

These gaps are recorded as v1 facts. The Hub build should function against the documented endpoints; the gaps are tracked for v1.1.

---

## Verification

The Hub build should be able to:

1. `GET /api/studios` and render the 9 entries currently in `modules/*/`.
2. `GET /api/studios/agentic-studio/manifest` and display its `raw_content`.
3. `POST /api/sag/operation` with `target: {"system":"sag","kind":"meta.user_message"}` to send a chat message; receive the recorded event back.
4. `POST /api/sag/deictic-query` with `{"query":{"shortcut":"last_touch"},"session_id":"..."}` to retrieve the most recent event in a session.
5. `GET /api/sag/catalog` to list all registered kinds.
6. Confirm that an unknown-kind operation call returns HTTP 400 AND records a `sag.input_not_declared` event that can be retrieved via the deictic query API.

All six are verified to work as of 2026-06-11.
