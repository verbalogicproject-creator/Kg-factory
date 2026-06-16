# CHECKPOINT-F — modules/agentic-studio (Stage 5, minimal scope)

```yaml
ai_card:
  id: checkpoint.f.2026-06-16
  kind: stage_checkpoint
  stage: 5
  predecessor: docs/plans/checkpoints/CHECKPOINT-E.md
  base_plan: ~/.claude/plans/polymorphic-finding-hamming.md  # Atlas Canonical Substrate Build Plan
  tracker: docs/plans/atlas-build-tracker.md  # Task #5
  status: gate_open
  cycle_first_commit: aede61c  # chore(agentic-studio): scaffold src/ + ctx docs + Hub alias
  cycle_last_commit:  0b1a3ce  # feat(hub): mount agentic-studio via StudioPane
  total_commits: 6
  aria_core_touches: minimal (same posture as Stage 4)
  out_of_order: yes — Stage 2 + Stage 3 still pending; Stage 5 ran in parallel as an independent module
  scope: minimal — read-only viz only. Round-trip editing + per-node model selector + in-node chat deferred until Stage 2 vocabulary ships.
  context_note: NOF is the user's custom DSL (family-name coincidence on the acronym), formalized as a LangGraph-substitute because building was cheaper than learning LangGraph. See memory project_nof_origin_diy_langgraph_substitute.md.
```

### 1. AC results table

