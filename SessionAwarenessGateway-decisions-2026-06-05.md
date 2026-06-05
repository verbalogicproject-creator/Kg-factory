# SessionAwarenessGateway (SAG) — Architecture Decisions
**Date:** 2026-06-05  
**Status:** Decisions locked. Ready for plan-mode implementation session.  
**Supersedes:** "ContextBridge" naming and the open ADRs in `ContextBridge-deepdive-handoff-2026-06-05.md`.  
**Companion document:** `ContextBridge-deepdive-handoff-2026-06-05.md` — read it for code-level system fingerprint (file paths, data flows, current state). This document captures decisions only.

---

## 0. How to Use This Document

This is the **architectural decisions packet** for a fresh plan-mode session. The receiving session should:

1. Read the **System Identity** and **Scope** sections (§1, §2) — these are immutable for the rest of the build.
2. Read the **Architecture Decisions** (§3–§7) — these constrain what gets built and how.
3. Use **First Plan-Mode Session Scope** (§9) as the literal work order — those are the items to plan and ship in the next session.
4. Use **Phased Application Roadmap** (§10) as the post-first-session sequence.
5. Reference the companion handoff doc for code locations and current-state details.

Decisions are stated as **DECIDED** with no ambiguity. Items still open are explicitly marked **DEFERRED** or **FUTURE CONSIDERATION**.

---

## 1. System Identity

**DECIDED — Name:** `SessionAwarenessGateway` (abbreviated **SAG**)

**Rationale:** The system is the gateway through which AI agents gain awareness of the user's live workbench session. The name captures all three layers — *session* (the live user state), *awareness* (what agents perceive), *gateway* (the controlled interface).

**Renaming map (entity-level):**

| Old (ContextBridge / Claude-specific) | New (SAG / provider-neutral) |
|---|---|
| ContextBridge | SessionAwarenessGateway (SAG) |
| `/api/chat/claude` | `/api/chat/agent` (with `/api/chat/claude` kept as alias) |
| `sender="claude"` | `sender="agent"` (with `agent_id` field for identity) |
| WS `claude_response` | WS `agent_response` (both broadcast during transition) |
| `ClaudeMessage` type | `AgentMessage` type |
| `claude_integration/` directory | `agent_integration/` (or retained + aliased) |

---

## 2. Scope Decisions

| Dimension | Decision | Consequence |
|---|---|---|
| **Agent count** | Multi-agent from day 1 | All messages, commands, audit entries carry `agent_id`. Per-agent permission tiers and command allowlists are mandatory. |
| **User count** | Single-user workbench | No `user_id` on context. Single context stream per running backend. (Multi-user is a future possibility but not designed for.) |
| **Deployment** | Local backend + remote agents | Backend runs locally (Termux/desktop). Agents may run on remote machines or as MCP clients. Real authentication is required; shared-secret is insufficient. |
| **Sessions** | `session_id` included on every event from day 1 | Multi-session and session-resume features can be added without schema migration. Sequence is monotonic globally (simpler) but session_id allows per-session replay later. |

---

## 3. Transport & Event Architecture

### 3.1 Primary Live Transport — DECIDED

**Agents connect as first-class WebSocket clients** to `/ws/collaboration`.

- Same WS endpoint serves frontend and agents; discriminate by auth header / handshake.
- Agents send a `client_hello` with `agent_id` + API key after connect.
- Backend tracks agent WS connections separately from frontend connections in `CollaborationManager`.
- REST endpoints remain for one-shot reads and writes (catch-up, posting from non-WS contexts).

### 3.2 State Model — DECIDED

**Hybrid: latest-row materialized view + event log.**

- `collaboration_context` continues to act as the **fast "current state" read** (latest row by id).
- New `collaboration_events` table is the **immutable event log** (source of truth for ordering, replay, catch-up).
- Every state change emits an event into `collaboration_events` AND updates `collaboration_context` in the same transaction.

### 3.3 Event Envelope — DECIDED

**Every event — WebSocket broadcast, webhook delivery, REST event response — is wrapped in a versioned envelope:**

```yaml
event_envelope:
  event_id: UUID                    # idempotency + dedup
  event_type: string                # context_updated | user_message | agent_response | command_proposed | command_approved | command_executed | command_rejected | database_updated | profile_changed
  sequence: int                     # monotonic global counter
  schema_version: string            # e.g. "v1"
  session_id: string                # current session identifier
  timestamp: string                 # ISO-8601
  active_profile: string            # name of active Context Visibility Profile (see §5)
  payload: object                   # event-type-specific
```

