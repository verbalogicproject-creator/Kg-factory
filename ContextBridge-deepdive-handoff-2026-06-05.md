# ContextBridge — Deep Dive Session Handoff
**Date:** 2026-06-05  
**Prepared by:** Claude Sonnet 4.6 (session analysis)  
**Purpose:** Cold-start context packet for a deep-dive session on modernization, optimization, upgrade, and unexplored application surfaces.  
**Receiving session goal:** Architect a production-grade ContextBridge — or its successor — with full clarity on what exists, what's broken, what's missing, and what's possible.

---

## 1. What This System Is (30-Second Read)

ContextBridge is a **real-time bidirectional context relay** embedded in KG Factory (a FastAPI + React Flow knowledge graph workbench). Its core value proposition:

> **The AI gets eyes and a voice inside the user's live graph session.**

The user clicks nodes, selects subgraphs, and types chat messages. ContextBridge makes all of that state instantly queryable by an AI agent. The agent reads it, reasons over it, and responds back into the same UI — sending chat messages, highlighting graph nodes, and requesting constrained graph mutations.

**Current transport:** REST (polling) + WebSocket (broadcast to frontend only).  
**Current status:** Partially integrated. Core flows work; several internal capabilities are not wired to public endpoints; naming is Claude-specific rather than provider-neutral.

---

## 2. System Fingerprint

### 2.1 Repository Entry Points

| Component | File | Lines of Interest |
|---|---|---|
| FastAPI routes (all endpoints) | `backend/main.py` | Search: `/api/context`, `/api/chat`, `/api/command`, `/ws/collaboration` |
| Collaboration state manager | `backend/collaboration.py` | Full file — owns all 3 tables |
| Frontend context owner | `frontend/knowledge-graph-factory/components/Layout.tsx` | `syncContext`, `handleElementClick`, `handleSelectionChange` |
| Graph canvas | `frontend/knowledge-graph-factory/components/GraphView.tsx` | Node click + selection emission |
| Chat panel | `frontend/knowledge-graph-factory/components/ChatPanel.tsx` | `sendMessage`, WS handler, `onHighlightNodes` |
| WebSocket client | `frontend/knowledge-graph-factory/services/websocket.ts` | `WebSocketMessage` type (incomplete) |
| API client SDK | `frontend/knowledge-graph-factory/services/apiClient.ts` | `updateContext`, `sendMessage` wrappers |
| Shared DTOs | `frontend/knowledge-graph-factory/types.ts` | All frontend-facing types |
| AI context reader | `claude_integration/kg_context.py` | CLI: `python3 kg_context.py [--messages]` |
| AI command sender | `claude_integration/kg_execute.py` | CLI: `python3 kg_execute.py msg "..." [--highlight id]` |

### 2.2 SQLite Data Model (in `backend/collaboration.py`)

```
collaboration_context         — append-only UI state snapshots
  id, active_node, selected_nodes (JSON), view_mode,
  filters (JSON), user_message, timestamp
  → "current state" = MAX(id) row

collaboration_messages        — bidirectional chat log
  id, sender (user|claude), message, highlight_nodes (JSON),
  action_required (bool), timestamp, read (bool)
  → read column exists but is NOT wired to any public endpoint

collaboration_commands        — AI-requested graph mutation queue
  id, command_type, node_id, edge_id, updates (JSON),
  reason, status (pending|executed|failed), result, timestamp
  → powerful; intentionally constrained
```

### 2.3 Public API Surface

```
GET  /api/context              → latest context snapshot
POST /api/context              → update context (from frontend)
POST /api/chat                 → user sends message (from ChatPanel)
POST /api/chat/claude          → agent sends message (Claude-named; should be /api/chat/agent)
GET  /api/messages?limit=N     → recent messages (NOT unread-only)
POST /api/command              → AI graph mutation request (high privilege)
WS   /ws/collaboration         → real-time broadcast (frontend-facing)
```

### 2.4 Implementation Completeness Map

