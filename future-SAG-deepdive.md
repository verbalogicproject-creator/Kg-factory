# Future SAG Deep Dive — Session Handoff
**Date:** 2026-06-05
**Status:** Open brainstorm + prioritized shortlist. Companion to `SessionAwarenessGateway-decisions-2026-06-05.md` (architecture decisions) and `ContextBridge-deepdive-handoff-2026-06-05.md` (code map).
**Receiving session goal:** Plan and prototype applications that go beyond the KG Factory workbench — explore SAG as a *runtime frontend* for agent systems (Claude Code first, others next), plus dev / debugging / testing / communication surfaces.

---

## 1. Why This Document Exists

The first SAG implementation session shipped Stages 0–3 (pytest scaffold, schema migrations, unread/read + active_db endpoints, agent authentication + admin CLI). At Checkpoint A the user opened a live workbench, clicked nodes, and watched a remote Claude session read the context and respond into the chat panel — the first end-to-end SAG loop.

That moment revealed a thesis the original architecture didn't name out loud:

> **SAG is not (only) a feature inside KG Factory. It is a visual + interactive runtime layer for AI agent systems. The "graph" is a generalizable surface for showing what any agent is doing, has done, or is about to do.**

This document captures that thesis, brainstorms application surfaces unlocked by it, and ranks a top-5 shortlist for a future planning session.

---

## 2. The Bigger Vision — SAG as Runtime Frontend for Agent Systems

### 2.1 The gap SAG fills

Modern AI agents (Claude Code, Codex, Gemini CLI, custom MCP servers, n8n / LangGraph runtimes) are powerful but **opaque in operation**:

- A user runs Claude Code in a terminal. The agent reads files, reasons, writes code. The user sees a stream of text — but cannot easily see *what the agent is currently looking at*, *what context it pulled into its reasoning*, or *what it's about to do next* until it happens.
- Multi-agent setups are even worse — agents spawn sub-agents, route work to specialists, share context via prompts. The user has no spatial view of who is doing what.
- When something goes wrong, debugging means scrolling backwards through text — no replay, no time-travel, no "show me what the agent saw."

SAG provides the missing visual + interactive layer:

| Agent runtime emits | SAG receives | SAG renders |
|---|---|---|
| "I'm reading file X" | context_updated event with active_node=X | Highlights X on the canvas |
| "I'm about to edit Y" | command_proposed event | Pops up in review queue |
| "I think these 3 things are related" | message with highlight_nodes | Yellow glow + chat message |
| "Sub-agent B is taking over" | event with agent_id=B | Switches active-agent indicator |
| "Done, here's the result" | command_executed event | Updates graph + emits audit row |

The graph is just one rendering of context. The same machinery can render:
- A **file tree** (active_node = current file, selected_nodes = open buffers)
- A **call graph** (active_node = current frame, selected_nodes = stack trace)
- A **task tree** (active_node = current goal, selected_nodes = subtasks)
- A **conversation tree** (active_node = current turn, selected_nodes = referenced context)
- A **dependency graph** (active_node = focused package, edges = imports)

### 2.2 What this means for KG Factory

KG Factory becomes the **first host** for SAG, not the only one. SAG can be extracted as a reusable component:

- **The backend half** (`backend/collaboration.py`, `backend/auth.py`, the new schema) is already provider-neutral after Stages 1–7. It only needs the host-specific routes stripped.
- **The frontend half** (Layout, ChatPanel, GraphView, ProposalReviewPanel after Stage 9) is parameterized over a `context_schema`. KG Factory passes "graph nodes/edges"; an IDE plugin would pass "files/folders"; a debugger would pass "stack frames".

### 2.3 The doorway: SAG as a Claude Code frontend

The most immediate high-impact application is wrapping SAG as an MCP server that Claude Code (and Claude Desktop, Cursor, etc.) consumes. The MCP server exposes SAG capabilities as tools:

```
get_context()              → what is the user looking at right now
read_messages(unread_only) → user instructions/feedback
send_message(text, ...)    → reply to user with highlight_nodes
propose_mutation(...)      → request a graph/file change
list_profiles()            → see what categories of context are visible
emit_progress(...)         → tell the UI "I'm 40% through, doing X"
```

A user runs `claude` in their terminal. Claude Code, configured with the SAG MCP server, gets a visual surface for free — every read, every plan, every edit becomes a visible event in the SAG UI. The user can approve mutations from the UI (matches the Stage 8 maximum-safety model perfectly), watch what's happening live, replay the session later, share it with a teammate.

This is the doorway. Once Claude Code has SAG, every other CLI agent gets it for the cost of one MCP integration.

### 2.4 SAG's agent surface is intelligence-neutral

A second insight, surfaced during Stage 6 dogfooding (and credit to the user for naming it): the framework SAG provides — `agent_registry` for identity, Profiles for capability shaping, the command review queue for human-in-the-loop gating, `audit_log` for forensics, REST + WS for I/O — has **no LLM dependency**. The mechanisms work identically whether the "agent" is a Claude session, a Gemini session, an MCP client, **or a 20-line Python cron script with no language model at all**.

This means SAG is not just *provider-neutral* (Claude vs Gemini vs Cursor); it is **intelligence-neutral** (LLM vs deterministic vs rule-based vs scheduled).

The implication is a dramatic shift in the cost calculus of *spinning up a new agent*. An LLM agent costs dollars per day in API spend; a rule-based or cron-style agent costs cents per *year* in compute. But both share the entire SAG operator surface — same dashboard, same audit trail, same disable-key flow, same Profile constraints. From the user's perspective, a hygiene-bot and Claude-itself are administered identically.

This expands the addressable agent population from "LLMs the user is paying for" to **"every useful piece of automation the user wishes existed"**. The break-even for adding a new agent drops from "is this worth $X/month in API spend?" to "is this worth 30 minutes of Python?"

Architectural consequences:
- Every section of this brainstorm should be re-read with the question "what is the deterministic version of this?" — see §4.6 for the expanded catalogue.
- Stage 8's "every change needs user approval" decision is even more valuable in the intelligence-neutral frame: a misbehaving rule-based agent can't escape the review queue any more than a misbehaving LLM agent can.
- Tooling for *authoring* script-style agents matters now — see Q9 in §6.

---

## 3. What SAG Already Provides (Capability Inventory, post-Stage-3)

| Capability | Maturity | Usable by external apps? |
|---|---|---|
| Append-only context log with structured fields | ✅ live | Yes (via REST) |
| Bidirectional chat (user ↔ agent) | ✅ live | Yes |
| Highlight nodes from agent → UI | ✅ live | Yes |
| Multi-agent identity + scrypt auth | ✅ live (Stage 3) | Yes |
| Tier-based permission model (read_only / suggest_only / propose_only) | ✅ live | Yes |
| Active-DB / schema_type capture | ✅ live | Yes |
| Unread/read message queue | ✅ live | Yes (auth-gated) |
| WebSocket broadcast to frontend | ✅ live | Yes |
| Versioned event envelope + sequence + event_id | 🟡 Stage 4 | Soon |
| `GET /api/events?since_sequence=N` catch-up | 🟡 Stage 4 | Soon |
| Context Visibility Profiles (capability shaping) | 🟡 Stage 6 | Soon |
| User-gated mutation approval queue | 🟡 Stage 8 | Soon |
| Immutable audit log of every mutation + agent id | 🟡 Stage 8 | Soon |
| Frontend Proposal Review UI | 🟡 Stage 9 | Soon |
| MCP server wrapper | ❌ planned (Phase B) | Not yet |
| Cross-session persistence (session_id) | 🟡 column exists; UX not built | Soon |
| Session replay UI | ❌ planned (Phase D) | Not yet |

Anything marked ✅ is fair game for the future session to build on top of TODAY. Anything 🟡 will land before the future session begins (assuming this implementation continues through Stage 10).

---

## 4. Application Brainstorm

Organized by domain. Wide net — not everything here is good, but the future session should see the full opportunity space before picking five.

