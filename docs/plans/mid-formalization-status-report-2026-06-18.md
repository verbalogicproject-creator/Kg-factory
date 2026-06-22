# Mid-Formalization Status Report — 2026-06-18

> **Purpose.** Hand-off snapshot written immediately before context compaction so the fresh Claude session opening Session 1 (the methodology paper) has the full picture without having to reconstruct it. Read this top-to-bottom once; trust the citations; use the §6 hand-off + §7 verification to confirm the system is in the state described.
>
> **Scope.** What was done across the 2026-06-15 → 2026-06-18 window (with emphasis on 2026-06-17/18, the recognition session), the current state of every major surface, the work that remains under each cycle, and the explicit cold-start checklist for the fresh window.
>
> **Audience.** The fresh Claude session in this project. Not a public artifact. Citations are inline (`path:line`); no insider shorthand; no "as discussed earlier" — the report stands alone.

---

## 1 · Where we are in the arc

The architect (Eyal Nof) named today (2026-06-17, late evening) a paradigm-shifting recognition: SAG is not "an observability system that gained AI-collab features" — it was **AI-collab-native by construction from the start**, and the same protocol bidirectionally records observations *and* directs UI actions. That recognition triggered a **3-session formalization plan**:

| Session | Target output | Status |
|---|---|---|
| **1** — Methodology paper | `docs/methodology/sag-substrate-methodology.md` (~4-6k words) | **Plan locked, ready to execute in fresh context window.** |
| **2** — SAG core extraction | TBD (Session 2 plan body to be written in its own plan-mode session) | Queued — stub only in `~/.claude/plans/polymorphic-finding-hamming.md`. |
| **3** — Roadmap + rename | TBD | Queued — name resolution for "SAG" deferred to this session. |

**Plan file:** `~/.claude/plans/polymorphic-finding-hamming.md` (single file, three sections — parent Atlas plan + Cycle 5.5 plan + Session 1 plan). The two-section doc structure (PART 1 briefing-for-writer + PART 2 canonical-paper) is now a requirement for all three sessions and the connection docs that feed them. Precedent: `docs/methodology/hive-mind-as-meta-scope.md` (written 2026-06-17, retrofitted to two-section structure 2026-06-18).

**Pre-arc context.** The formalization sits on top of: (a) the comprehensive-error-cycle morning of 2026-06-16 that proved the substrate could diagnose itself (Loop 4 of the diagnostic-substrate thesis, `docs/architecture/sag-as-diagnostic-substrate.md` v2); (b) the `.agent.md` format spec from the afternoon of 2026-06-16; (c) Cycle 5.5 build (`.agent.md` format + parser + 4 templates + 5 library entries + 4 new SAG kinds with declared payload_schemas + AgentTemplateCanvas drill-down); (d) the SAG-dogfood-demo Python script that piloted the Hub via `meta.ui_directive` events on the evening of 2026-06-17, which is what triggered the recognition.

---

## 2 · What shipped this session (chronological)

### 2.1 · 2026-06-16 morning — Comprehensive error logging cycle

**What.** AtlasConsole gained: severity badges, per-severity counts, severity filter, breadcrumb display. New SAG event kind `meta.error_captured` (declared in `backend/sag.py:_BOOTSTRAP_CATALOG`). Three rounds of a React render loop in `modules/node-studio/src/canvas/viewport.ts` were debugged from stored stack traces + breadcrumbs alone, on Android, with no DevTools available.

**Why it matters for Session 1.** Closes "Loop 4" of the diagnostic-substrate thesis — the substrate can now diagnose its own React surface, not just its protocol layer. The render-loop forensics is the §4 Demonstration A evidence in the methodology paper.

**Files / commits:**
- `backend/sag.py` — `meta.error_captured` kind
- `hub/src/components/AtlasConsole.tsx` — severity badges + filter + breadcrumbs
- `modules/node-studio/src/canvas/viewport.ts` — three-layer render-loop fix (commit `74b910f` is layer 1; layers 2 + 3 are in subsequent commits on the same file)
- `docs/architecture/sag-as-diagnostic-substrate.md` v2 — Loop 4 + "no stack traces" limitation lifted
- `docs/plans/comprehensive-error-cycle-completion-2026-06-16.md` — full forensics