| Capability | Status | Gap |
|---|---|---|
| User click → AI-visible context | ✅ Complete | — |
| Multi-node selection → AI-visible | ✅ Complete | — |
| User chat → persisted + broadcast | ✅ Complete | — |
| AI message → chat UI | ✅ Complete | — |
| AI node highlighting | ✅ Complete | — |
| AI graph mutations | ✅ Plumbed | No auth/review enforcement |
| Unread message queue | ⚠️ Internal only | `get_unread_messages` + `mark_messages_read` exist in CollaborationManager but have no REST routes |
| WebSocket type normalization | ⚠️ Incomplete | Frontend `WebSocketMessage` type covers subset of server broadcast types |
| Provider-neutral naming | ❌ Not done | `/api/chat/claude`, `sender=claude`, `claude_response` everywhere |
| Outbound webhooks | ❌ Not built | No subscription, signing, retry, or delivery log |
| Event envelope schema | ❌ Not defined | No `event_id`, no idempotency key, no versioned envelope |
| Authentication/authorization | ❌ Not documented | No auth model for agent reads or mutation commands |
| Automated tests | ❌ Missing | No unit tests for CollaborationManager; no API tests |

---

## 3. Data Flow Traces (Read These Before Touching Anything)

### 3.1 Node Click → AI Visibility
```
User clicks node in GraphView
  → GraphView.onNodeClick → Layout.handleElementClick
  → Layout: toggles selectedNodes[], sets active_node
  → Layout.syncContext → apiClient.updateContext
  → POST /api/context
  → CollaborationManager.update_context → SQLite INSERT
  → WS broadcast: { type: "context_updated", context: {...} }
  → AI agent: GET /api/context → sees active_node + selected_nodes
```

### 3.2 User Message → AI Agent
```
User types in ChatPanel → sendMessage(message, currentContext)
  → apiClient.sendMessage → POST /api/chat { message, context }
  → CollaborationManager.update_context (with user_message)
  → CollaborationManager.add_message(sender="user", ...)
  → WS broadcast: { type: "user_message", message: {...} }
  → AI agent: GET /api/messages → filters for sender=user
```

### 3.3 AI Agent → User UI
```
AI agent: POST /api/chat/claude { message, highlight_nodes, action_required }
  → CollaborationManager.add_message(sender="claude", ...)
  → WS broadcast: { type: "claude_response", message: {...} }
  → ChatPanel WS handler receives → appends to chat UI
  → ChatPanel calls onHighlightNodes(highlight_nodes)
  → GraphView renders visual highlights for those node IDs
```

### 3.4 Current AI Agent Polling Pattern (The Architectural Tension)
```
AI agent is NOT a WebSocket participant.
AI agent POLLS REST endpoints.
  kg_context.py: GET /api/context (snapshot)
  kg_context.py --messages: GET /api/messages (recent, not unread)
  kg_execute.py msg: POST /api/chat/claude (push response)
```
This polling model is the central architectural tension. The agent is reactive-by-polling rather than event-driven.

---

## 4. Modernization Targets (Prioritized)

### P0 — Fix Broken Contracts (These are gaps between stated and actual behavior)

**4.1 Expose Unread/Read Endpoints**
```
ADD: GET  /api/messages/unread?recipient=agent
ADD: POST /api/messages/read { message_ids: [...] }
WHY: CollaborationManager already has the logic. Without these,
     agents can't know what's new vs. already processed.
FILES: backend/collaboration.py (already has get_unread_messages, mark_messages_read)
       backend/main.py (add routes)
       frontend/knowledge-graph-factory/services/apiClient.ts (add wrappers)
       frontend/knowledge-graph-factory/types.ts (add UnreadResponse type)
```

**4.2 Normalize WebSocket Message Types**
```
PROBLEM: Backend broadcasts: context, context_updated, user_message,
         claude_response, database_updated
         Frontend WebSocketMessage type only models a subset.
FIX: Define a versioned discriminated union in types.ts that covers ALL server message types.
     Share the type definition (or generate it from a backend schema).
FILES: frontend/knowledge-graph-factory/services/websocket.ts
       frontend/knowledge-graph-factory/types.ts
       backend/main.py (document broadcast shapes)
```

### P1 — Provider Neutrality (Architectural hygiene, high value for longevity)

**4.3 Rename Claude-Specific Identifiers**
```
RENAME MAP:
  /api/chat/claude        → /api/chat/agent       (keep old as alias)
  sender="claude"         → sender="agent"
  claude_response (WS)    → agent_response
  ClaudeMessage (type)    → AgentMessage
  claude_integration/     → agent_integration/
  kg_context.py refs      → generalized output labels

STRATEGY: Add provider-neutral routes first. Keep Claude aliases during transition.
          Update frontend to handle BOTH event types.
```