**Why every field:**
- `event_id` — agents and webhooks deduplicate on this.
- `sequence` — ordering guarantee + catch-up cursor.
- `schema_version` — enables breaking changes in the future without silent corruption.
- `session_id` — scaffolding for replay-by-session even though sequence catch-up is what ships first.
- `active_profile` — agents know what category of context they're seeing (and what's filtered).

### 3.4 Catch-Up Model — DECIDED (with future extension noted)

**Ship now:** `GET /api/events?since_sequence=N&limit=M`

- Agent maintains last-seen sequence locally.
- On reconnect or restart, agent fetches all events since that sequence.
- Backend returns events in envelope form.

**Architected for future:** `GET /api/sessions/{session_id}/replay`

- Session-scoped replay endpoint added later.
- Requires `session_id` on all events (already decided in §2).
- No migration needed when added.

### 3.5 New Database Schema (additions)

```sql
-- New table: event log
CREATE TABLE collaboration_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id TEXT UNIQUE NOT NULL,           -- UUID
  event_type TEXT NOT NULL,
  sequence INTEGER NOT NULL,               -- monotonic; indexed
  schema_version TEXT NOT NULL,
  session_id TEXT NOT NULL,
  timestamp TEXT NOT NULL,
  active_profile TEXT,
  payload TEXT NOT NULL,                   -- JSON
  delivered_at TEXT
);
CREATE UNIQUE INDEX idx_events_sequence ON collaboration_events(sequence);
CREATE INDEX idx_events_session_seq ON collaboration_events(session_id, sequence);
CREATE INDEX idx_events_type ON collaboration_events(event_type);
```

```sql
-- New table: agent registry
CREATE TABLE agent_registry (
  agent_id TEXT PRIMARY KEY,
  display_name TEXT NOT NULL,
  api_key_hash TEXT NOT NULL,              -- bcrypt or argon2
  permission_tier TEXT NOT NULL,           -- read_only | suggest_only | propose_only
  allowed_command_types TEXT,              -- JSON array; NULL = none
  created_at TEXT NOT NULL,
  last_seen TEXT,
  active BOOLEAN NOT NULL DEFAULT 1
);
```

```sql
-- New table: immutable audit log
CREATE TABLE audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  timestamp TEXT NOT NULL,
  agent_id TEXT,                           -- nullable for system events
  action TEXT NOT NULL,                    -- e.g. command_proposed, command_executed, message_sent
  target TEXT,                             -- node_id, edge_id, etc.
  request_payload TEXT,                    -- JSON (sanitized)
  result TEXT,                             -- success | rejected | failed
  result_detail TEXT
);
CREATE INDEX idx_audit_agent ON audit_log(agent_id);
CREATE INDEX idx_audit_timestamp ON audit_log(timestamp);
```

```sql
-- Mutation to collaboration_messages
ALTER TABLE collaboration_messages ADD COLUMN agent_id TEXT;
ALTER TABLE collaboration_messages ADD COLUMN event_id TEXT;  -- links to event log
```

```sql
-- Mutation to collaboration_context
ALTER TABLE collaboration_context ADD COLUMN active_db TEXT;
ALTER TABLE collaboration_context ADD COLUMN schema_type TEXT;
ALTER TABLE collaboration_context ADD COLUMN viewport_bounds TEXT;     -- JSON
ALTER TABLE collaboration_context ADD COLUMN search_state TEXT;        -- JSON
ALTER TABLE collaboration_context ADD COLUMN undo_redo_history TEXT;   -- JSON
ALTER TABLE collaboration_context ADD COLUMN panel_state TEXT;         -- JSON (e.g. {"active_tab": "Build"})
ALTER TABLE collaboration_context ADD COLUMN session_id TEXT;
ALTER TABLE collaboration_context ADD COLUMN active_profile TEXT;
```

---

## 4. Context Capture — DECIDED

### 4.1 Fields Captured Now (ship in first session)