### 4.1 Development Assistance (8 ideas)

1. **Claude Code Live View** — A KG Factory tab that shows what Claude Code is currently reading/editing in a running session. Visualizes file tree as the graph; active_node = current file; selected_nodes = open buffers; highlight_nodes = files Claude flagged as relevant. Powered by SAG-MCP.
2. **Pair Programming Canvas** — User navigates a code graph (functions, files, modules as nodes; imports/calls as edges); agent follows; suggests refactors as proposals. The Stage 8 approval queue keeps the user in control.
3. **Codebase Onboarding Agent** — New dev opens SAG against a repo. Agent says "here's the entry points; click to follow". Sequence becomes a guided tour. Onboarding becomes interactive instead of doc-reading.
4. **Multi-Agent Code Review** — Agent A proposes a PR; agent B reviews structurally; agent C runs tests; user adjudicates conflicts via the review queue. Different agent_ids with different tiers + profile constraints.
5. **Refactoring Orchestrator** — User intent: "extract this into a service". Agent plans 12 file changes; each lands as a separate command_proposed in the review queue; user steps through. Each rejection becomes feedback context for the next proposal.
6. **Visual Diff Explorer** — Graph of changed files + their dependencies + their callers. Agent narrates "this change ripples to N consumers; here are the risky ones". Powered by replay over command_executed events.
7. **Real-Time Test Generation** — Agent watches you write code in your editor (via MCP file-change events fed back as context_updated); proposes a test for each new function. Test goes through review queue.
8. **Spec ↔ Code Trace** — Spec doc is one node graph; code is another; agent maps them. Selecting a spec node highlights the implementing code nodes (and vice versa). Drift between the two becomes visible.

### 4.2 Debugging + Session Replay (6 ideas)

9. **Claude Code Session Debugger** — Replay any past Claude Code session, step-by-step. Each event in `collaboration_events` becomes a timeline frame. Selecting a frame restores the context the agent saw at that moment. Debugger asks "what would you have done differently here?"
10. **Failure Forensics** — When a session goes wrong, find the divergence point. Diff the actual context-update trace against a known-good trace. Surface the first event where they diverged.
11. **Reasoning Trace Explorer** — Render the chain of `context_updated → agent_response → command_proposed → command_executed` as a navigable directed graph. Click any node to see the full envelope. Like Lighthouse for agent reasoning.
12. **Multi-Session Comparison** — Two sessions side-by-side. Highlights divergence. Powers A/B testing of prompts, models, or profiles.
13. **Bug Reproduction Kit** — Export a session as a single JSONL file containing every event in order. Send to a colleague (or to support). They replay it in their SAG instance and see exactly what you saw.
14. **A/B Reasoning Test** — Run the same task with two different agents in parallel against the same context stream. Compare command sequences, message content, eventual outcomes. Pick the better strategy.

### 4.3 SAG as Runtime Frontend (the doorway) (9 ideas)

15. **SAG-MCP Server** — The headline product. Any MCP-speaking client (Claude Desktop, Cursor, Continue, custom Claude Code rigs) gets a SAG visual surface. Tools: `get_context`, `read_messages`, `send_message`, `propose_mutation`, `list_profiles`, `emit_progress`.
16. **Agent Fleet Dashboard** — N concurrent agents working on different tasks. Each has its own context lane in the UI. User can mute, tier-down, or pause any agent. Powered by agent_id-keyed event filtering.
17. **Cross-Agent Communication Bus** — Agents can send messages to each other through SAG (sender=agent_a, recipient=agent_b). User sees the chatter on a sidebar. Becomes a transparent multi-agent orchestrator.
18. **Agent Identity Introspection** — Click any node in the graph; see "agent X added this 3 minutes ago, reason: Y, audit row #1234". Every change has provenance.
19. **Visual Permissions Editor** — Drag-and-drop UI for assigning tier + profile + command allowlist to each agent. The data model already exists (agent_registry); this is just a frontend.
20. **Live Token Usage / Cost Tracking** — Per-agent token spend over time. Graph view of which agents are expensive. Emit a `cost_update` envelope after each agent response.
21. **Agent Lineage Graph** — When agent A spawns agent B (e.g., via Claude Agent SDK), visualize the spawn tree. Each agent shows up as a node; messages flow as edges.
22. **Sandboxed Execution Surface** — Agents propose `run_command` / `read_file` / `network_request` mutations; profile allowlist gates each one; review queue gives user final say. Generalizes Stage 8 from graph mutations to arbitrary side effects.
23. **Streaming Stdout Capture** — When an agent is running a long subprocess, stream its output to a dedicated chat-panel-style view in SAG. User can interrupt from the UI. Closes the loop on "agent ran a thing, what did it print?"

