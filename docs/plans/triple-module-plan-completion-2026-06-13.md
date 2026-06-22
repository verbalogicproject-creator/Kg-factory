## Triple-Module Plan — Atlas Completion (2026-06-13)

```yaml
ai_card:
  id: triple_module_plan_completion.2026-06-13
  kind: implementation_plan_completion
  status: locked-after-3-round-design-loop
  predecessor: docs/plans/triple-module-plan-2026-06-12.md
  relation: completes; does not replace
  audience: [next_session_opus_in_plan_mode_for_auto_execution, future_humans_reading_back]
  read_order:
    - this file
    - docs/plans/triple-module-plan-2026-06-12.md (the base plan)
    - ~/voice-graph-rag/docs/Aria-integration-subjects-2026-06-12.md
    - ~/voice-graph-rag/docs/session-handoff-2026-06-12.md
    - poc-seam-d/REVIEW.md (the §3 gap-state table)
  locked_decisions_added_today:
    architecture_name:           atlas
    name_lineage:                vox_prototype_to_aria_v1_to_atlas_v2
    awareness_home:              backend_extension_to_sag_studio_states_and_errors_dedup_tables
    hub_scope_stage_0:           minimum_viable_studio_loader_plus_aria_mount_slot
    nof_dialect_stage_3:         cascade_v1_langgraph_v2_in_same_studio
    context_tracks_primitive:    stage_0_chat_multi_context_from_day_1
    nlke_kg_intelligence_merge:  defer_until_checkpoint_c
    first_post_trio_repo:        excalidraw_sequence_c_dual_product
    claude_code_integration:     fold_as_peer_model_in_atlas_hub_alongside_aria_gemini
    brand_application_scope:     architecture_name_only_no_file_or_repo_renames
    v13_handler_dispatch_timing: defer_until_real_cross_process_studio_needed
    checkpoint_shape:            structured_artifact_checkpoint_x_md_per_stage
    aria_persona_for_atlas:      same_aria_one_consistent_voice_across_both_products
  not_re_litigated:
    - Build order from base plan §2 (Canvas \u2192 Aria-core \u2192 rag \u2192 agentic) — STILL LOCKED
    - Aria-core upgrade scope (Lift + SAG adapter + deictic resolver) — STILL LOCKED
    - Aria-core delivery model (npm file: dep relative path) — STILL LOCKED
    - SAG v1.2 gap closure timing (in Stage 0) — STILL LOCKED
    - Plan doc location (kg-factory/docs/plans with cross-project sections) — STILL LOCKED
    - Canvas substrate origin (build fresh, borrow from GraphView, add/remove/edit nodes) — STILL LOCKED
  next_action: user compacts; next session opens plan mode for auto-execution of Stage 0.
```

> Reads as a completion to `triple-module-plan-2026-06-12.md` (referred to as "base plan"). All decisions from the base plan stand; this document adds the layers that became visible during the three crystallization rounds on 2026-06-13.

---

## 1. The architecture has a name — and a lineage

**Atlas.**

Lineage (user-articulated 2026-06-13): **Vox → Aria → Atlas**. Vox was the prototype (in AI-LAB, with awareness.py and context.py — both files now load-bearing here). Aria is v1, the production voice persona shipping in voice-graph-rag. Atlas is v2 — not a different brand from Aria, but the *workstation Aria lives inside*. Same persona; expanded substrate.

**Why it fits:**
- Leverages the user's own "system-atlas" vocabulary already in use for the awareness layer.
- The architecture *is* a map of itself — the awareness extension makes the system self-knowing in a way that justifies the cartographic metaphor.
- DAW analogy still holds: Atlas is the host (the DAW), studios are VST plugins, SAG is the patch bay, Aria is the voice control surface, awareness is the master meter.
- Voice command shape: *"Atlas, show me the connection between these three."*

**Brand application scope** (locked Round 3): architecture-name-only. Docs and conversation say Atlas. No file renames, no repo rename, no CLAUDE.md migration. `kg-factory` stays the repo name. New artifacts use Atlas naming.