| Field | Source | Notes |
|---|---|---|
| `active_node` | existing | Unchanged. |
| `selected_nodes` | existing | Unchanged. |
| `view_mode` | existing | Unchanged. |
| `filters` | existing | Unchanged. |
| `user_message` | existing | Unchanged. |
| `active_db` + `schema_type` | NEW | From active database registry; closes R8 multi-DB risk. |
| `viewport_bounds` | NEW | What subgraph is in view. Reasonable refresh throttle (e.g., on pan/zoom end). |
| `search_state` | NEW | Active search query and filter values. |
| `undo_redo_history` | NEW | Last N entries (cap at 20). Captures "user tried X and reverted". |
| `panel_state` | NEW | Which Layout tab is active (Build/Graph/Query/Review/More). Cheap, high signal. |
| `session_id` | NEW | UUID minted when backend session starts. |
| `active_profile` | NEW | Name of currently-active Context Visibility Profile (see §5). |

### 4.2 Fields Noted for Future Consideration (NOT in first session)

- Hover events (high noise, requires debouncing strategy)
- Dwell time per node (powers navigation heatmap; needs aggregation design)
- Recent edit history (last N node/edge mutations; partially derivable from existing tables)

---

## 5. Context Visibility Profiles — DECIDED (first-class subsystem)

**This is the user-controlled capability shaping layer.** Profiles determine which context categories flow to which agent permission tier — and indirectly (via §6) what commands an agent can issue.

### 5.1 Concept

A **Profile** is a named policy that defines:
1. **Visibility allowlist:** which context fields are exposed to the agent (others are stripped from outbound envelopes).
2. **Command allowlist:** which command types the agent may even REQUEST while this profile is active.
3. **Description:** what task this profile fits ("schema work", "exploration", "minimal interaction").

The active profile is **selected by the user in the UI** and travels with every event envelope in the `active_profile` field.

### 5.2 Profile Storage

Profiles live in a config file (initially `backend/sag_profiles.yaml`), loaded at startup, reloadable on demand:

```yaml
profiles:
  default:
    description: "Full visibility, propose-only mutations."
    visible_fields:
      - active_node
      - selected_nodes
      - view_mode
      - filters
      - user_message
      - active_db
      - schema_type
      - viewport_bounds
      - search_state
      - undo_redo_history
      - panel_state
    allowed_command_types:
      - add_node
      - add_edge
      - update_node_properties
      # Note: delete operations excluded by default.

  schema_focus:
    description: "Agent sees schema/structure only, no navigation telemetry."
    visible_fields:
      - active_node
      - selected_nodes
      - active_db
      - schema_type
      - user_message
    allowed_command_types:
      - add_edge
      - update_node_properties

  chat_only:
    description: "Agent sees only chat messages \u2014 no graph state, no mutations."
    visible_fields:
      - user_message
    allowed_command_types: []

  minimal:
    description: "No mutations, minimal context. Pure observation."
    visible_fields:
      - active_node
      - user_message
    allowed_command_types: []

  full_telemetry:
    description: "Everything, for debugging and replay capture."
    visible_fields: "*"
    allowed_command_types:
      - add_node
      - add_edge
      - update_node_properties
      - delete_edge
```

### 5.3 Profile Switching

- UI: small selector in `Layout.tsx` (e.g., dropdown in the header). Visible at all times.
- Switching emits a `profile_changed` event with old/new profile names.
- Backend rebroadcasts current context filtered through the new profile.
- All connected agents receive the `profile_changed` event and re-read context if needed.

### 5.4 Profile + Agent Authorization

A command is permitted IFF: `agent.allowed_command_types` ∩ `profile.allowed_command_types` is non-empty AND contains the requested command type.

In other words: **profile constrains; agent registry constrains; the actual permission is the intersection.** Neither can grant more than the other allows.

---

## 6. Command Review & Authorization — DECIDED

### 6.1 Review Model: Maximum Safety

**Every agent-requested graph mutation goes to a pending review queue. User explicitly approves or rejects each one.** No auto-execute.

### 6.2 Command Lifecycle

```
agent: POST /api/command { command_type, node_id, updates, reason, agent_id }
  → CollaborationManager checks:
      - agent authenticated via API key
      - command_type in agent.allowed_command_types
      - command_type in active_profile.allowed_command_types
      - if any check fails → reject immediately, log to audit
  → Insert into collaboration_commands with status="pending"
  → Emit event: command_proposed (envelope, includes agent_id, reason)
  → WS broadcast to frontend AND audit_log entry
  → Frontend Proposal Review UI shows the pending command
  → User clicks Approve OR Reject (optionally with comment)
    → Approve: backend executes mutation, sets status="executed", emits command_executed event, audit entry
    → Reject: backend sets status="rejected" with user comment, emits command_rejected event, audit entry
    → Rejection feeds back as context to the agent (so it can adjust)
```