**4.4 Add Agent Identity to Messages**
```
ADD: agent_id field to collaboration_messages
     (e.g., "claude-sonnet-4-6", "gemini-2.5-pro", "local-ollama")
WHY: When multiple AI providers can respond, the UI and audit log need to know who sent what.
```

### P2 — Event Architecture (Foundation for webhooks, replay, multi-agent)

**4.5 Define Event Envelope Schema**
```
Every collaboration event should carry:
  event_id: UUID (idempotency + dedup)
  event_type: enum (context_updated | user_message | agent_response | db_updated | command_executed)
  sequence: monotonic int (ordering guarantee)
  timestamp: ISO8601
  session_id: optional (for multi-session support)
  payload: event-type-specific object

WHY: Without this, you can't build replay, audit, or reliable webhook delivery.
FILES: backend/collaboration.py (add event log table)
       backend/main.py (wrap all broadcasts in envelope)
       frontend/knowledge-graph-factory/types.ts (update WS types)
```

**4.6 Event Log Table**
```
ADD: collaboration_events table
  id, event_id (UUID), event_type, sequence, session_id,
  payload (JSON), delivered_at, timestamp

WHY: Current append-only context table is a state log, not an event log.
     You need events for replay, webhook delivery, and agent catch-up after disconnect.
```

### P3 — Security Model (Required before any multi-user or external-agent use)

**4.7 Authentication for Agent Endpoints**
```
MINIMUM: API key or bearer token required on:
  POST /api/chat/agent
  POST /api/command
  GET  /api/messages/unread
  POST /api/messages/read

APPROACH OPTIONS:
  A) Simple shared secret in .env (current workbench, single-user)
  B) Per-agent API keys stored in new agent_registry table
  C) JWT with agent identity + permission scope claims

RISK: /api/command is currently a privileged mutation interface with no auth.
```

**4.8 Command Authorization Policy**
```
CURRENT: Any caller of POST /api/command can request any graph mutation.
NEEDED:
  - Command type allowlist per agent identity
  - Human-in-the-loop review gate for destructive commands (delete_node, delete_edge)
  - Audit log entry for every command with agent_id, timestamp, result
  - Rate limiting per agent
```

### P4 — True Outbound Webhooks (New capability layer)

**4.9 Webhook Subscription Model**
```
If agents need to be PUSHED events rather than polling:
  ADD: webhook_subscriptions table
    id, agent_id, target_url, event_types (JSON array), 
    secret (HMAC key), created_at, active (bool)

  ADD: POST /api/webhooks/subscribe
       DELETE /api/webhooks/{id}
       GET /api/webhooks  (list own subscriptions)

  ADD: background delivery task
    - On event: match subscriptions → sign payload (HMAC-SHA256) → POST target_url
    - Retry with exponential backoff
    - Store delivery log with status

ALTERNATIVE: Skip true webhooks. Make WS bidirectional so agents connect as 
             first-class WS participants rather than HTTP pollers.
             This is simpler and already uses the existing WS infrastructure.
```

---

## 5. Architecture Decision Records (Open Questions for Deep Dive)

Each ADR needs a decision before serious modernization work begins.

### ADR-001: Primary Live Transport for AI Agents
```
CONTEXT: Agents currently poll REST. WebSocket exists but only pushes to frontend.
OPTIONS:
  A) REST polling (current) — simple, stateless, but adds latency and misses events
  B) Agents join WebSocket as first-class clients — event-driven, lower latency,
     adds connection state management complexity
  C) True outbound webhooks — agents register URLs, backend delivers events —
     works for remote/external agents, adds delivery infrastructure complexity
  D) Server-Sent Events (SSE) — unidirectional stream to agent, simpler than WS

RECOMMENDATION TO EXPLORE: Option B for local/embedded agents (already have WS infra);
  Option C only if agents need to run on remote servers outside the workbench process.

DECISION NEEDED: Before implementing event envelope schema (ADR-005 depends on this).
```