---

## 2. Stage 0 — expanded scope (the foundational layer grew)

The base plan §3 scoped Stage 0 as: `modules/node-studio` + `modules/Hub` + backend `sag_studios` validation. Round 1 + Round 2 added two backend layers and one Hub concept. Round 3 confirmed Hub UX stays minimum-viable.

### 2.1 New Stage 0 additions

**A. Awareness backend extension** (backend/database.py + backend/sag.py)

Two new tables alongside `collaboration_events`:

```sql
CREATE TABLE IF NOT EXISTS sag_studio_states (
    studio_id    TEXT    NOT NULL,
    session_id   TEXT    NOT NULL,
    state_data   TEXT    NOT NULL DEFAULT '{}',  -- JSON snapshot
    updated_at   REAL    NOT NULL,
    PRIMARY KEY (studio_id, session_id)
);
CREATE INDEX idx_studio_states_updated ON sag_studio_states(updated_at DESC);

CREATE TABLE IF NOT EXISTS sag_errors_dedup (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    error_type    TEXT    NOT NULL,
    message       TEXT    NOT NULL,
    studio_id     TEXT    NOT NULL DEFAULT '',
    session_id    TEXT    NOT NULL DEFAULT '',
    stack_trace   TEXT    NOT NULL DEFAULT '',
    occurrences   INTEGER NOT NULL DEFAULT 1,
    first_seen    REAL    NOT NULL,
    last_seen     REAL    NOT NULL,
    resolved      INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_errors_dedup_unresolved ON sag_errors_dedup(resolved, last_seen DESC);
CREATE INDEX idx_errors_dedup_match      ON sag_errors_dedup(error_type, message, studio_id);
```

These are direct ports of the patterns in `/storage/emulated/0/Download/claude-projects/AI-LAB/ailab/core/awareness.py`. SAG's `collaboration_events` IS that file's `events` table — already there. These two tables fill the missing layers.

New backend endpoint:

```
GET /api/atlas/snapshot?session_id=<sid>&limit_events=30&limit_errors=10
→ { timestamp, server, studios: {<studio_id>: state_data}, recent_events, unresolved_errors, stats }
```

Mirrors `awareness.py:get_full_snapshot()`. Aria-core, Hub, and Claude Code all query this single endpoint when they need "what's the system state right now?"

**B. Context-tracks primitive** (backend/database.py + frontend/Hub chat surface)

Two more tables, plus an API surface:

```sql
CREATE TABLE IF NOT EXISTS sag_contexts (
    id           TEXT    PRIMARY KEY,         -- UUID
    name         TEXT    NOT NULL,
    session_id   TEXT    NOT NULL,
    metadata     TEXT    NOT NULL DEFAULT '{}',  -- JSON
    created_at   REAL    NOT NULL,
    updated_at   REAL    NOT NULL
);
CREATE INDEX idx_contexts_session ON sag_contexts(session_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS sag_context_messages (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    context_id    TEXT    NOT NULL REFERENCES sag_contexts(id) ON DELETE CASCADE,
    role          TEXT    NOT NULL,          -- 'user' | 'assistant' | 'system'
    content       TEXT    NOT NULL,
    model_id      TEXT    NOT NULL DEFAULT '',  -- aria | gemini | claude | <future>
    timestamp     REAL    NOT NULL,
    metadata      TEXT    NOT NULL DEFAULT '{}'
);
CREATE INDEX idx_context_messages_context ON sag_context_messages(context_id, timestamp);
```

Direct port of `context.py:Context` + `context_manager.py:ContextManager`. **Each context is a track; each model is a mixer channel.** The Hub's chat surface can route any track to Aria, Gemini, or Claude individually. Voice command: *"send this context to Claude"* → backend routes the context to Claude Code via the existing `.jsonl` bridge.

New endpoints:

```
POST   /api/atlas/contexts                → create a named context
GET    /api/atlas/contexts?session_id=…   → list contexts
POST   /api/atlas/contexts/<id>/messages  → append a message
GET    /api/atlas/contexts/<id>/messages  → read messages
POST   /api/atlas/contexts/<id>/export    → export as Claude Code .jsonl
DELETE /api/atlas/contexts/<id>           → delete a context
```

**C. Claude Code as a peer model in Hub** (frontend)

Hub's chat surface gets a model selector per track. Options: Aria (voice + text via aria-core's GeminiLiveProvider), Gemini (text only via google/genai), Claude (via the .jsonl bridge to claude_integration/ scripts). Switching a track's model is a one-click action.

The legacy `kg-factory/claude_integration/` scripts become thin wrappers: their context-fetching reads from `/api/atlas/contexts/<id>/messages` and their execution writes back via the same endpoint. Existing CLI workflow keeps working unchanged; Hub's chat surface is the new canonical entry point.

### 2.2 Updated Stage 0 deliverable layout

Add to base plan §3.1:

```
kg-factory/
├── backend/
│   ├── database.py
│   │   └── + sag_studio_states + sag_errors_dedup + sag_contexts + sag_context_messages tables
│   ├── sag.py
│   │   └── + studio-state upsert helpers + error dedup helpers + context CRUD helpers
│   │   └── + (existing) sag_studios validation in operation_call (v1.2 gap close)
│   └── main.py
│       └── + GET /api/atlas/snapshot
│       └── + POST /api/atlas/contexts + .../<id>/messages + .../<id>/export + DELETE
│       └── + POST /api/atlas/studio_state (studios push their snapshots here)
│       └── + POST /api/atlas/errors (studios push deduped errors here)
│
└── modules/
    ├── node-studio/  (base plan §3.1 — unchanged scope, with state-push integration)
    │   └── + sag-adapter/state-push.ts  (pushes canvas snapshot to /api/atlas/studio_state on change)
    │
    └── Hub/  (base plan §3.1 — unchanged scope, with chat surface added)
        └── chat/
            ├── ChatPanel.tsx        # Routes tracks to selected model
            ├── ContextTracks.tsx    # FL-Studio-mixer-style track list
            ├── ModelSelector.tsx    # Aria | Gemini | Claude per track
            └── claude-bridge.ts     # Thin wrapper over legacy claude_integration/ for now
```

### 2.3 Stage 0 acceptance criteria additions

Add to base plan §3.4:

| AC | Verifiable via |
|---|---|
| AC-S0-12 | `sag_studio_states` table populated; node-studio pushes its canvas snapshot on every meaningful change |
| AC-S0-13 | `sag_errors_dedup` table dedups: same error_type + message increments `occurrences` instead of new row |
| AC-S0-14 | `GET /api/atlas/snapshot` returns valid JSON with `studios`, `recent_events`, `unresolved_errors`, `stats` |
| AC-S0-15 | `POST /api/atlas/contexts` creates a context; messages append; export produces valid Claude Code .jsonl |
| AC-S0-16 | Hub chat surface shows N context tracks; each track has a per-track model selector |
| AC-S0-17 | Switching a track's model from Aria → Claude routes the next message through claude-bridge without losing prior messages |
| AC-S0-18 | Exporting a context produces a .jsonl that Claude Code can resume from |

### 2.4 Updated Stage 0 effort estimate

Base plan §2 estimated 4–6 days. With awareness backend + context-tracks + Claude-Code-as-peer additions: **7–10 days**.

Breakdown:
- node-studio canvas + add/remove/edit + SAG event emission: 3–4 days
- modules/Hub min-viable + sag-client: 1 day
- sag_studios validation in operation_call (v1.2 gap close): 0.5 day
- awareness backend tables + endpoints: 1 day
- context-tracks tables + endpoints: 1 day
- Hub chat surface + track UI + model selector + claude-bridge: 1.5–2 days
- Bootstrap.ts (HTTP catalog register + studio register): 0.5 day

---

## 3. Stage 1 — Aria-core (no change, lineage clarified)