### 4.4 Testing + QA Automation (4 ideas)

24. **Session-as-Test-Fixture** — Capture a real successful session. Replay it as a regression test that asserts the same context updates + agent responses happen at each step. Caught regressions = a fingerprint divergence.
25. **Coverage Heatmap** — Aggregate `active_node` visits across all sessions. Show which graph regions are exercised; which are dead. Both for the *user's* navigation AND for *agent's* attention.
26. **Adversarial Agent** — Auto-generate variations of user actions; replay them against a fresh session; find where the system breaks. Fuzzing for AI workbenches.
27. **Test Scenario Generator** — Agent watches you work for an hour; proposes 10 acceptance tests in the review queue. You approve the good ones; they become regression fixtures.

### 4.5 Communication + Handoff (5 ideas)

28. **Session Resume** — User reopens workbench. Agent greets: "Last time you were investigating X (showing the active_node and last 3 user messages). Continue?" Powered by session_id + last-seen telemetry.
29. **Cross-Human Handoff Packet** — Export current session as a self-contained bundle (events + graph snapshot + open proposals). Send to a colleague. They import; the agent says "Picking up where Sarah left off — she was working on X."
30. **Multi-Human Collaboration** — Two humans share one workbench. Each has their own active_node. Agent mediates: "Alice is on node A, Bob is on node B, these are connected via edge E. Want to merge focus?"
31. **Session Journaling** — End-of-session, agent auto-narrates "you worked for 2 hours, focused on cluster X, made 3 mutations, asked about Y twice". Becomes a personal worklog.
32. **Teaching Mode** — Instructor records a session. Students replay it; agent narrates in real-time why each action happened. Education tool.

### 4.6 Background / Autonomous Agents — INTELLIGENCE-NEUTRAL (10 ideas)

Per §2.4: many of these need no LLM. A `*` marks the agents that should ship as pure-Python rule-based scripts. Cost-per-run for those is rounding-error compared to LLM agents, and they inherit SAG's identity / audit / Profile surface for free.

33. **Graph Hygiene Daemon** `*` — Background agent (no user interaction). Watches for orphan nodes, duplicate concepts, stale edges. Posts findings as low-priority chat messages. ~80 lines of Python; runs hourly via cron.
34. **Drift Detector** `*` — Periodically compares current graph state to a baseline JSON snapshot. Flags unexpected schema or structural changes. Useful for shared/team graphs.
35. **Scheduled Enrichment** — Nightly agent run that adds metadata (embeddings, summaries, classifications) to new nodes. LLM-driven because embeddings need a model; output digest message in chat.
36. **Watchdog Agents** `*` — User-configurable: "Alert me when any node tagged X is modified" or "Tell me if the agent enters profile Y". Becomes a personal alerting system. Implemented as a small DSL evaluator over WS event streams.
37. **Schema Integrity Watchdog** `*` — Subscribes to `database_updated` envelopes; runs row-count + foreign-key sanity queries against the active DB; posts an `action_required: true` message if anomalies appear. ~50 lines; no model required.
38. **Audit Summarizer** `*` — Nightly cron; reads `audit_log` table; emits a daily digest message (or emails it) with per-agent activity counts. Pure SQL + smtp; useful for compliance reviews.
39. **External Inbox Bridge** `*` — Polls Linear / GitHub / Slack on a schedule; emits `user_message` envelopes when matching tickets/PRs/messages arrive. SAG becomes a unified inbox for human and external-system signals. Different bridge per integration; same SAG plumbing.
40. **Activity Journal Writer** `*` — Subscribes to `context_updated`; writes a markdown file per session summarizing what was worked on. No LLM (or optional LLM summary pass at end-of-session only).
41. **Deadline Tracker** `*` — Reads a TODO file; fires `user_message` envelopes when items approach due dates. Lightest possible agent: ~30 lines of Python + a CLI to add deadlines.
42. **Health Check Agent** `*` — Periodically POSTs to `/api/health` and to a few canary endpoints; opens a `command_proposed` for self-test failures so the user notices a quiet system regression.

