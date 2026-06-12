# POC Seam C — START HERE

> **FUTURE-OPUS (you, in a fresh session):** read this entire document before any tool call. The **pre-implementation clarification loop in §7** runs BEFORE any code is written. The whole point of this POC is that it is concept-proving — that requires resolving the questions in §7 first, with the user.

---

## §0 — What this document is

This is the entry point for the Seam C POC, written by Opus in a previous session (2026-06-12) and intended to be read by a future Opus session that will begin the build in fresh context.

It is comprehensive on purpose. The previous session did the upfront epistemic work (vision validation, research, seam-decision framing) and committed to a parallel-POC strategy. This doc preserves all of that so a fresh session does not have to redo it. The build can begin from a grounded position.

**Do not skip §7.** It defines the clarification loop that must complete BEFORE any implementation begins. Skipping it produces a POC that demos something but proves nothing.

---

## §1 — Where the project is, as of 2026-06-12

kg-factory is paused on production while two parallel POCs validate the studio architecture before commitment.

### State of the codebase

- Backend: FastAPI at `127.0.0.1:8000`, SAG service module at `backend/sag.py` (sag-event-protocol/1.0), five SAG endpoints live (`/api/studios`, `/api/studios/{id}/manifest`, `/api/sag/operation`, `/api/sag/deictic-query`, `/api/sag/catalog`)
- Frontend: `frontend/knowledge-graph-factory/` (production app) + `hub/` (studio host shell, v1.1 polished)
- Project conventions: `/data/data/com.termux/files/home/kg-factory/CLAUDE.md`
- Live processes (likely stale by the time you read this — verify with `ps`): backend, hub vite dev server

### Two parallel POCs running

- **Seam B POC** at `/data/data/com.termux/files/home/kg-factory/poc-seam-b/` — being built by Sonnet in a separate session. Contract at `poc-seam-b/sonnet-poc-handoff.md`. Live communication at `poc-seam-b/instructions-and-communication-billboard.md`. **Check this billboard before starting C work** — Sonnet's findings affect C's design.
- **Seam C POC** at `/data/data/com.termux/files/home/kg-factory/poc-seam-c/` — this one. You are about to design and build it with the user.

### Memory anchors to surface

Run a memory read on these (or have the auto-memory system surface them — they should be in `MEMORY.md`):
- `project_human_connection_thesis.md`
- `project_architectural_methodology_roots.md`
- `project_sag_dual_role.md`
- `project_sag_deictic_addressing.md`
- `project_contextual_embeddings_methodology.md`
- `project_hub_as_daw_studios_as_vst.md`
- `project_agent_as_plugin_workflow.md`
- `feedback_observable_checkpoints.md`
- `feedback_design_lock_loop.md`
- `feedback_scope_bounded_honesty.md`

---

## §2 — The Three Seams (recap)

| Seam | Placement | Status |
|---|---|---|
| **A** | Gemini IN the dispatch path (interprets and fires directly) | Anti-pattern — DO NOT build. Breaks fact-arbitration. |
| **B** | Gemini ABOVE the dispatch path (advisory; user confirms) | Sonnet POC underway in `poc-seam-b/` |
| **C** | Gemini AS a studio (encapsulated within the bus, same protocol contract as any other studio) | **This POC** |