Per base plan §4. The Vox → Aria → Atlas lineage means Aria-core lifts **as-is** for persona: same name, same voice config, same persona files. The SAG adapter + deictic resolver additions are unchanged from base plan §4.2 / §4.5.

The only update: **Aria-core's `contextEngine` now also consumes context-tracks** from `/api/atlas/contexts/<id>/messages` instead of (or in addition to) its internal Zustand context store. This is a thin adapter — `aria-core/src/sag-adapter/atlas-context-bridge.ts` reads context messages and feeds them to Aria's `contextEngine.buildSystemPrompt()`.

When Aria emits a transcript, the message is appended to the active context-track via `POST /api/atlas/contexts/<id>/messages`. The chat history IS the event log filtered by session + context (per `project_hub_as_daw_studios_as_vst.md`).

---

## 4. Stage 2 — rag-graph-pipeline (no change)

Per base plan §5. The studio writes its current state (selected chunks, active questions, exported bundle status) to `/api/atlas/studio_state` on meaningful change — so Aria can answer "what's selected in rag-graph-pipeline right now?" from the awareness snapshot, not from event replay.

---

## 5. Stage 3 — agentic-studio (NOF-CASCADE v1, LangGraph v2)

Per base plan §6, with one update: **both dialects ship**.

- **v1 (Stage 3 first ship):** NOF-CASCADE dialect. Use the existing `modules/agentic-studio/nof_parser.py` as source of truth. Stage 3's first delivery is "wrap the existing CASCADE parser in a canvas UI."
- **v2 (Stage 3 iteration after Checkpoint D):** LangGraph-flavored mode toggle. Adds state-machine nodes, conditional edges, accumulators. NOF-CASCADE remains the serialization layer; LangGraph semantics ride on top.

Effort estimate revised: 6–10 days for v1; v2 is a separate post-Checkpoint-D batch of 3–5 days.

---

## 6. Post-trio sequence (formalized)

Base plan §10 deferred Hub UX polish, the first OS-repo integration, and v1.3 server-side handler dispatch. The 3-round loop crystallized the order:

| Stage | Module / work | Project | Trigger to start |
|---|---|---|---|
| 4 | `modules/awareness-studio` — Hub-mounted visual surface for the awareness snapshot (patch-bay view, mixer/event stream, catalog browser, error board) | kg-factory | After Checkpoint D |
| 5 | `modules/claude-bridge` — formalize Claude Code as a first-class peer studio (currently fold-in via thin wrapper in Stage 0; this stage gives it a real studio surface if dogfood shows it needs one) | kg-factory | After Stage 4, if Checkpoint D / Stage-4 review surfaces "Claude-as-peer needs more than a model selector" |
| 6 | First Aria scanner integration: **Excalidraw** (Sequence C, dual-product crossover) | voice-graph-rag (Aria) + kg-factory (canvas pattern crossover) | Trio shipped + Stage 4 (awareness-studio's mixer view) shipped |
| 7+ | Subsequent integrations: Umami → Outline → Cal.com → Plane | voice-graph-rag | One at a time, friction-log-driven |

---

## 7. Checkpoint template (formalized)

Round 3 locked: structured `CHECKPOINT-<letter>.md` artifact per stage. Each lives in `docs/plans/checkpoints/`.

**Template:**

```markdown
## Checkpoint <letter> — <stage name> (<date>)

```yaml
ai_card:
  id: checkpoint.<letter>.<YYYY-MM-DD>
  kind: stage_checkpoint
  stage: <0|1|2|3|...>
  predecessor: docs/plans/triple-module-plan-completion-2026-06-13.md
  status: <gate_open|gate_passed|gate_held>
```

### 1. AC results table
| AC | Result (PASS | FAIL | PARTIAL) | Evidence (path / trace_id / link) |
|---|---|---|---|

### 2. Reflection prompts (pre-written; user fills in answers)
- *Does <stage primitive> feel like it's at the right level of abstraction?*
- *Did <stage delivery> surface any leak that future stages will inherit?*
- *Is the SAG event granularity right for what comes next?*
- *Is anything you borrowed from earlier (GraphView, jewelry-current, etc.) wrong for the Hub-as-DAW model?*
- *Open-ended: tell me anything that felt wrong about <stage> before we proceed.*

### 3. Hedged-insight surfacing
The single highest-value question (per `feedback_observable_checkpoints.md`):
- *What did you almost not say because you weren't sure if it mattered?*

### 4. Plan revisions captured
List any changes made to `triple-module-plan-2026-06-12.md` or `triple-module-plan-completion-2026-06-13.md` based on this checkpoint's insights. Reference commit SHAs.

### 5. Next-stage gate decision
- [ ] Proceed to Stage <N+1>
- [ ] Hold; surface specific blockers below
- Blockers (if any):
```

**Discipline:** the checkpoint is not closed (`gate_passed`) until §3 is answered. The hedged-insight surface is the load-bearing item — empirically (SAG Checkpoint A/B; 2026-06-05 session) it produces the highest-leverage architectural reframes of any plan stage.

---

## 8. Re-disposition of base plan §10 open questions

| § | Original deferred question | Disposition after 3-round loop |
|---|---|---|
| §10.1 | NLKE ↔ kg_intelligence merge | **Still deferred** to Checkpoint C (Round 2 confirmed) |
| §10.2 | Aria-core NLKE on kg-factory's graph data | **Subsumed under §10.1** — same merge decision covers both |
| §10.3 | First open-source repo to integrate | **Locked: Excalidraw** (Sequence C dual-product crossover, post-trio + Stage 4) |
| §10.4 | Hub UX beyond minimum | **Locked: Stage 4 awareness-studio** surfaces patch-bay / mixer / event-stream / catalog views |
| §10.5 | Server-side handler dispatch (v1.3) | **Still deferred** until a real cross-process studio is needed (Round 3 confirmed) |
| §10.6 | NOF-CASCADE vs LangGraph for agentic-studio | **Locked: Both** — CASCADE v1, LangGraph v2 in same studio (Round 1) |
| NEW | Architecture name | **Atlas** (Round 1) — Vox → Aria → Atlas lineage |
| NEW | Awareness layer home | **Backend extension to SAG** (Round 1) — sag_studio_states + sag_errors_dedup |
| NEW | Context-tracks primitive timing | **Stage 0** (Round 2) — FL-Studio-mixer chat model from day 1 |
| NEW | Claude Code integration model | **Fold as peer model in Hub chat** (Round 2) — legacy CLI becomes thin wrapper |
| NEW | Brand application scope | **Architecture-name only** (Round 3) — no file/repo renames |
| NEW | Checkpoint shape | **Structured CHECKPOINT-<letter>.md per stage** (Round 3) |
| NEW | Aria persona for Atlas | **Same Aria** (Round 3) — Vox prototype → Aria v1 → Atlas v2 |

---

## 9. Risk register additions

Base plan §9 stands. Add:

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R8 | Context-tracks UI doesn't match single-thread mental model — users confused by N tracks | medium | medium — could degrade UX | Stage 0 ships with sensible default (auto-create one track per session); explicit "new track" action is opt-in. |
| R9 | Atlas brand drift — "architecture-name only" leaks into file names / docs without discipline | medium | low — but cleanup compounds | Add a doc-style-guide note: any new file referencing "Atlas" gets a header comment explaining the architecture-vs-file-name boundary. Review at Checkpoint A. |
| R10 | Claude Code peer integration is shallow — `.jsonl` export is one-way, not bidirectional sync | medium | medium — limits the "Claude as live peer" promise | Stage 0 ships the one-way export. If Checkpoint A/B surfaces want for live bidirectional sync, build claude-bridge studio in Stage 5 instead of deferring further. |
| R11 | Context-tracks table grows unboundedly — old contexts accumulate | low | low — but compounds | Add a 30-day cleanup task in backend (mirror of awareness.py's 24h cleanup loop). Configurable retention. |
| R12 | Awareness snapshot endpoint becomes a hot path — Aria + Hub + Claude all polling it | medium | medium — DB pressure under load | Cache snapshot with 1-second TTL initially; revisit at Checkpoint B if voice latency suffers. |

---

## 10. Updated effort estimate (whole plan)

Base plan §2 estimated 19–29 days total. With Stage 0 additions:

| Stage | Original | Updated | Reason |
|---|---|---|---|
| 0 | 4–6 days | **7–10 days** | + awareness backend + context-tracks + Claude-bridge wrapper + Hub chat surface |
| 1 | 5–7 days | **5–7 days** | unchanged (atlas-context-bridge is small) |
| 2 | 4–6 days | **4–6 days** | unchanged |
| 3 | 6–10 days | **6–10 days (v1)** + 3–5 days (v2 post-Checkpoint D) | v2 split out |
| **Total trio** | 19–29 days | **22–33 days** (excluding v2 + post-trio stages) |

Post-trio stages 4–6 not included in this estimate — they kick off based on Checkpoint D's gate decision.

---

## 11. Resumption protocol — plan mode entry

When the user enters plan mode for auto-execution, the next session does this:

1. Read this file first.
2. Read `triple-module-plan-2026-06-12.md` (the base plan).
3. Read `poc-seam-d/REVIEW.md` §1.5 (v1.2 gap context).
4. Confirm git status is clean.
5. Identify the current stage by checking which Stage 0 AC from §3.4 (base plan) + §2.3 (this doc) are still open.
6. Begin Stage 0 with the first un-checked AC.
7. After each Stage 0 sub-deliverable, commit with a conventional-commits prefix.
8. At Stage 0 end: write `docs/plans/checkpoints/CHECKPOINT-A.md` using the template in §7 above; user fills in §2/§3/§5 of the checkpoint.
9. Do NOT proceed to Stage 1 until Checkpoint A's gate is `gate_passed`.

The auto-execution discipline:
- Conventional commits.
- One AC at a time.
- Run `tsc -p tsconfig.app.json --noEmit` and `npm run build` after every frontend change.
- Run `./test_backend.sh` after every backend change touching SAG.
- Use SAG events to verify behavior, not assertions in code (per `project_architectural_methodology_roots.md`).

---

## 12. What is now complete vs what still needs the user's decision

### Complete (plan is whole):
- Name (Atlas) + lineage (Vox → Aria → Atlas)
- All four module scopes (node-studio, Aria-core, rag-graph-pipeline, agentic-studio)
- Stage 0 expanded scope (awareness + context-tracks + Claude-Code-as-peer)
- Build sequence (Canvas → Aria-core → rag → agentic)
- Checkpoint discipline (CHECKPOINT-<letter>.md template)
- Post-trio sequence (Stages 4–6 named)
- Risk register (R1–R12)
- Cross-project file ownership
- Effort estimate (22–33 days trio + post-trio)

### Still requires user decisions at decision points (not now):
- Each checkpoint's hedged-insight (only the user can surface this)
- Whether v2 LangGraph dialect for agentic-studio actually ships (depends on Checkpoint D)
- Whether NLKE merge actually happens (depends on Checkpoint C)
- Whether claude-bridge studio (Stage 5) is built (depends on Stage 0 fold-in adequacy)
- Whether to proceed past each checkpoint gate

### Out of scope of this plan (track elsewhere):
- voice-graph-rag scanner work for Cal.com / Plane / Outline / Umami (sessions in voice-graph-rag)
- The actual Excalidraw integration (post-trio + Stage 4)
- Productization, pricing, sales infrastructure
- Any work on legacy kg-factory frontend's GraphView.tsx beyond pattern-borrowing

---

*End of completion document. The triple-module plan is now whole. Atlas is the architecture; Aria is its voice; awareness is its self-knowledge; context-tracks are its mixer; SAG is its patch bay; the four modules are the first plugins. Plan mode opens at the next session for auto-execution of Stage 0.*