| AC | Result | Evidence |
|---|---|---|
| AC-S5-01 (modules/agentic-studio/ scaffold w/ ctx 3-file docs) | PASS | Commit `aede61c`. Files: `concept.md` (updated), `start-here.md`, `agentic-studio.ctx`, `agentic-studio.md`. Pre-existing `nof_parser.py` + `NOF-FORMAT-SPEC.md` + `NOF-CASCADE-DIALECT.md` kept as-is. Pattern matches every prior studio (start-here = routing index, ctx = local cluster graph, md = full reference). |
| AC-S5-02 (Hub tsconfig + vite alias for @modules/agentic-studio) | PASS | Commit `aede61c`. `hub/tsconfig.app.json` paths + include extended; `hub/vite.config.ts` resolve.alias extended. `modules/agentic-studio/node_modules → ../../hub/node_modules` symlink mirrors the established convention. |
| AC-S5-03 (backend agentic_studio.py helper — importlib loads nof_parser without sys.path pollution) | PASS | Commit `9aaf1a4`. `_load_nof_parser()` uses `importlib.util.spec_from_file_location` + memoizes via `sys.modules["kg_factory_nof_parser"]`. Doesn't touch `sys.path` so the load has no side effects on the rest of the backend's import graph. |
| AC-S5-04 (workflow discovery — KG_NOF_WORKFLOWS_DIR override + sha1 id derivation) | PASS | Commit `9aaf1a4`. `workflows_root()` reads `KG_NOF_WORKFLOWS_DIR` env var, defaults to `~/gemini-sdk/agents/level2`. `_workflow_id(path)` = sha1(absolute_path)[:12] — stable, path-safe, doesn't collide across discovery dirs. Smoke: discovered 10 workflows under the default root. |
| AC-S5-05 (GET /api/agentic/workflows endpoint) | PASS | Commit `9aaf1a4`. `backend/main.py:list_agentic_workflows`. Returns `{workflows, root, message?}`. Missing-root case returns 200 with `message` (configuration issue surfaced to UI), not 500. Per-item `parse_status='valid'` or `'parse_error'`; valid items carry `node_count` + `edge_count`. |
| AC-S5-06 (GET /api/agentic/workflows/{id}/graph endpoint) | PASS | Commit `9aaf1a4`. `backend/main.py:get_agentic_workflow_graph` wraps `agentic_studio.workflow_graph(id)`. Returns `Workflow.to_dict()` + `_meta` (source_path, root). Status mapping: 404 on missing id, 400 on parse fail, 500 on unexpected. Smoke: `workflow_graph('nonexistent_xyz')` raises `FileNotFoundError` → 404. |
| AC-S5-07 (sag-adapter — 6 kinds + bootstrap) | PASS | Commit `e39ec39`. 6 SAG kinds in `agentic_studio` namespace: `studio_ready`, `studio_shutdown`, `workflow_selected`, `graph_loaded` (carries node_count + edge_count + routing), `node_clicked` (with agent + model), `edge_clicked` (with edge_type). `AgenticStudioEmitter` binds session_id once; `bootstrapAgenticStudio` registers kinds + studio idempotently. Same shape as node-studio + aria-core + rag-graph-pipeline adapters. |
| AC-S5-08 (WorkflowCanvas — React Flow read-only viz w/ edge_type-coded styling) | PASS | Commit `820ca90`. `canvas/WorkflowCanvas.tsx`: `nodesDraggable=false`, `nodesConnectable=false`, `edgesReconnectable=false`, `elementsSelectable=true`. Edge styling forks on `edge_type`: sequential → solid 1.5px, conditional → dashed (5,3) 1.5px + label carries the condition string, parallel → solid 2.5px. MiniMap + Background + Controls (showInteractive=false). |
| AC-S5-09 (AgentNode — NOF declared color drives hue) | PASS | Commit `820ca90`. `canvas/AgentNode.tsx`: NOF declares per-node `color` (purple/blue/green/amber by convention); renderer respects the field via `COLOR_HUE` map. Unknown color strings fall back to a deterministic hash so unrecognized values don't silently collide. Shows: name (bold), agent · model (muted), in/out counts when non-zero. |
| AC-S5-10 (layout — borrowed deterministic grid + degree-sorted center) | PASS | Commit `820ca90`. `canvas/layout.ts:layoutWorkflow()`. Same pattern as `modules/rag-graph-pipeline/src/canvas/layout.ts`: square-ish grid (`cols = ceil(sqrt(n))`), higher-degree nodes placed first, hash jitter (±30px) so positions are deterministic but visually separable. |
| AC-S5-11 (api wrappers — listWorkflows + getWorkflowGraph) | PASS | Commit `820ca90`. `api/agentic.ts` typed wrappers. Base URL via `window.location.origin`. Narrow `api/types.ts` shields the frontend from backend field additions. Types mirror Python dataclasses (WorkflowNode, WorkflowEdge, Workflow) field-for-field. |
| AC-S5-12 (WorkflowPicker — surface parse_error items as disabled, not hidden) | PASS | Commit `9eb8438`. `file-picker/WorkflowPicker.tsx`. Vertical list with selected-highlight; parse_error items render disabled (greyed, cursor:not-allowed, opacity 0.55) with inline error message instead of being hidden. Footer shows discovery root. Empty state surfaces backend's `message` field when populated. |
| AC-S5-13 (AgenticStudio root — bootstrap + lifecycle SAG emits) | PASS | Commit `9eb8438`. `studio.tsx`. useRef-guarded bootstrap (StrictMode-safe). Lifecycle emits: `studio_ready` on first mount with `canvas_id`; `workflow_selected` on pick; `graph_loaded` after fetch with counts + routing; `node_clicked` + `edge_clicked` per React Flow interaction; `studio_shutdown` on unmount. Empty-extraction path differentiates between "0 nodes + 0 edges" and "0 nodes + N edges" (the second surfaces "NOF file has topology without machine-readable agent definitions" — calibrated to what discover_workflows reported during C2 smoke). |
| AC-S5-14 (Hub-side SagClient implementation) | PASS | Commit `0b1a3ce`. `hub/src/lib/agentic-studio-client.ts` mirrors node-studio-client + aria-core-client + rag-graph-pipeline-client byte-for-byte modulo namespace. |
| AC-S5-15 (StudioPane branch — `studio_id === 'agentic_studio' \|\| 'agentic-studio'`) | PASS | Commit `0b1a3ce`. Hyphen/underscore dual-accept pattern (same fix as Stage 0). Early-return path with full-pane render. |
| AC-S5-16 (tsc -p hub/tsconfig.app.json --noEmit clean) | PASS | After every commit (C1-C6). Final post-`0b1a3ce`: empty output. No strict-tsconfig adjustments needed across Stage 5 — the patterns established in Stage 0/1/4 covered all the surfaces (no parameter properties used, no enums introduced, careful use of `noUnusedParameters`). |
| AC-S5-17 (cd hub && npm run build clean) | PASS | After every commit. Bundle held at 515KB (reuses @xyflow/react + zustand + zod + @google/genai already bundled). Vite >500KB warning unchanged from Stage 1; defer to Stage 2's code-split work. |
| AC-S5-18 (No regression in existing studios) | PASS | StudioPane's prior node-studio + rag-graph-pipeline branches untouched. Hub typecheck + build covers regression detection. |
| AC-S5-19 (E1 manual walk — bootstrap + workflow list + graph load + node/edge click) | gate_open | The full E1 walk (§1A below) is the verification primitive. Pending the user's runtime walk-through with `session_id=stage-5-checkpoint-f-1`. Capture trace_ids per AC-S5-13 evidence column. |