**Why C is the harder, more-interesting POC:** Seam B is a known shape (it's essentially MCP + confirmation). Seam C tests whether an LLM-backed studio can coexist with deterministic studios on the same SAG bus without breaking the contract. This is a question SAG will hit *anyway* — proving it now means the studios architecture can be designed against grounded data.

---

## §3 — The architectural property Seam C must prove

A studio is, by SAG contract:
1. Registers via §8.4 registration handshake with declared kinds + input names
2. Emits typed SAG events
3. Receives typed SAG events as operations via §5
4. Has stable lifecycle (load / unload / error states)
5. Its non-determinism (if any) is encapsulated within its boundary

**The Seam C claim:** An LLM-backed studio satisfies all five. Its non-determinism is contained. Its events are typed. Its lifecycle is the same as any other studio's. Other studios (deterministic ones) can route through it transparently — they don't know or care that there's an LLM inside.

**The POC must demonstrably exercise:**
- At least one *other* studio sending a typed event TO the Gemini studio
- The Gemini studio emitting a typed event back
- The receiving studio reacting to the Gemini-emitted event
- All of the above being visible as separate, typed, sequenced events in the SAG log
- The Gemini studio surviving an error case (Gemini API fails) by emitting a typed `error` event rather than crashing the bus

**Why this specifically:** because once this works, we know:
- The studio contract is sufficient for LLM-backed plugins
- The bus can route typed messages through non-deterministic nodes without losing audit
- The lifecycle model can carry LLM-specific failure modes (timeouts, rate limits, malformed responses)
- The composition pattern (studio → studio) works in the simplest case

If any of these break, the studios architecture needs revision BEFORE we build seven of them.

---

## §4 — What the research session (2026-06-12) surfaced

Eight searches across the open-source landscape. Findings that affect Seam C specifically:

### 4.1 Patterns SAG is already in the lane of

- **Declarative schema manifest** — ComfyUI V3 IO.Schema, VSCode `package.json`, MCP JSON Schema tool descriptors, pluggy `@hookimpl`. SAG catalog is in this lane.
- **Durable typed event log** — LangGraph 1.2 treats agent runs as "durable graph execution rather than Python function call." Every transition checkpointed via SQLite/Postgres. SAG events table is mainstream architectural pattern.
- **JSON Schema for LLM↔tools** — MCP, ComfyUI V3 both universal. SAG ops should JSON-Schema-validate payloads (currently does not — gap).

### 4.2 Patterns SAG is missing

- **Activation events** — VSCode's `activationEvents` (e.g., `onCommand`, `onLanguageModelTool`) decouples plugin *loading* from *registration*. SAG studios register but there's no declared activation-trigger model. **This is a gap to discuss in §7 clarification.**
- **Process isolation per plugin** — ComfyUI V3 chose per-pack process isolation specifically to solve dependency conflicts and 3rd-party trust. SAG defers this for now; it's a future-3rd-party problem.
- **Tool discovery endpoint** — MCP servers expose `tools/list` for client-side discovery. SAG has `GET /api/sag/catalog`, similar shape. **Could SAG itself BE an MCP server?** Yes, strategically. Out of POC scope, but architecturally relevant.

### 4.3 Strategic finding: SAG-as-MCP-server

By late 2025 MCP had 10,000+ public servers; OpenAI added native MCP early 2026; Gemini followed; Anthropic donated MCP to Linux Foundation's Agentic AI Foundation. If SAG exposes its operations as an MCP-compatible server, *any* MCP-capable LLM can drive SAG. **Not POC scope** but flag in C-POC documentation as a future architectural alignment.

### 4.4 The most actionable insight for C

The landscape teaches that an LLM-backed *node in a typed graph* is a solved problem (LangGraph does it; ComfyUI's LLM custom nodes do it; n8n's AI nodes do it). What's NOT solved and what SAG specifically proves is: **the LLM node's interpretation steps become facts in an audit log** the same way any other event does.

For C this means: the Gemini studio must emit `gemini_studio.interpretation_emitted` events *every time it interprets an input*, with payload including the input it received, the interpretation it made, and a confidence score. Other studios reading the audit log can later say "the Gemini studio interpreted X as Y — that interpretation is wrong, here is the correction" — and the correction is also a fact.

Sources cited in the prior session's research synthesis: see `~/.claude/projects/.../<jsonl>` or refer to the conversation history. Key URLs were ComfyUI V3 schema docs (Apatero), LangGraph 1.2 release (CallSphere blog), MCP spec at modelcontextprotocol.io, VSCode activation events, Datasette pluggy.

---

## §5 — Seam B's parallel run — what its findings mean for C

Sonnet is building Seam B in `poc-seam-b/`. The B POC tests the *advisory* path. Its mechanical acceptance criteria are in `poc-seam-b/sonnet-poc-handoff.md` §10.

### Before starting C implementation:
1. Read `poc-seam-b/instructions-and-communication-billboard.md`. Check the status board (§2 of the billboard).
2. If B is `completed`, read §7 of the billboard (Completion Summary). The "What surprised you about SAG's protocol" subsection in B's summary directly affects C's design. Honor what Sonnet found.
3. If B is `in_progress` or `blocked`, decide with the user whether to:
   - (a) wait for B to complete before starting C (clean data)
   - (b) start C anyway and reconcile findings later (parallel speed)
4. If B is `not_started`, the user is staging both POCs in parallel. Start C; B's findings will arrive later.

### Specific signals from B that change C's design:

- If B finds that `trace_id` propagation has friction → C should test trace_id linking between *studios* explicitly
- If B finds that JSON payload double-serialization is a real issue → C should test cross-studio payload roundtrips with non-trivial JSON shapes
- If B finds catalog registration is awkward via direct DB → both POCs surface that a registration HTTP endpoint is missing in the backend; the C build may need to propose one
- If B finds the rejection-as-fact pattern works smoothly → C can confidently use the same pattern for studio-to-studio error events

---

## §6 — Candidate POC shapes for C

The previous session did not commit to a specific C use case. That is the user's call, made during the clarification loop in §7. Three viable candidates surfaced:

### Candidate C1 — "Two studios, one Gemini-backed, request-response"

A minimal pair:
- **Studio Alpha** (deterministic) — accepts an input, emits a request event addressed to Studio Gemini, waits for a response event
- **Studio Gemini** (LLM-backed) — receives the request event, calls Gemini 3.5 Flash with a structured prompt, emits a response event with the result + confidence

Properties tested: registration, typed event routing, cross-studio addressing, LLM-as-encapsulated-non-determinism, error handling.

**Strength:** smallest viable C. **Weakness:** synthetic — doesn't map to a real user workflow.

### Candidate C2 — "Skill loader studio + Gemini suggester studio"

Two studios connected:
- **Studio SkillCatalog** (deterministic) — exposes a catalog of available skills/prompts. Accepts a `select_skills` operation with a list of IDs.
- **Studio GeminiSuggester** (LLM-backed) — accepts NL input, emits a `select_skills` operation addressed to SkillCatalog, with confidence

Properties tested: same as C1 plus a real workflow seed (the user's stated vision: "highlight x, y, z and load chosen skills"). The "highlight" is replaced with NL input for POC simplicity.

**Strength:** maps to the user's stated vision. **Weakness:** SkillCatalog content is fake; the studio is a shell.

### Candidate C3 — "Pipeline with Gemini as one of three nodes"

Three studios connected in a typed pipeline:
- **Studio Input** — captures a query
- **Studio Gemini** — interprets/refines the query
- **Studio Output** — formats and displays the refined query

Properties tested: same as C1 plus *multi-step* composition (does the bus survive longer routes through a non-deterministic middle node?).

**Strength:** tests composition. **Weakness:** scope creep risk; three studios is more than the discipline says.

### Default lean (Opus 2026-06-12)

Candidate C1 if the user prioritizes proving the minimum claim. Candidate C2 if the user prioritizes the dogfoodability insight ("pick what you'd miss if it disappeared"). C3 only if both POCs' findings suggest composition is the load-bearing unknown.

---

## §7 — Pre-Implementation Clarification Loop (RUN THIS BEFORE CODING)

**This loop is non-optional.** Do not write code until every question is answered or explicitly deferred. Use AskUserQuestion (a deferred tool — load via ToolSearch) for structured batches if helpful.

### Loop structure

Three batches. Do not collapse them. The order matters: scope before design before integration.

### Batch 1 — Scope (run before anything else)

1. **Use case** — C1, C2, C3, or something else? If C2, what's the skill set? (Mocked skills are acceptable for the POC.)
2. **Number of studios** — exactly two, or willing to go to three? If two, which two specifically?
3. **Acceptable scope creep** — if during build a fourth file/concept becomes "obvious," is the user OK rejecting it? (Confirm the discipline.)
4. **Sonnet's B POC** — wait for it to complete first, run parallel, or ignore until C is done? This determines whether B's findings inform C's protocol assumptions.
5. **POC frontend** — standalone Vite app like B, or wire into `hub/`? (Default lean: standalone, mirror B's setup, no `hub/` collision.)

### Batch 2 — Design (after Batch 1 answers)

6. **Studio runtime model** — does each studio run in its own process (ComfyUI V3 pattern, more realistic but heavier) or as separate threads/modules in one process (simpler POC)?
7. **Event routing** — does Hub route events between studios (centralized routing), or do studios subscribe directly to kinds of interest (decentralized routing)?
8. **Activation events** — does C introduce an `activationEvents` declaration in studio manifests (filling the gap §4.2 surfaced), or defer until post-POC?
9. **Error handling contract** — when Gemini API fails, the Gemini studio emits a typed error event. What kind name (`gemini_studio.api_error`?), what payload shape, and does the calling studio retry or accept failure-as-fact?
10. **Mechanical acceptance criteria** — what concrete pass/fail tests prove C? The previous session did not pre-define these because they depend on §7.1's use case answer.

### Batch 3 — Integration (after Batch 2 answers)

11. **Catalog registration mechanism** — direct DB write (B's pattern), or propose a new backend `POST /api/sag/catalog/register` endpoint? If endpoint, that's a backend change requiring user approval.
12. **Trace_id propagation between studios** — does the calling studio's trace_id propagate into the called studio's response, or does each studio start its own trace? (Default: propagate; this is what makes audit replay work.)
13. **Studio process lifecycle UI** — does the POC show a visual indicator of which studios are loaded/running/errored? (Default: yes, even minimal — it's what makes the lifecycle observable.)
14. **Event log filter** — does the POC have a session_id filter on the event panel? (Default: yes.)

### Loop completion criterion

The loop is complete when every question above has either a clear answer or a documented explicit deferral with reason. **Then** write a §10-style contract document (mirror `poc-seam-b/sonnet-poc-handoff.md`'s structure) at `poc-seam-c/c-poc-spec.md`. **Then** begin implementation.

---

## §8 — Architectural decisions that must come out of the clarification loop

These get recorded in the §7 answers and frozen into the `c-poc-spec.md` contract:

- D1 — Use case choice (C1 / C2 / C3 / other)
- D2 — Process vs thread model for studios
- D3 — Routing model (centralized vs decentralized)
- D4 — Activation events: in scope or deferred
- D5 — Error event taxonomy for LLM studios
- D6 — Trace_id propagation rule
- D7 — Frontend approach (standalone vs hub-wired)
- D8 — Sequence relative to B POC

---

## §9 — Discipline reminders (from `feedback_observable_checkpoints.md` and `feedback_scope_bounded_honesty.md`)

- **POC over-scope is the cardinal sin.** If you can't say in one sentence what the POC proves, the POC is wrong.
- **If finishing the POC requires "just one more thing," stop.** That "one more thing" is the signal that the loop wasn't really proven by what's already built.
- **Decompose claims fact-by-fact** when reviewing whether the POC succeeded. "It works" is not a fact. "Studio Alpha sent event X to Studio Gemini at trace_id T; Studio Gemini emitted event Y at trace_id T within 2s; both visible in `/api/events`" is a fact.
- **The user values observable checkpoints.** Surface partial progress mid-build. Hedged user observations during dogfood become the highest-leverage reframes.

---

## §10 — Done definition

The C POC is done when:
1. The contract `c-poc-spec.md` exists and contains all mechanical acceptance criteria
2. Every mechanical AC passes
3. A REVIEW.md exists at `poc-seam-c/REVIEW.md` documenting what the POC taught us about SAG protocol gaps
4. The findings have been compared to Seam B's findings (read B's `instructions-and-communication-billboard.md` §7 Completion Summary)
5. A synthesis document `poc-seam-c/seam-comparison.md` exists comparing B and C findings — what each proved, what each failed to prove, what the studios architecture should incorporate

Only after step 5 should the studios deep-dive resume.

---

## §11 — Reference index

- Project conventions: `/data/data/com.termux/files/home/kg-factory/CLAUDE.md`
- SAG service: `/data/data/com.termux/files/home/kg-factory/backend/sag.py`
- SAG endpoints: `/data/data/com.termux/files/home/kg-factory/backend/main.py` lines ~2880–3000
- Gemini SDK doc: `/data/data/com.termux/files/home/gemini-sdk/sdk-docs/basic/3.5-flash.md`
- Hub shell (stack reference): `/data/data/com.termux/files/home/kg-factory/hub/`
- Hub build prompt (contract structure precedent): `/data/data/com.termux/files/home/kg-factory/modules/Hub/HUB-BUILD-PROMPT.md`
- Seam B handoff (contract): `/data/data/com.termux/files/home/kg-factory/poc-seam-b/sonnet-poc-handoff.md`
- Seam B billboard (live state): `/data/data/com.termux/files/home/kg-factory/poc-seam-b/instructions-and-communication-billboard.md`
- Modules concept: `/data/data/com.termux/files/home/kg-factory/modules/main-concept.md`
- Auto-memory index: `/data/data/com.termux/files/home/.claude/projects/-data-data-com-termux-files-home-kg-factory/memory/MEMORY.md`

---

## §12 — First three actions for the fresh-session Opus

1. Read this entire document
2. Read `poc-seam-b/instructions-and-communication-billboard.md` to check B's state
3. Greet the user with a one-screen summary of:
   - "I read START-HERE and the B billboard"
   - "B's current status is: <status>"
   - "I'm about to run the §7 clarification loop. Batch 1 has 5 questions. Ready?"

**Do not start implementing.** The discipline is: clarify → contract → build. Skipping clarification produces a POC that demos something but proves nothing.