### ADR-002: Source of Truth Model
```
CONTEXT: collaboration_context is append-only latest-row state.
         There is no normalized event stream.
OPTIONS:
  A) Keep latest-row model — simple queries, no replay, no catch-up for agents
  B) Event log as source of truth — full history, replay possible, more complex queries
  C) Hybrid — keep latest-row for fast "what is current state" reads,
     add event log for history, replay, and webhook delivery

RECOMMENDATION: Option C. The current table stays as a materialized "current view".
  Add collaboration_events for everything that needs ordering or replay.

DECISION NEEDED: Before adding event_id / sequence to any new work.
```

### ADR-003: Context Granularity
```
CONTEXT: Currently captures: active_node, selected_nodes, view_mode, filters, user_message.
QUESTION: What user actions SHOULD be AI-visible?

EXPAND OPTIONS:
  - Hover events (high noise, but shows intent)
  - Viewport bounds (what subgraph is in view)
  - Search/filter state changes
  - Panel state (which tab is open)
  - Time-on-node (dwell time as attention signal)
  - Undo/redo history (shows what the user tried and rejected)

PRIVACY CONSIDERATION: Should users explicitly consent to each context category?
  Should there be a "context privacy dial" in the UI?

DECISION NEEDED: Shapes the context schema and what agents can reason about.
```

### ADR-004: Multi-Agent Coordination
```
CONTEXT: Currently assumes one AI agent. Architecture doesn't prevent multiple.
QUESTION: Should ContextBridge support multiple simultaneous agents?

SCENARIOS:
  - Two Claude instances with different system prompts (e.g., critic + builder)
  - Claude + a local Ollama agent + a specialized embedding agent
  - Agent A proposes, Agent B reviews, user approves

IMPLICATIONS:
  - Messages need agent_id (see 4.4)
  - Commands need per-agent authorization scope
  - UI needs to distinguish which agent sent which message
  - Context updates need to indicate which agent triggered them

DECISION NEEDED: Even a "we don't support this yet" decision clarifies scope.
```

### ADR-005: Command Review Model
```
CONTEXT: POST /api/command is powerful. No review gate exists.
OPTIONS:
  A) All commands execute immediately (current, risky)
  B) All commands go to pending, user must approve each one in UI
  C) Allowlist of "safe" command types auto-execute, destructive ones require review
  D) Agent-level permission tiers: read-only, suggest-only, auto-execute

RECOMMENDATION: Option C minimum. Option D for multi-agent.
DECISION NEEDED: Before any real workbench use of agent-driven mutations.
```

---

## 6. Unexplored Application Surfaces

### 6.1 Near-Term Practical Extensions

**Graph Presence Protocol (Multi-User)**
```
ContextBridge tracks one user's state. Extend it to track N users.
Each user has their own context stream. The WS broadcast includes user_id.
AI agents can see what multiple users are working on simultaneously.
Use case: collaborative knowledge building sessions where AI mediates conflict
  between two users editing the same graph region.
```

**Context-Aware RAG Grounding**
```
CURRENT: RAG queries are context-free — same query, same results regardless of
         what the user is looking at.
EXTENSION: When user POSTs a chat message with context, inject active_node's
           neighborhood into the RAG retrieval prompt automatically.
USE CASE: User selects a cluster of nodes → asks "what's missing here?" →
          AI has the exact subgraph as retrieval context, not just the text query.
FILES AFFECTED: backend/kg_intelligence.py (retrieval), backend/main.py (/api/chat)
```

**Session Replay and Audit UI**
```
With an event log (ADR-002), build a timeline UI component that lets users
scrub through their session history.
USE CASES:
  - "Show me what the AI saw when it made that suggestion"
  - Debugging: replay a session to reproduce an AI reasoning error
  - Training data: export sessions as labeled reasoning traces
IMPLEMENTATION: Add timeline panel to frontend; query collaboration_events
  with sequence range; replay context snapshots.
```

**Passive Navigation Telemetry → Knowledge Gap Detection**
```
Track which nodes users visit, how long they dwell, which edges they traverse.
Aggregate across sessions to build a "navigation heatmap" of the graph.
Use case: nodes that users frequently visit but rarely have context around
  → these are knowledge gaps worth flagging to the AI for enrichment suggestions.
IMPLEMENTATION: Add dwell_time and visit_count to context snapshot aggregation.
  Expose as GET /api/analytics/navigation-heatmap.
```