### 4.7 Speculative / Wild (4 ideas)

37. **SAG-as-Classroom** — Instructor's actions broadcast to N students; agent narrates; students can fork their own session at any point.
38. **SAG-as-Game** — Interactive narrative where the graph is the world state and the AI is the game master. Players propose actions; AI responds.
39. **SAG-as-Org-Chart** — Track team activity; AI insights on workflow patterns. Each team member is an agent.
40. **SAG-as-Research-Lab** — N competing hypotheses tracked simultaneously; AI compares outcomes; user picks the winning theory.

---

## 5. Prioritized Shortlist (Top 5 for the Future Session)

Ranked by **impact × leverage / effort**. Each entry: what it is, why it's high-leverage, rough effort, key risks.

### 5.1 SAG-MCP Server (the doorway)

**What:** A Python MCP server (`agent_integration/sag_mcp_server.py`) wrapping the existing REST endpoints as tools. Once Claude Code (or Claude Desktop, Cursor, etc.) is configured with it, those agents natively operate inside SAG.

**Why high-leverage:** Every other application surface below benefits. Without MCP, SAG only works with `kg_execute.py`-style custom integrations. With MCP, the addressable population is "anyone running Claude Code", which is approximately *every developer doing serious agent work*.

**Effort:** Small. The MCP Python SDK + 6 thin wrappers around existing routes. 1–2 sessions of work.

**Risks:**
- MCP spec evolves; need to pick a stable version
- Tool naming collisions with the agent's other MCP servers
- Permission model: how does the MCP client get a SAG agent key? (Bootstrap-key flow needs UX work)

**Prereq:** Stages 1–9 of current SAG plan landed. (Auth, profiles, review queue must exist.)

### 5.2 Claude Code Session Debugger

**What:** A new "Replay" tab in KG Factory that loads any `session_id` from `collaboration_events` and lets the user scrub through it. Each timeline position restores the context the agent saw; clicking a `command_proposed` event shows the reasoning that led to it.

**Why high-leverage:** Closes a massive gap in current agent UX — there's no way today to ask "what was the agent looking at when it made this decision?" Solves real debugging pain. Plus, the data is already being captured by Stage 4's event log.

**Effort:** Medium. Backend: `GET /api/sessions/{id}/replay` route. Frontend: timeline component + event-detail panel. ~2 sessions.

**Risks:**
- Event log size for long sessions — need pagination + summarization
- UX of scrubbing through a high-volume event stream
- What does "restore context" mean when the underlying graph has changed since? (Show a "reconstructed view" vs. "current view with annotations")

**Prereq:** Stage 4 (event envelope) + Stage 5 (frontend consumes envelope) landed.

### 5.3 Agent Fleet Dashboard

**What:** A KG Factory mode that shows N concurrent agents, each with their own lane. Per-agent: current activity, last message, pending proposals, recent audit entries, cost-to-date. User can mute / tier-down / pause any agent from this surface.

**Why high-leverage:** Sets up the multi-agent ecosystem. Once SAG supports a fleet view, ideas like multi-agent code review, cross-agent communication bus, and agent lineage become natural extensions.

**Effort:** Medium. Backend: per-agent stats endpoints + agent-state event types. Frontend: lane-based layout component. ~2 sessions.