**Recent commits visible in `git log`:** `55c827e`, `b580d35`, `74b910f`, `a635576`, `a1e1e52`.

### 2.2 · 2026-06-16 afternoon — `.agent.md` format spec

**What.** Recursive-graph agent composition format. YAML frontmatter (Claude-Code-compatible + structured `graph:` block) + markdown body (the system prompt verbatim) + auto-rendered mermaid block at the bottom. OKF v0.1 compatible at Layer 1; structured-graph extension is Layer 2. 18 primitive node types across 5 categories (content / resource / boundary / process / tuning). Polymorphic `ref:` field accepts file paths, directory bundles, and `scheme://` URLs.

**Why it matters for Session 1.** §4 Demonstration B evidence: format-as-graph-as-file with declared schema.

**Files:**
- `docs/architecture/agent-md-format.md` — full spec with ai_card
- `docs/architecture/agent-md-format.schema.json` — JSON Schema 2020-12

### 2.3 · 2026-06-16/17 — Cycle 5.5 build (Steps 1 through 6)

**Step 1 — Format spec + JSON Schema.** See §2.2.

**Step 1.5 — OKF compat + CST YAML retrofit.** Aligned Layer 1 of the format with Google Cloud's Open Knowledge Format v0.1 (renamed `kind` field to `type` for OKF alignment). Switched the parser to CST mode via the `yaml` package's `parseDocument` — unmodified files now round-trip byte-perfect with preserved comments + key ordering.

**Step 2 — Parser + serializer.** TypeScript package at `modules/agentic-studio/src/agent-md/{parse,serialize,schema,types}.ts`. `Ajv2020` for runtime validation. CST-preserving round-trip (`preserveSource: true` mode uses `doc.toString()`; default rebuild path enforces declared field order). Smoke tests: 19/19 passing. TypeScript clean (`npx tsc -p tsconfig.app.json --noEmit` exits zero).

**Step 3 — Primitive library.** `modules/agentic-studio/library/` with 4 skills (`tdd-enforcer`, `cascade-plan`, `task-router`, `sonnet-delegate`) + 1 rag wrapper (`gemini-stack-collection`) + `manifest.json` index. Every file validates against the schema.

**Step 4 — Four day-one templates.** `modules/agentic-studio/templates/`:
- `sag-event-notifier.agent.md` (6 nodes, 5 edges, 0 refs) — Atlas-native trigger via `meta.error_captured`
- `code-implementer.agent.md` (6 nodes, 5 edges, 1 ref to TDD skill)
- `rag-backed-domain-expert.agent.md` (5 nodes, 4 edges, 1 ref to RAG)
- `multi-agent-coordinator.agent.md` (8 nodes, 7 edges, 3 skill refs)

All four parse + validate + round-trip.

**Step 5 — Backend: declared payload_schemas, enforced.** `backend/sag.py` gained `_fetch_schema_for_kind`, `_validate_payload`, `_record_validation_failure` (the last bypasses `record_event` to prevent recursion). Validation wired into `record_event` before the INSERT. 4 new `agentic_studio.*` kinds (`template_opened`, `subgraph_entered`, `subgraph_exited`, `template_exported`) registered with declared payload_schemas. Plus `meta.ui_directive` with `{action: required string, params: optional object}`. **This is the first studio with non-empty payload_schemas + enforcement** — malformed payloads return HTTP 400 + emit `sag.payload_validation_failed`. Legacy kinds with empty `{}` schemas remain permissive (backwards-compatible opt-in). `./test_backend.sh` green.

**Step 6 — AgentTemplateCanvas + drill-down.** `modules/agentic-studio/src/canvas/AgentTemplateCanvas.tsx` + `PrimitiveNode.tsx` (typed node renderer with categorical hue map: content=blues, resource=greens, boundary=ambers, process=violets, tuning=grays) + `template-layout.ts` (degree-sorted grid with hash jitter; honors `layout: manual` if all positions provided) + `TemplatePicker.tsx`. Mounted by `studio.tsx` via a mode toggle (workflow ↔ template). Drill-down via double-click on ref-bearing nodes; NavFrame[] stack; breadcrumb in chrome; depth >3 warning. SAG event emissions: `template_opened`, `subgraph_entered`, `subgraph_exited`.