### 6.3 New API Endpoints

```
POST   /api/command                       # agent proposes (status=pending)
GET    /api/commands/pending              # frontend lists pending proposals
POST   /api/commands/{id}/approve         # user approves; backend executes
POST   /api/commands/{id}/reject          # user rejects with optional comment
GET    /api/commands/history?limit=N      # historical commands (any status)
```

### 6.4 Frontend Proposal Review Component

- New component `ProposalReviewPanel.tsx` mounted in `Layout.tsx`.
- Subscribes to `command_proposed` and `command_rejected` WS events.
- Polls `GET /api/commands/pending` on mount for catch-up.
- Each pending item: agent_id, command_type, target (node/edge), reason, timestamps, [Approve] [Reject] [Modify] buttons.

---

## 7. Authentication, Audit — DECIDED

### 7.1 Agent Authentication

**Per-agent API keys stored in `agent_registry` table.**

- New agents registered via a backend CLI tool: `python3 backend/admin_register_agent.py --name "Claude Sonnet" --tier propose_only --commands add_node,add_edge`
- Returns a generated API key (printed once to terminal, hashed in DB).
- Every request to `/api/chat/agent`, `/api/command`, `/api/messages/unread`, `/api/messages/read` requires `X-Agent-Key` header.
- WebSocket handshake requires `X-Agent-Key` header during connect.
- Failed auth: 401, logged to audit.

### 7.2 Permission Tiers

| Tier | Can read messages? | Can send messages? | Can propose commands? |
|---|---|---|---|
| `read_only` | yes | no | no |
| `suggest_only` | yes | yes | no |
| `propose_only` | yes | yes | yes (still subject to user review) |

(No `auto_execute` tier exists in v1 — the maximum-safety review model in §6 makes it meaningless.)

### 7.3 Audit Logging

**Every mutation request and every authentication event writes to `audit_log` (see §3.5 schema).**

- Insert is in the same transaction as the action (or rejection).
- Never updated, never deleted.
- New endpoint: `GET /api/audit?agent_id=...&since=...&limit=...` for inspection (read requires backend admin key).

---

## 8. Provider-Neutral Rollout — DECIDED

**Strategy:** Additive — add neutral routes/types, keep Claude routes as aliases. Zero breakage.

### 8.1 What Ships (first session)

| Add | Keep | Notes |
|---|---|---|
| `POST /api/chat/agent` | `POST /api/chat/claude` as alias | Both write same row; sender resolved from `agent_id` payload. |
| WS `agent_response` event | WS `claude_response` continues during transition | Frontend handles both event types. |
| `AgentMessage` Pydantic + TS type | `ClaudeMessage` type continues | Both forms accepted. |
| `agent_id` column on messages | n/a | All NEW messages MUST have `agent_id`. Legacy rows: `agent_id="claude-legacy"`. |

### 8.2 Deferred

- Renaming `claude_integration/` directory to `agent_integration/`. (Pure ergonomics; do later when CLI tools are rewritten.)
- Hard removal of `/api/chat/claude` and `claude_response` events. (Do when no consumer remains.)

---

## 9. First Plan-Mode Session — Scope of Work

These items together form the literal work order for the next plan-mode session.

### 9.1 P0 — Fix Broken Contracts (ALL ship)

1. **Expose unread/read endpoints**
   - `GET /api/messages/unread?recipient=agent`
   - `POST /api/messages/read { message_ids: [...] }`
   - Add frontend wrappers in `apiClient.ts`.
   - Add `UnreadResponse` to `types.ts`.

2. **Normalize WebSocket message types**
   - Define discriminated union `WebSocketEvent` in `types.ts` covering ALL backend broadcast types (current and new event envelope).
   - Update `websocket.ts` consumers to type-narrow on `event_type`.
   - Document broadcast shapes in `docs/architecture/`.

3. **Add API key auth to mutation endpoints**
   - Implement `agent_registry` table + admin CLI (`admin_register_agent.py`).
   - Middleware: `verify_agent_key` dependency on `/api/command`, `/api/chat/agent`, `/api/messages/unread`, `/api/messages/read`.
   - WebSocket handshake check.

4. **Add `active_db` + `schema_type` to context snapshots**
   - Schema migration: `ALTER TABLE collaboration_context` (see §3.5).
   - `update_context` reads from the active database registry.
   - Field included in all envelopes.

### 9.2 Foundation Layers (also ship)