**Risks:**
- Visual scaling: how to handle 10+ agents
- Defining "current activity" cleanly — what's the per-agent equivalent of "what is the user looking at?"
- Pause semantics — does pause mean "stop accepting auth" or "queue events without delivering"?

**Prereq:** Stages 1–9. Best done after SAG-MCP so external agents are realistic.

### 5.4 Pair Programming Canvas (generalized-graph SAG)

**What:** Demonstrate that SAG's "graph" isn't only knowledge-graph. Add a `context_schema` parameter to the context envelope (e.g., `kg`, `file_tree`, `call_graph`, `task_tree`). Build a minimal `file_tree` renderer that swaps out GraphView. Now `active_node` is a file path, `selected_nodes` is the open buffers.

**Why high-leverage:** Unlocks every form factor outside KG Factory. Without this, SAG is "a knowledge graph tool"; with this, SAG is "a visual runtime layer for agent systems".

**Effort:** Medium-large. Frontend: pluggable renderers. Backend: minor (context_schema field in envelope). ~3 sessions.

**Risks:**
- Renderer abstraction: hard to get right on first try
- File tree is the easy case; call graphs or AST views need real work
- Might be worth doing as a separate spike before committing to a generalization

**Prereq:** Stages 1–9. Probably worth doing after SAG-MCP (item 5.1) so the architecture is shaped by real consumer needs.

### 5.5 Session Resume (cross-time SAG)

**What:** When the user reopens the workbench, the agent greets them with "Last time you were investigating X — here's where you left off." Implementation: `session_id` indexing + an "intent extraction" pass that summarizes the last N user messages and the active subgraph.

**Why high-leverage:** Surprisingly cheap to build (the data is already captured), surprisingly valuable as a daily UX — every return to the workbench becomes warm-start instead of cold-start.

**Effort:** Small-medium. Backend: `GET /api/sessions/last-active` + intent-summary endpoint (uses existing RAG provider). Frontend: greeter overlay. ~1 session.

**Risks:**
- "Intent extraction" quality depends on the LLM. Might feel hollow if generic.
- Privacy: do users always want auto-restored context? Need an opt-out.

**Prereq:** Stage 4 (so `session_id` is on every event). No other dependencies.

---

## 6. Open Questions for the Future Session

The future session should answer these before any of the top-5 ships. Capture as ADRs.

| # | Question | Why it matters |
|---|---|---|
| Q1 | Is SAG a *component* extractable into its own repo, or stays embedded in KG Factory? | Affects packaging, public API stability, and how generalized the abstractions need to be. |
| Q2 | What is the canonical context schema beyond knowledge-graph? (file_tree, call_graph, task_tree, etc.) | Determines how 5.4 (Pair Programming Canvas) is built. |
| Q3 | Does the MCP server (5.1) ship as part of `agent_integration/` or as a separate publishable package on PyPI? | Affects discoverability for external Claude Code users. |
| Q4 | How do multiple agents identify themselves to each other through SAG? | Required for fleet dashboard (5.3), cross-agent bus, lineage. |
| Q5 | Replay (5.2) — show "context as it was" or "current graph with annotations"? | UX design call with deep implications. |
| Q6 | Per-agent cost tracking (idea 20) — does SAG attempt to track token usage, or is that the agent's responsibility? | Defines whether SAG becomes a billing/quota surface. |
| Q7 | Session-resume (5.5) intent extraction — which provider? Local model or always Claude/Gemini? | Cost + privacy + latency trade-off. |
| Q8 | If SAG is extracted (Q1), what's the licensing? | Open-source strategy needed. |
| Q9 | Should SAG ship a minimal Python "agent SDK" (`sag-agent-py`) so script-style agents register / post messages / propose mutations in ~5 lines? Or is the existing REST + X-Agent-Key surface low-friction enough? | Decides developer-experience for the intelligence-neutral agent population (§2.4). The break-even calculus for "is this worth 30 minutes of Python" only works if the API surface stays trivial. |
| Q10 | Should the existing `agent_registry.permission_tier` be extended with a fourth tier `cron` (or `script`) that makes rule-based-agent semantics explicit (no chat input expected; periodic activation only)? Or is `read_only` / `suggest_only` / `propose_only` already enough? | Affects how the operator dashboard renders mixed AI / non-AI agent fleets. |