**Step 7 — Export round-trip.** Pending. Plan: "Export" button in canvas chrome; calls `serialize.ts`; default target is the load path; user can choose another. Emits `agentic_studio.template_exported`. AC: load template → no edits → click export → diff is zero. Load template → rename one label → export → diff is exactly that change.

**Step 8 — CHECKPOINT-G doc.** Pending. Will follow the existing CHECKPOINT-A template.

### 2.4 · 2026-06-17 evening — Bidirectional SAG control plane

**The recognition trigger.** The architect said *"create a dogfood workflow that uses SAG to do the dogfooding."* Without realizing it was a load-bearing feature, the build added one new SAG kind (`meta.ui_directive`), one hub hook listening to the existing WebSocket, and a Python script. **The Hub piloted itself for 17 directives over ~48 seconds. No new infrastructure was required.**

**What shipped:**
- `hub/src/hooks/useUIDirectives.ts` — listens to `useSAGEvents`, converts new `meta.ui_directive` events into `window.dispatchEvent('sag:directive', detail)`. Initial pass marks all current events as seen so only *future* directives fire.
- `hub/src/components/NarrationBanner.tsx` — fixed-top banner listening for `action='narrate'` directives with auto-dismiss.
- `hub/src/App.tsx` — mounted `NarrationBanner` + called `useUIDirectives(allEvents)`.
- `modules/agentic-studio/src/studio.tsx` — directive handlers: `switch_mode`, `open_template`, `drill_in`, `drill_back`.
- `scripts/sag-dogfood-demo.py` — 17-step Python script; emits via `POST /api/sag/operation` with `target = {system: 'sag', kind: 'meta.ui_directive'}`; loads agent key from `backend/.sag-bootstrap-key`; `--interval` multiplier for speed; ~48s total runtime at default.

**Why it matters for Session 1.** §4 Demonstration C evidence — the substrate piloted itself. This is what made the architect name SAG as paradigmatic for AI↔human collaboration and trigger the 3-session formalization plan.

### 2.5 · 2026-06-17 late evening — 3-session plan locked