**Agent-Initiated Proposal Review Flow**
```
CURRENT: Agents can POST /api/command to request mutations.
         There is no user-facing review queue.
EXTENSION: Build a "proposal queue" UI panel:
  - AI proposes: "Add edge from Node A to Node B (reason: X)"
  - User sees pending proposals with Accept/Reject/Modify
  - Accepted proposals execute; rejected ones feed back to AI as context
IMPLEMENTATION: Reuse collaboration_commands table with status=pending;
  add GET /api/commands/pending and POST /api/commands/{id}/review endpoints;
  add ProposalQueue component to frontend.
```

**ContextBridge as MCP Server**
```
Wrap ContextBridge as a Model Context Protocol (MCP) server.
Expose tools:
  - get_graph_context() → active node, selection, view
  - read_messages(limit) → recent chat
  - send_message(text, highlight_nodes) → post to chat UI
  - propose_graph_mutation(command_type, node_id, reason) → submit to review queue

ANY MCP-compatible AI client (Claude Desktop, Cursor, etc.) could then
natively operate inside the user's KG Factory session without custom scripts.
IMPLEMENTATION: Add mcp_server.py in claude_integration/ using the MCP Python SDK.
  Register tools as thin wrappers over existing REST endpoints.
```

### 6.2 Medium-Term Architectural Extensions

**Streaming Context Diffs Instead of Full Snapshots**
```
CURRENT: Every context update writes a full snapshot row.
         Agents re-read the full snapshot even if only active_node changed.
EXTENSION: Introduce context diff events:
  { event_type: "context_delta", changed_fields: ["active_node"], 
    previous: "node-42", current: "node-99" }
BENEFIT: Agents can subscribe to specific field changes.
         Reduces noise for agents that only care about selection changes.
```

**Cross-Session Context Persistence**
```
CURRENT: Context resets between sessions (no session identity).
EXTENSION: Add session_id to context snapshots. Store "last known intent" per session.
  When a user reopens the workbench, the AI can see:
  - What they were working on last time
  - Which nodes they had selected
  - What question they were trying to answer (last user_message)
USE CASE: "Continue where we left off" — AI greets user with a summary of their
  previous session context.
```

**Graph State as Fine-Tuning Signal**
```
SPECULATIVE: Each session produces a sequence of:
  (context_snapshot, user_message, agent_response, user_action)
  
These are labeled reasoning traces. If agent responses are rated good/bad,
you have a dataset for fine-tuning a graph-reasoning model.
IMPLEMENTATION: Add a thumbs up/down rating to ChatPanel messages.
  Export sessions via GET /api/sessions/export?format=jsonl.
  Each JSONL record = one (context, message, response, rating) tuple.
```

**Autonomous Graph Hygiene Agent**
```
A background agent that watches the graph (not the user's active session)
and proactively flags:
  - Orphaned nodes (no edges, no recent visits)
  - Duplicate nodes (high embedding similarity)
  - Stale edges (source or target node heavily updated, edge reason outdated)
  - Dangling references (node mentioned in another node's properties but no edge)

Implementation: Scheduled job using existing KG Intelligence backend.
  Posts hygiene suggestions to collaboration_messages with action_required=True.
  User reviews in proposal queue.
```

**Agent Marketplace / Plugin Protocol**
```
ContextBridge becomes a universal interface that ANY agent can plug into.
Define an AgentManifest schema:
  { agent_id, display_name, capabilities: ["read_context", "send_message", "propose_mutations"],
    trigger_conditions: ["on_node_selected", "on_user_message", "on_schedule"],
    endpoint or mcp_server_url }

Register agents via POST /api/agents/register.
ContextBridge routes events to registered agents based on trigger_conditions.
Use case: plug in a citation agent, a consistency checker, a summarizer,
  a question generator — each activates on different context triggers.
```

---

## 7. Risk Register