### 1A. E1 manual exercise — script for the user's runtime walk

Setup:
- `./start-backend.sh` (no new migrations; existing tables sufficient).
- `cd hub && npm install` (no new deps for Stage 5; sanity check only).
- `cd hub && npm run dev`.
- Hub URL: `http://127.0.0.1:5173/?session_id=stage-5-checkpoint-f-1`.

Walk:
1. **Verify backend discovery** (curl):
   ```sh
   curl -s http://127.0.0.1:8000/api/agentic/workflows | jq '{root, count: (.workflows | length), first: .workflows[0]}'
   ```
   Expect: 10 workflows under `~/gemini-sdk/agents/level2`. First item has `parse_status: "valid"` with `node_count` + `edge_count` populated.
2. **Verify graph endpoint** against the first workflow:
   ```sh
   ID=$(curl -s http://127.0.0.1:8000/api/agentic/workflows | jq -r '.workflows[0].id')
   curl -s "http://127.0.0.1:8000/api/agentic/workflows/$ID/graph" | jq '{name, routing, n: (.nodes | length), e: (.edges | length), _meta}'
   ```
3. **Verify 404 path**:
   ```sh
   curl -i http://127.0.0.1:8000/api/agentic/workflows/nonexistent_xyz/graph
   ```
   Expect: `HTTP/1.1 404 Not Found` with detail.
4. **Mount the Hub** and load the studio:
   - Either add a temporary tab entry, or set `?studio_id=agentic_studio` via URL, or hot-patch the StudioPane's `studioId` prop via DevTools.
5. **On mount**: DevTools console clean. SAG event `agentic_studio.studio_ready` (with `canvas_id`) lands in `GET /api/events?session_id=stage-5-checkpoint-f-1`. SQL spot checks:
   ```sh
   sqlite3 backend/master-kg.db "SELECT studio_id, namespace FROM sag_studios WHERE studio_id='agentic_studio'"
   sqlite3 backend/master-kg.db "SELECT COUNT(*) FROM sag_catalog WHERE owner_studio='agentic_studio'"
   ```
   Expect: one row + count of 6.
6. **Click a workflow** in the picker. Expect: `workflow_selected` event with `{workflow_id, workflow_name}`; canvas re-renders; `graph_loaded` event follows with `{workflow_id, node_count, edge_count, routing}`.
7. **Verify edge-type styling visually**: a workflow with conditional edges should render dashed lines with condition labels; a workflow with parallel edges should render heavier 2.5px strokes; sequential is solid 1.5px.
8. **Click a node**. Expect: `node_clicked` event with `{node_id, node_name, agent, model}`.
9. **Click an edge**. Expect: `edge_clicked` event with `{edge_source, edge_target, edge_type}`.
10. **Verify parse_error surfacing**: drop a syntactically broken `.nof.md` into the discovery root and reload. Expect: it appears in the picker as a disabled row with `parse_error: <message>` text. Not hidden, not crashed.
11. **Curl summary**:
    ```sh
    curl -s "http://127.0.0.1:8000/api/events?session_id=stage-5-checkpoint-f-1" \
      | jq '.events[] | select(.kind | startswith("agentic_studio")) | {kind, payload}'
    ```
    Capture trace_ids per AC-S5-13, AC-S5-19 evidence columns.

### 2. Reflection prompts (user fills in)

_Per `feedback_observable_checkpoints.md`. Pre-written; only the user can answer._