**Plan file:** `~/.claude/plans/polymorphic-finding-hamming.md` — added the `# SESSION 1 — Methodology Paper` section after the Cycle 5.5 plan. 12 sections (Abstract, the two pain points are one, the substrate, today's evidence, prior-build evidence, carrier/cargo methodology, methodological lineage, token-efficiency claim, AI-collab-native by construction, what this is not, verification path, open questions).

**Audience commitment locked:** write for (a) future-Eyal + (b) collaborators AS IF for (c) a hostile outside reader.

**4 new memory entries** (preparing for fresh window): `reference_session1_methodology_plan.md`, `project_sag_bidirectional_substrate.md`, `project_carrier_cargo_methodology.md`, `user_registry_less_composition.md`.

### 2.6 · 2026-06-18 — Hive-mind awareness + two-section doc pattern + spoke refresh

**Triggered by:** the architect surfaced two more artifacts requiring formal absorption — the hive-mind substrate at `/storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/` and its embedded `docs/research/ai-memory-context-architecture/` package — and named the two-section doc structure ("top section for you, context that you will need, bottom part the (a) and (b) as (c)").

**What shipped:**

**Connection doc.** `docs/methodology/hive-mind-as-meta-scope.md` (297 lines). Two-section structure: PART 1 briefing-for-writer + PART 2 canonical paper. Argument: the hive-mind does at multi-project scope what SAG does at single-project scope. Same primitive — declared structure, append-only event log, declared mutation gates — at two orders of magnitude wider scope. Third-order reproducibility evidence for Session 1. Includes punch-list analysis of the hive-mind's own `ai-memory-context-architecture` research package (14 docs, 5-layer model: episodes / crystallization / retrieval / temporal / maintenance) as fourth-order evidence.

**kg-factory hive-mind spoke refresh.** Flagged `has_the_context: true`.
- `kg-factory/.nps/state.yaml` — big banner at top, 3 new pinned_facts, new `formalization_cycle:` + `cycle_5_5_complete:` blocks, 5 new `built[]` items, 4 new `main_docs[]` entries
- `kg-factory/.nps/manifest.yaml` — 8 new offers (sag-substrate-methodology-articulation, hub-as-meta-scope-connection-doc, sag-bidirectional-control-plane-via-meta-ui-directive, agent-md-format-okf-compatible, agent-md-cst-yaml-roundtrip-parser, declared-payload-schema-validation-pattern, agentic-studio-template-canvas-with-drilldown, diagnostic-substrate-via-stack-traces-in-sag-events) + 5 new freeform_tags
- `kg-factory/.nps/comm.nps.md` — full `[ACTION:state-refresh]` entry with the 5 triggers explained
- `~/.nlke-hub/registry.json` — `knowledge-graph-factory.last_synced_at = 2026-06-17T16:03:03Z`
- Confirmed: `python -m mcps.hub.cli show knowledge-graph-factory` displays cleanly; `python -m mcps.hub.cli diff knowledge-graph-factory` shows `state.yaml: validates: PASS`.

**Two-section doc pattern formalized.**
- `~/.claude/plans/polymorphic-finding-hamming.md` § Session 1 plan — added "## Doc structure — two-section pattern" mandating PART 1 + PART 2 for all three Session docs.
- `~/.claude/projects/.../memory/feedback_two_section_doc_pattern.md` — new memory entry (the rule, the why, how to apply, verification criteria).
- `~/.claude/projects/.../memory/reference_hive_mind_connection_doc.md` — new memory entry (precedent location, substrate paths, single-architect caveat, pre-existing manifest validation gap).
- `~/.claude/projects/.../memory/reference_session1_methodology_plan.md` — updated to require two-section + cross-reference the precedent.
- `~/.claude/projects/.../memory/MEMORY.md` — 2 new index lines + 1 updated.

---

## 3 · Current state by surface

### 3.1 · Backend (`backend/`)

| Surface | State | Notes |
|---|---|---|
| FastAPI routes | All 22 of pre-existing `/api/sag/*` + `/api/atlas/*` + graph + RAG endpoints intact. | `./test_backend.sh` green. |
| SAG protocol (`backend/sag.py`) | Payload validation enforced (lines ~155–300). `_BOOTSTRAP_CATALOG` has `meta.ui_directive` + 4 new `agentic_studio.*` kinds with non-empty payload_schemas. | First studio with declared schemas + enforcement. |
| `/api/sag/operation` | Validates non-empty payload_schemas; returns HTTP 400 + emits `sag.payload_validation_failed` on malformed payloads. | Backwards-compatible: legacy `{}` kinds remain permissive. |
| `/api/agentic/templates` + `/api/agentic/templates/file` | New endpoints, path-traversal protected via `_safe_template_path()`. | Used by `AgentTemplateCanvas`. |
| Persistence | SQLite primary. Postgres + pgvector path scaffolded but not active. | `KG_PERSISTENCE_BACKEND=sqlite` is default. |
| Tests | `./test_backend.sh` 20/20 curl tests green. Pytest suite has 12 pre-existing failures (not introduced by this cycle — verified by `git stash` then re-run on stashed HEAD). | Not blockers for Session 1. |

### 3.2 · Frontend Hub (`hub/`)

| Surface | State | Notes |
|---|---|---|
| AtlasConsole | Severity badges + per-severity counts + filter + breadcrumbs. | Render-loop diagnostics fully functional. |
| NarrationBanner | New top-fixed banner for `meta.ui_directive` action='narrate'. | Auto-dismiss after `duration_ms`. |
| `useUIDirectives` hook | Listens to SAG events; dispatches `sag:directive` window CustomEvents. | Initial pass marks current events as seen — only *future* directives fire. |
| `App.tsx` | NarrationBanner mounted + `useUIDirectives(allEvents)` wired. | |
| TypeScript | `npx tsc -p tsconfig.app.json --noEmit` clean. | |
| Vite dev server | Runs on `:5273` (`:5173` is reserved for another personal-workstation app). Use `--strictPort`. | |

### 3.3 · `modules/agentic-studio/` — Cycle 5.5 surface

| Surface | State | Notes |
|---|---|---|
| `src/agent-md/{parse,serialize,schema,types}.ts` | Shipped. CST-preserving round-trip. Ajv2020 validation. 19/19 smoke tests passing. | |
| `templates/*.agent.md` (4 files) | All schema-valid + round-trip. | |
| `library/{skills,rag}/*.md` + `manifest.json` | 5 entries + index. All schema-valid. | |
| `src/canvas/AgentTemplateCanvas.tsx` + `PrimitiveNode.tsx` + `template-layout.ts` | Shipped. React Flow + categorical hues + drill-down + breadcrumb + animated edges (React Flow built-in). | |
| `src/file-picker/TemplatePicker.tsx` | Shipped. Mirrors `WorkflowPicker.tsx`. | |
| `src/studio.tsx` | ModeTabs (workflow ↔ template); NavFrame[] stack; directive handlers for switch_mode / open_template / drill_in / drill_back. | |
| `src/sag-adapter/manifest.ts` | 4 new kinds with declared payload_schemas. | TS side mirrors backend `_BOOTSTRAP_CATALOG`. |
| `src/api/templates.ts` | `listTemplates`, `readTemplateText`, `loadTemplate`, `resolveRefPath`. | |
| Export round-trip (Step 7) | **NOT shipped.** Plan exists; ACs defined. | Resume after Session 1. |
| CHECKPOINT-G doc (Step 8) | **NOT shipped.** | Resume after Session 1. |

### 3.4 · `docs/`

| Path | State |
|---|---|
| `docs/architecture/README.md` | Modified (links updated for new docs). |
| `docs/architecture/sag-as-diagnostic-substrate.md` | v2 — Loop 4 + lifted "no stack traces" limit. |
| `docs/architecture/agent-md-format.md` + `agent-md-format.schema.json` | New — format spec for `.agent.md`. |
| `docs/methodology/` | **NEW directory.** |
| `docs/methodology/hive-mind-as-meta-scope.md` | New — 297 lines, two-section structure. The precedent. |
| `docs/methodology/sag-substrate-methodology.md` | **Pending — Session 1 target.** Does not yet exist. |
| `docs/plans/comprehensive-error-cycle-completion-2026-06-16.md` | New — morning's render-loop forensics. |
| `docs/plans/recursive-graph-composition-formalization-2026-06-16.md` | New — Perplexity-bound formalization (related shape). |
| `docs/plans/mid-formalization-status-report-2026-06-18.md` | **This file.** |
| `docs/plans/checkpoints/CHECKPOINT-G.md` | **Pending — Cycle 5.5 Step 8 target.** |

### 3.5 · Memory (`~/.claude/projects/-data-data-com-termux-files-home-kg-factory/memory/`)

**32 memory files** currently. Index in `MEMORY.md`. New since 2026-06-17:
- `reference_session1_methodology_plan.md` — updated 2026-06-18 with two-section requirement
- `project_sag_bidirectional_substrate.md` — SAG's fifth role
- `project_carrier_cargo_methodology.md` — Football-AI ↔ kg-factory pattern
- `user_registry_less_composition.md` — Eyal's architectural fingerprint
- `feedback_two_section_doc_pattern.md` — the rule named 2026-06-17
- `reference_hive_mind_connection_doc.md` — connection doc location + substrate awareness + pre-existing manifest gap

### 3.6 · Hive-mind awareness (read-only)

**Substrate root:** `/storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/`

**Layers:**
- Hub-spoke (1:N local) — `mcps/hub/registry.py`, `state_io.py`, `nps_io.py`, `injection.py`
- Peer-hub federation (N:N) — `mcps/hub/peer_registry.py`, `peer_server.py` on `:8001`, Tailscale mesh between Android (`hive-mind-hub-android`) and laptop (`hive-mind-hub-laptop`)
- Library — `mcps/hub/catalog.py`, `extraction.py`, `library.py`

**Spokes registered:** 15 including `knowledge-graph-factory`. State of kg-factory spoke after 2026-06-18 refresh:
```
spoke_name:       knowledge-graph-factory
state_file:       /data/data/com.termux/files/home/kg-factory/.nps/state.yaml (validates: PASS)
nps_file:         /data/data/com.termux/files/home/kg-factory/.nps/comm.nps.md
manifest_file:    /data/data/com.termux/files/home/kg-factory/.nps/manifest.yaml
registered:       2026-06-05T02:45:18Z
last_synced:      2026-06-17T16:03:03Z
is_self_stub:     false
has_the_context:  true   (flag added 2026-06-18)
```

**Embedded research package** at `docs/research/ai-memory-context-architecture/` — 14 docs (00 overview, 01 vision, 02 architecture options, 03 Python packages, 04 Node packages, 05 data model, 06 temporal, 07 hybrid retrieval, 08 embedding schema, 09 ingestion/drift, 10 code examples, 11 phased roadmap, 12 default stack, 13 risks, 99 sources). Five-layer memory model (episodes / crystallization / retrieval / temporal / maintenance). Recommended stack: SQLite + sqlite-vec + FTS5 + sentence-transformers + Pydantic + APScheduler + NetworkX + bm25s + rapidfuzz. Local-first. **Design work only — not implemented anywhere.** Treated in the connection doc as fourth-order evidence (the same architectural fingerprint shows up when Eyal designs memory architecture too).

### 3.7 · Plan files (`~/.claude/plans/`)

| File | State |
|---|---|
| `polymorphic-finding-hamming.md` | The master plan. Contains parent Atlas plan + Cycle 5.5 + Session 1. Session 1 plan updated 2026-06-18 with two-section structure requirement. |

### 3.8 · Tasks (in-memory task list)

| ID | Status | Subject |
|---|---|---|
| 9, 10, 11, 12, 13, 14, 17 | completed | Cycle 5.5 Steps 1–6 + Step 1.5 |
| 4, 5 | completed | Stage 4 (rag-graph-pipeline) + Stage 5 (agentic-studio v2) |
| 18, 19, 20, 21 | completed | This session's hive-mind work (research read + spoke refresh + connection doc + research-package analysis) |
| 15 | pending | Cycle 5.5 Step 7 — export round-trip |
| 16 | pending | Cycle 5.5 Step 8 — CHECKPOINT-G |
| 1 | pending | CHECKPOINT-B E1 walk + reflection (user-side, pre-existing) |
| 2, 3, 6, 7, 8 | pending | Atlas Stages 2, 3, 6, 7 + gemma4-qat menu.sh integration |

---

## 4 · What still needs to be done

### 4.1 · Immediate (Session 1, fresh context window)

**Target:** `docs/methodology/sag-substrate-methodology.md` (~4-6k words). Two-section structure (PART 1 briefing-for-writer + PART 2 canonical paper). Precedent: `docs/methodology/hive-mind-as-meta-scope.md`.

**Cold-start sequence for the fresh session:**
1. Read `MEMORY.md` (auto-loaded — already in context on session start).
2. Read `reference_session1_methodology_plan.md`.
3. Read `~/.claude/plans/polymorphic-finding-hamming.md` § SESSION 1.
4. Read `docs/methodology/hive-mind-as-meta-scope.md` PART 1 + PART 2 to internalize the structure.
5. Read **this status report** for end-to-end picture.
6. Begin writing PART 1 of `docs/methodology/sag-substrate-methodology.md` per the plan's §1–§12 outline. PART 2 follows.

**Verification (Session 1 done when):**
- Doc exists at the target path, 4-6k words.
- Every claim cited at path:line, cited to a today-build artifact, or labeled hedge/conjecture.
- Abstract (≤300 words) stands alone.
- A skeptical outside reader of PART 2 can't find a load-bearing claim that's neither evidenced nor hedged.
- §3 names the single-architect caveat explicitly.
- New `MEMORY.md` entry recording the paper's location + thesis.

### 4.2 · Near (resume after Session 1 closes)

- **Cycle 5.5 Step 7** — export round-trip button. ACs in `~/.claude/plans/polymorphic-finding-hamming.md` § cycle 5.5.
- **Cycle 5.5 Step 8** — `docs/plans/checkpoints/CHECKPOINT-G.md`. Follows existing checkpoint template.

### 4.3 · Queued (own plan-mode sessions when invoked)

- **Session 2** — SAG core extraction. Stub in plan file. The two-section structure applies. Should reference the hive-mind connection doc's punch-list (§6 of `hive-mind-as-meta-scope.md`) when deciding scope — Layer 1 (episodes) + slim Layer 2 (declared payload schemas) are the minimum SAG Core; Layers 3–5 are post-Core.
- **Session 3** — Roadmap + rename. Name resolution for "SAG" happens here. Should reference what each of the three previous sessions surfaced.

### 4.4 · Backlog (Atlas Stages, separate cycles)

- **Stage 2** — node-studio v2 (port 17-node library from `~/atlas-gemini` + per-node 3-tier model selector + in-node chat)
- **Stage 3** — Voice layer (port ~127 voice commands + HSM + 7 game cartridges + computer-use vision loop + trainingLogger from `ARIA-Therapeutic`)
- **Stage 6** — Retire drifted aria-core copies (historical reference marking; verbalogix.com deployments stay live)
- **Stage 7** — Hub absorbs `atlas-gemini`'s OS-shell (InfiniteDock + System Opts + Acoustic Spatial presets)
- **Other** — `~/gemma4-qat` menu.sh integration for GGUF provider tier auto-discovery
- **Bare-string manifest validation** — `kg-factory/.nps/manifest.yaml` uses bare-string offers/needs/hooks (pre-existing). Hive-mind validator expects structured dicts. Convert in its own cycle; not introduced today.

---

## 5 · Risks / known issues / pre-existing gaps

1. **Single-architect caveat.** All three reproducibility demonstrations (kg-factory, Football-AI, hive-mind) are Eyal applying the same protocol at three scopes. Informative but NOT independent reproduction. The falsification test — someone else applying the protocol in their domain — is pending. Session 1 §3 must name this.

2. **Pytest suite 12 pre-existing failures.** Not introduced by this cycle (verified by `git stash` + re-run on stashed HEAD). Not blockers for Session 1 but should be triaged eventually.

3. **kg-factory manifest fails strict validation.** Bare-string offers/needs/hooks_used. Pre-existing (the 2026-06-05 manifest had the same shape). The hive-mind's `mcps/hub/manifest_io.py` validator (lines 88–172) expects structured Pydantic `OfferEntry` / `NeedEntry` / `HookEntry` dicts. Surfaces honestly in the connection doc and in `reference_hive_mind_connection_doc.md`. Not fixed today.

4. **AI-memory research package is design-work only.** 14 docs, ~14k lines, beautifully designed five-layer model — but not implemented anywhere on disk. Calling it "fourth-order evidence" means evidence of architectural-design consistency, not evidence of working implementation. Session 1 §6 of the connection doc makes this distinction explicit.

5. **`meta.ui_directive` is a powerful surface.** Same protocol observes AND directs. If a future attacker could write to the SAG events table without going through `/api/sag/operation`'s validation, they could pilot the UI. The mutation gate is the only thing between the events table and arbitrary UI control. Worth a security review when the substrate goes public.

6. **The `docs-query.py` skill mentioned in the skill list** at session start is for projects with a populated `docs-kg` collection. kg-factory does not currently have one wired up — the methodology paper will be read by humans first; KG-grounded retrieval over it is post-Session-2.

7. **Vite dev port collision.** `:5173` is reserved by another personal-workstation app on this device. Always start the Hub Vite with `--strictPort` on `:5273` to avoid silent fallback.

8. **Termux/Android constraints.** Backend may need `proot-distro` Ubuntu for `onnxruntime` / `tokenizers` wheels. GGUF runtime defaults to `~/llama.cpp/build/bin/llama-server`. Hive-mind's `mcps/hub/peer_server.py` runs under uvicorn-on-Termux (no Docker).

9. **Three live verbalogix.com deployments untouched.** football / aria / jewelry.verbalogix.com all running on their drifted aria-core copies. No migration in this cycle. Confidential disclosure per `project_verbalogix_live_deployments.md`.

10. **Backend was last started during the 2026-06-17 cycle.** Confirm it's still running before any test that hits the API (`pkill -f "python3 main.py"` if not; `nohup ./start-backend.sh &` to restart).

---

## 6 · Hand-off — what the fresh window must find on cold start

The compaction discards the running conversation. The fresh window inherits: this file, the plan file, all memory entries, the codebase state, the hive registry, the .nps/ artifacts. The hand-off is complete when the fresh window can answer YES to all of these without asking the user:

- [ ] Where is the plan for Session 1? → `~/.claude/plans/polymorphic-finding-hamming.md` § SESSION 1
- [ ] What target file will Session 1 produce? → `docs/methodology/sag-substrate-methodology.md`
- [ ] What structure must that doc have? → Two-section: PART 1 briefing-for-writer + PART 2 canonical paper. Precedent: `docs/methodology/hive-mind-as-meta-scope.md`.
- [ ] What is the audience commitment? → write for (a) future-Eyal + (b) collaborators AS IF for (c) hostile outside reader.
- [ ] What primary sources does PART 2 cite? → Listed in PART 1 of the connection doc + in `reference_session1_methodology_plan.md`.
- [ ] What memory entries does PART 2 weave? → Listed in PART 1 of the connection doc + `reference_session1_methodology_plan.md`.
- [ ] What is the single-architect caveat? → Named in PART 1 of the connection doc + this report §5.1. PART 2 of Session 1 must surface it explicitly in §3 of the paper.
- [ ] What is fourth-order evidence? → The hive-mind's `docs/research/ai-memory-context-architecture/` package; same fingerprint shows up in memory-architecture design. Caveat: design work only, not implementation.
- [ ] What does Session 1 explicitly defer? → The rename (Session 3), SAG-core packaging (Session 2), the roadmap (Session 3), Cycle 5.5 Steps 7+8 (resume after).
- [ ] When is Session 1 done? → See §4.1 of this report — 4-6k words, every claim cited or hedged, abstract stands alone, single-architect caveat named, new MEMORY entry recording paper location + thesis.

---

## 7 · Verification — confirming the system is in the state described

Run these checks at the start of the fresh window:

```bash
# 1. Connection doc exists and has the two-section banner
test -f /data/data/com.termux/files/home/kg-factory/docs/methodology/hive-mind-as-meta-scope.md && \
  grep -c "# ━━━" /data/data/com.termux/files/home/kg-factory/docs/methodology/hive-mind-as-meta-scope.md
# Expect: file exists; grep count ≥ 4 (two banner lines × two sections, opening/closing each)

# 2. Plan file has the two-section structure section
grep -A2 "## Doc structure — two-section pattern" /data/data/com.termux/files/home/.claude/plans/polymorphic-finding-hamming.md | head -5
# Expect: at least one match showing the lock language

# 3. kg-factory spoke registers as has_the_context: true
python -c "import yaml; d=yaml.safe_load(open('/data/data/com.termux/files/home/kg-factory/.nps/state.yaml')); print('has_the_context:', d.get('has_the_context'))"
# Expect: has_the_context: True

# 4. Hive-mind sees the spoke's last_synced as 2026-06-17
cd /storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system && \
  python -m mcps.hub.cli diff knowledge-graph-factory 2>&1 | grep -E "validates|last_synced"
# Expect: validates: PASS; last_synced: 2026-06-17T16:03:03Z

# 5. MEMORY.md has the new index lines
grep -E "two_section_doc_pattern|hive_mind_connection_doc" /data/data/com.termux/files/home/.claude/projects/-data-data-com-termux-files-home-kg-factory/memory/MEMORY.md
# Expect: two matching lines

# 6. The four templates parse + validate (smoke)
cd /data/data/com.termux/files/home/kg-factory/modules/agentic-studio && \
  ls templates/*.agent.md
# Expect: 4 files (sag-event-notifier, code-implementer, rag-backed-domain-expert, multi-agent-coordinator)

# 7. Backend is running (or note that it isn't)
curl -sS -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/api/sag/catalog
# Expect: 200 if backend running; connection refused otherwise (in which case `nohup ./start-backend.sh &` to restart)
```

If all seven checks pass (modulo #7 which only matters if the fresh window will hit the API), the hand-off is verified clean and the fresh window can begin Session 1.

---

## Closing

The substrate primitive is articulated through three orders of magnitude of scope (operation-level SAG inside one studio → project-level SAG inside kg-factory → multi-project-level hive-mind across 15 spokes), and a fourth as design work in the research package. The methodology paper Session 1 will write is the canonical articulation of why that primitive holds. The two-section doc structure is what protects the paper's standalone readability. The connection doc + this status report + the memory entries are what protect the fresh window's ability to write it honestly.

Ready for compaction.