| # | Risk | Severity | Status | Mitigation Path |
|---|---|---|---|---|
| R1 | `POST /api/command` has no authentication | **Critical** | Open | Add API key auth before any non-local use |
| R2 | `sender=claude` / `claude_response` lock-in | High | Open | Provider-neutral refactor (see §4.3) |
| R3 | No unread queue exposed → agents reprocess seen messages | High | Open | Add `/api/messages/unread` + `/api/messages/read` |
| R4 | Frontend WS types incomplete → silent type errors | Medium | Open | Normalize `WebSocketMessage` discriminated union |
| R5 | Append-only context with no event_id → no idempotency | Medium | Open | Add event envelope schema (ADR-002, ADR-005) |
| R6 | No audit trail for AI-visible user state | Medium | Open | Add event log table; expose inspection endpoint |
| R7 | No outbound webhook auth → SSRF if webhooks added | Medium | Preemptive | Define HMAC signing policy before implementing webhooks |
| R8 | Multi-database schema types not propagated to context | Low | Open | Context snapshots don't include active DB schema_type; agents may misinterpret node IDs across DB switches |
| R9 | No automated tests for CollaborationManager | Medium | Open | Add pytest suite for all CollaborationManager methods |
| R10 | Agent polling misses rapid context changes | Low | Structural | Addressed by ADR-001 (WS-first agent transport) |

---

## 8. Recommended Deep Dive Session Agenda

**Suggested order for the modernization session:**

```
PHASE 1 — Foundation Decisions (ADRs first, code second)
  [ ] ADR-001: Decide primary live transport (REST poll vs. WS participant vs. webhooks)
  [ ] ADR-002: Decide source of truth model (latest-row vs. event log vs. hybrid)
  [ ] ADR-005: Decide command review model (auto vs. gated vs. tiered)

PHASE 2 — Fix Broken Contracts
  [ ] Expose GET /api/messages/unread + POST /api/messages/read (P0)
  [ ] Normalize WebSocket message types in types.ts (P0)
  [ ] Add API key auth to /api/command and /api/chat/claude (P0 security)

PHASE 3 — Provider Neutrality
  [ ] Add /api/chat/agent alias; keep /api/chat/claude
  [ ] Add agent_id field to collaboration_messages
  [ ] Update frontend to handle both claude_response and agent_response WS events

PHASE 4 — Event Architecture (if ADR-001/002 decided)
  [ ] Add collaboration_events table with event_id + sequence
  [ ] Wrap all WS broadcasts in versioned event envelope
  [ ] Expose GET /api/events?since_sequence=N for agent catch-up

PHASE 5 — First Unexplored Application (pick one)
  [ ] Option A: MCP server wrapper (highest leverage, enables Claude Desktop integration)
  [ ] Option B: Proposal review UI (highest UX value, makes commands safe)
  [ ] Option C: Context-aware RAG grounding (highest intelligence value)
```

---

## 9. Files to Read First in the Deep Dive Session

Read these in order for fastest orientation:

1. `backend/collaboration.py` — owns all state; read completely
2. `backend/main.py` — search for `@app.post("/api/context"`, `@app.post("/api/chat"`, `@app.websocket` — these are the 4-5 routes that matter
3. `frontend/knowledge-graph-factory/components/Layout.tsx` — `syncContext` function is the source of all context updates
4. `frontend/knowledge-graph-factory/services/websocket.ts` — see the incomplete `WebSocketMessage` type
5. `claude_integration/kg_context.py` and `kg_execute.py` — 50 lines each; understand the polling pattern

Then read this handoff document's §3 (Data Flow Traces) while the code is fresh.

---

## 10. Naming Alternatives (for consideration in this session)

The current name "ContextBridge" is accurate but generic. Alternatives ranked by descriptiveness:

| Name | Rationale | Best fit if... |
|---|---|---|
| **GraphPresenceBus** | Captures event-bus nature + graph awareness + live presence | You expand to multi-user, multi-agent |
| **AgentSessionLink** | Precise: it links an agent to a live user session | You keep it single-agent, single-user |
| **LiveContextRelay** | Emphasizes real-time relay character | You go WebSocket-first for agents |
| **SessionAwarenessGateway** | Protocol-level framing; gateway through which agents gain awareness | You go MCP-server direction |
| **ObserverBus** | Observer pattern + event bus; architecturally honest | You commit to event-log source of truth |
| **AgentContextMesh** | Forward-looking; mesh implies N agents, N users | You go multi-agent marketplace direction |

---

*End of handoff packet. This document should be provided as system/user context to the receiving deep-dive session before any architecture or implementation discussion begins.*