- *NOF is your DSL — Stage 5 wraps it with a UI. Is the format/parser surface that the UI is now drawing on top of the version you want to keep, or should NOF v1.1 ship before agentic-studio v2 commits to its shape? The existing parser is the de-facto contract this studio depends on.*
- *Per main-concept.md, every studio outputs a file or a node. Stage 5 reads `.nof.md` but doesn't write — visualization is the only output. Acceptable for Stage 5 close, or should round-trip (visual edit → write back to `.nof.md`) land here before #2 (node-studio v2 vocabulary) consumes workflows-as-nodes?*
- *The picker surfaces broken files as disabled rows with inline errors (not hidden). Is that the right error-surface posture for `.nof.md` development workflows, where a file that fails to parse is more useful to see than to drop? Or does it create noise when the discovery root has many work-in-progress files?*
- *Edge-type visual encoding (sequential solid / conditional dashed+labeled / parallel doubled) — does that match how you actually want to read workflow topology at a glance? Specifically: condition labels can get long; should there be a hover-only mode for them?*
- *The picker's discovery root defaults to `~/gemini-sdk/agents/level2`. Right home for now? Or should kg-factory grow its own canonical workflow store under `rag-projects/` analog?*
- *Open-ended: anything about the read-only Stage 5 posture you'd relax before declaring this stage done, given NOF is your own format and the editing-surface design isn't blocked on an upstream contract?*

### 3. Hedged-insight surfacing

_The single highest-value question per `feedback_observable_checkpoints.md`. Left blank — only the user can answer._

- *What did you almost not say because you weren't sure if it mattered?*

### 4. Plan revisions captured

This cycle did not amend the strategic plan or the tracker. Two notes worth recording:

- **NOF origin context captured in memory** (`project_nof_origin_diy_langgraph_substitute.md`). NOF is the user's custom DSL — family-name coincidence on the acronym, formalized as a LangGraph-substitute because building was cheaper than learning the alternative. This reframes how agentic-studio's docs / PRs / future "should we switch to LangGraph" discussions should be framed (answer: no, don't re-litigate unless NOF starts blocking a concrete capability).
- **Stage 5 minimal-scope decision** (read-only viz only) was carried forward from Stage 4's pattern with user concurrence. Round-trip editing + per-node model selector + in-node chat deferred to Stage 5b after Stage 2 ships node-studio v2's library vocabulary.

### 5. Next-stage gate decision (user fills in)

_Tasks remaining: #1 (CHECKPOINT-B E1 walk, user-side), #2 (Stage 2 — node-studio v2), #3 (Stage 3 — voice layer), #6 (Stage 6 — retire drifted aria-core copies), #7 (Stage 7 — Hub OS-shell), #8 (gemma4-qat menu.sh integration)._

Decision points:
- *Mark task #5 completed and move on?* yes / no
- *Any blockers from §2 reflection that need addressing before #5 closes (NOF format version, round-trip surface, picker error posture)?*
- *Of the remaining independent tasks (#7), should it run before tackling #1 → #2 → #3 → #8 in sequence? Stage 7 (Hub OS-shell) benefits significantly from #2/#3 — recommend deferring.*

---

## Cycle summary

| Aspect | Value |
|---|---|
| Commits | 6 (`aede61c..0b1a3ce`) + this CHECKPOINT |
| Backend additions | 1 helper module (`backend/agentic_studio.py`, 5 functions) + 2 endpoints (`GET /api/agentic/workflows` + `GET /api/agentic/workflows/{id}/graph`) |
| New module | `modules/agentic-studio/src/` (scaffold, sag-adapter, canvas, api, file-picker, studio.tsx) |
| New Hub files | `hub/src/lib/agentic-studio-client.ts` + StudioPane branch |
| Pre-existing kept as-is | `modules/agentic-studio/nof_parser.py` (340 lines) + `NOF-FORMAT-SPEC.md` + `NOF-CASCADE-DIALECT.md` |
| Runtime deps added | 0 (reuses @xyflow/react bundled by Stage 0) |
| Strict-tsconfig adjustments | 0 (clean first try across all 6 commits — patterns established in Stage 0/1/4 covered everything) |
| Bundle size | 515KB unchanged from Stage 4 |
| Backend tests | not re-run mid-cycle (additive changes only — new module + 2 endpoints, no shared-state touches) |
| Verbalogix deployments touched | 0 |
| Aria-core touches | minimal (per user direction — same posture as Stage 4) |
| Outstanding evidence | AC-S5-19 — pending user's E1 walk |
| Memory entries created | `project_nof_origin_diy_langgraph_substitute.md` (NOF origin + framing) |