5. **Event envelope + `collaboration_events` table**
   - Migration: create `collaboration_events`.
   - All `update_context`, `add_message`, command lifecycle methods emit envelope events.
   - All WS broadcasts use envelope form.
   - New `GET /api/events?since_sequence=N` endpoint.

6. **Context Visibility Profiles scaffolding**
   - Add `backend/sag_profiles.yaml` with the 5 starter profiles from §5.2.
   - Profile loader on backend startup.
   - `active_profile` field in `collaboration_context` and event envelope.
   - Profile selector dropdown in `Layout.tsx` header.
   - `POST /api/profile/activate { profile_name }` endpoint.
   - Profile filtering applied to outbound context envelope payloads.

7. **Provider-neutral aliases**
   - Add `/api/chat/agent`, `agent_response` WS event, `AgentMessage` types.
   - Keep Claude-named routes/types as aliases.
   - Add `agent_id` column to messages.

8. **Audit log table + entries on mutations**
   - Create `audit_log` table.
   - Insert on: command_proposed, command_approved, command_rejected, command_executed, auth_failed, agent_message_sent.
   - New `GET /api/audit` endpoint.

### 9.3 First Application: Proposal Review UI

9. **Build the Proposal Review Panel**
   - New `frontend/.../components/ProposalReviewPanel.tsx`.
   - Mount in `Layout.tsx` (collapsible side panel or bottom drawer).
   - New endpoints: `GET /api/commands/pending`, `POST /api/commands/{id}/approve`, `POST /api/commands/{id}/reject`.
   - Subscribe to `command_proposed` / `command_executed` / `command_rejected` WS events.
   - Backend wires existing `/api/command` to insert as pending (no auto-execute).

### 9.4 Tests (ship with the above)

10. **Pytest suite for CollaborationManager** — every method covered.
11. **FastAPI integration tests** — `/api/context`, `/api/messages`, `/api/events`, `/api/command` lifecycle, auth failures.
12. **Frontend `tsc --noEmit` + `npm run build`** must pass.

---

## 10. Phased Application Roadmap (post-first-session)

The user chose a phased rollout for all four candidate applications. Order:

### Phase A — Proposal Review UI
*(Shipped in first plan-mode session; see §9.3.)*

### Phase B — MCP Server Wrapper
**Goal:** Expose SAG capabilities as Model Context Protocol tools so Claude Desktop, Cursor, and other MCP clients natively operate inside the workbench.

- New `agent_integration/sag_mcp_server.py` using the MCP Python SDK.
- Tools exposed (thin REST wrappers):
  - `get_session_context()` → current envelope, filtered by active profile
  - `read_messages(limit, unread_only)` → message list
  - `send_message(text, highlight_nodes, action_required)` → POST to `/api/chat/agent`
  - `propose_graph_mutation(command_type, node_id, edge_id, updates, reason)` → POST to `/api/command`
  - `list_profiles()` and `get_active_profile()` → profile introspection
- MCP server registers itself as an agent via `agent_registry`.
- User installs MCP server in Claude Desktop; one-time config.

### Phase C — Context-Aware RAG Grounding
**Goal:** When user posts a chat with context, inject active_node's neighborhood into RAG retrieval.

- Modify `backend/kg_intelligence.py` retrieval to accept `context_envelope` argument.
- When active_node present: fetch N-hop neighborhood, prepend as retrieval context.
- New API: `POST /api/rag/query` accepts both query text and current envelope.
- ChatPanel sends current envelope alongside user message (already does, but RAG now uses it).

### Phase D — Session Replay + Audit UI
**Goal:** Timeline scrubber over `collaboration_events` for debugging, demo, training data export.

- Frontend: new `ReplayTimeline.tsx` component on a "Review" route.
- Backend: `GET /api/sessions/{session_id}/replay` (uses session_id already on events).
- Renders event sequence as a scrollable timeline. Selecting an event shows envelope + the resulting state.
- Export: `GET /api/sessions/{session_id}/export?format=jsonl` for training-data extraction.

---

## 11. Future Considerations (NOT decisions)

These came up during the deep dive and are explicitly NOT decided. Capture only.