---

## 7. Cross-Cutting Considerations

### 7.1 Backward compatibility with KG Factory

Anything built on top of SAG must not regress the KG Factory experience. The knowledge-graph use case is the reference deployment — every abstraction needs to land back in KGF cleanly.

### 7.2 Performance

Several brainstorm items (session replay, fleet dashboard, coverage heatmap) require querying large event logs. The future session should size:
- How many events per active session per minute (envelope rate)
- Realistic session length (events per session)
- Multi-session aggregate volume
- Whether to add a summarization tier (rollup tables) before event_log becomes too large to scan

### 7.3 Privacy

Several application surfaces (passive telemetry, session journaling, drift detection) capture and process more user activity than the current workbench does. Profiles partially address this, but the future session should consider:
- Explicit opt-in for telemetry-derived features
- Local-only processing for sensitive context
- Export controls for handoff packets (is the recipient's SAG instance trusted?)

### 7.4 Security at scale

The current security model (per-agent API keys, profile constraints, audit log) was designed for single-user local-backend usage. The fleet dashboard, MCP server, and cross-human handoff start to stretch this. Future session should consider:
- Whether to introduce a host/tenant concept above agent_id
- Whether mTLS or signed tokens replace shared API keys for high-trust scenarios
- Whether webhooks need to come back (decisions doc deferred them)

---

## 8. Suggested Future-Session Agenda

```
PHASE 1 — Decisions (ADRs Q1-Q8 above)
PHASE 2 — Prototype Spike: SAG-MCP Server (Item 5.1)
  - Smallest viable MCP server wrapping current REST.
  - Connect to Claude Desktop, run a real task.
  - Document the friction points found.
PHASE 3 — Replay Debugger (Item 5.2)
  - Backend session-replay endpoint.
  - Frontend timeline component.
PHASE 4 — Generalized Context Schema (Item 5.4)
  - Add context_schema to envelope.
  - Build file_tree renderer.
  - Validate by running SAG against a code repository.
PHASE 5 — Fleet Dashboard (Item 5.3) — after 5.1/5.4 stabilize
PHASE 6 — Session Resume (Item 5.5) — lightest, cheapest, can interleave anywhere
```

If the future session can only land ONE thing, the recommendation is **5.1 SAG-MCP Server**. It unlocks every other item on the list.

---

## 9. Critical File References (for the future session)

- `SessionAwarenessGateway-decisions-2026-06-05.md` — architecture decisions, schema, profile spec
- `ContextBridge-deepdive-handoff-2026-06-05.md` — code map + data flow traces
- `future-SAG-deepdive.md` — this document
- `backend/collaboration.py` — `CollaborationManager` class; central state owner
- `backend/auth.py` — per-agent auth dependency; the model for MCP-side identity
- `backend/main.py` — all routes; where MCP would integrate via thin REST wrappers OR direct in-process calls
- `frontend/knowledge-graph-factory/components/Layout.tsx` — host of any new tab/mode
- `frontend/knowledge-graph-factory/components/GraphView.tsx` — the renderer that needs to be generalized for non-KG contexts (item 5.4)
- `frontend/knowledge-graph-factory/types.ts` — where `EventEnvelope` lives after Stage 4

---

## 10. Sentence to Re-Anchor the Future Session

> **SAG started as a collaboration layer for one workbench. Checkpoint A showed it's actually the visual runtime layer for any agent system. Checkpoint B showed it's *intelligence-neutral* — the same operator surface administers an LLM session and a 30-line Python cron with identical security, audit, and review semantics. The next session designs two doorways: SAG-MCP (Claude Code becomes a watchable, replayable workbench) and the agent SDK (every useful piece of automation the user wishes existed becomes a 30-minute build).**

*End of handoff packet.*