| Topic | Why deferred |
|---|---|
| Hover events as context | High noise; needs debounce strategy. Revisit when telemetry profile is fleshed out. |
| Dwell time per node | Powers navigation heatmap. Needs aggregation design (per-session? rolling window?). |
| Recent edit history field | Partially derivable from `collaboration_commands`. Add when query patterns clarify. |
| Multi-user support | Single-user is locked for v1. `user_id` migration would be straightforward once needed. |
| True outbound webhooks | WS-first decision made webhooks unnecessary for now. Add if external serverless agents need push delivery. |
| `auto_execute` tier | Currently meaningless under maximum-safety review. Could be added if a trusted-agent workflow emerges. |
| Renaming `claude_integration/` dir | Cosmetic. Do when CLI tools are rewritten under agent-neutral names. |
| Hard removal of Claude aliases | Wait until all consumers updated. |
| JWT / mTLS auth | Per-agent API keys sufficient for local + remote-agent scope. Upgrade if hosted deployment ever happens. |
| Agent marketplace / plugin manifest | Foundation laid by `agent_registry`. Marketplace is a Phase E candidate. |
| Streaming context diffs (instead of full snapshots) | Optimization. Revisit when payload size becomes a real bottleneck. |
| Cross-session context persistence ("continue where we left off") | `session_id` makes this possible. Add when there's a UX design for it. |
| Graph state as fine-tuning signal | Requires rating system + export pipeline. Phase D Replay/Audit UI is a prerequisite. |
| Autonomous graph hygiene agent | Requires Phase A (review UI) + agent registry. Phase E candidate. |

---

## 12. Decision Matrix Summary (one screen)

| Area | Decision |
|---|---|
| **Name** | SessionAwarenessGateway (SAG) |
| **Agents** | Multi-agent from day 1, every event carries `agent_id` |
| **Users** | Single-user workbench |
| **Deployment** | Local backend + remote agents permitted |
| **Transport** | WebSocket as first-class agent transport |
| **State model** | Hybrid — latest-row view + event log |
| **Envelope** | Versioned envelope on every event |
| **Catch-up** | `GET /api/events?since_sequence=N` (replay-by-session later) |
| **Context fields added** | `active_db`, `schema_type`, `viewport_bounds`, `search_state`, `undo_redo_history`, `panel_state`, `session_id`, `active_profile` |
| **Privacy/capability** | Context Visibility Profiles (5 starter profiles) |
| **Command review** | Every change requires user approval — no auto-execute |
| **Profile + commands** | Active profile constrains allowed command types |
| **Auth** | Per-agent API keys in `agent_registry` |
| **Audit** | Immutable `audit_log` table; all mutations + auth events logged |
| **Provider neutrality** | Additive aliases; Claude routes kept as aliases |
| **First application** | Proposal Review UI |
| **Phased apps** | A: Review UI → B: MCP server → C: Context-aware RAG → D: Session Replay + Audit UI |

---

## 13. Pointer Files for the Plan-Mode Session

| File | What to read it for |
|---|---|
| `ContextBridge-deepdive-handoff-2026-06-05.md` | Current-state code map, file locations, data flow traces. |
| `backend/collaboration.py` | The state manager being extended. Read fully. |
| `backend/main.py` | Routes being added/extended. Search for `@app.post("/api/`. |
| `frontend/.../components/Layout.tsx` | Where the profile selector goes and where context is owned. |
| `frontend/.../services/websocket.ts` | Where WS event types will be normalized. |
| `frontend/.../services/apiClient.ts` | Where new endpoint wrappers go. |
| `frontend/.../types.ts` | Where envelope + WebSocketEvent + AgentMessage types go. |
| `claude_integration/kg_context.py` and `kg_execute.py` | Existing helpers; will be updated to use envelope. |
| `backend/kg_databases.json` | For active_db/schema_type capture in §4.1. |

---

## 14. Glossary

| Term | Meaning |
|---|---|
| **SAG** | SessionAwarenessGateway — this system. |
| **Profile** | Context Visibility Profile; user-selected policy of what categories of context flow to agents and what command types they may request. |
| **Envelope** | The versioned wrapper around every event payload (event_id, sequence, schema_version, session_id, timestamp, active_profile, payload). |
| **Sequence** | Monotonic global counter on events; used for ordering and catch-up. |
| **Tier** | Per-agent permission level (`read_only`, `suggest_only`, `propose_only`). |
| **Pending command** | Agent-requested mutation awaiting user approval. |
| **Active profile** | The profile currently selected in the UI; controls what envelopes contain and what commands are allowed. |
| **Catch-up** | An agent's process of fetching missed events after reconnect. |

---

*End of decisions document. Take this packet to plan-mode and produce an implementation plan for §9 (first session scope). Use §10 to inform sequencing of follow-on work.*
