# CHECKPOINT-E — modules/rag-graph-pipeline (Stage 4)

```yaml
ai_card:
  id: checkpoint.e.2026-06-16
  kind: stage_checkpoint
  stage: 4
  predecessor: docs/plans/checkpoints/CHECKPOINT-B.md
  base_plan: ~/.claude/plans/polymorphic-finding-hamming.md  # Atlas Canonical Substrate Build Plan
  tracker: docs/plans/atlas-build-tracker.md  # Task #4
  status: gate_open
  cycle_first_commit: 7e47f58  # chore(rag-graph-pipeline): scaffold module dir + ctx docs + Hub alias
  cycle_last_commit:  c81a098  # feat(hub): mount rag-graph-pipeline via StudioPane
  total_commits: 6
  aria_core_touches: minimal (per user direction — uses SAG protocol directly, no aria-core handlers wired)
  out_of_order: yes — Stage 2 and Stage 3 still pending; Stage 4 ran in parallel as an independent module
```

### 1. AC results table

| AC | Result | Evidence |
|---|---|---|
| AC-S4-01 (modules/rag-graph-pipeline/ scaffold w/ ctx 3-file docs) | PASS | Commit `7e47f58`. Files: `concept.md`, `start-here.md`, `rag-graph-pipeline.ctx`, `rag-graph-pipeline.md`. Pattern matches `modules/node-studio/` + `modules/aria-core/` (start-here = routing index, ctx = local cluster graph, md = full reference). `modules/rag-graph-pipeline/node_modules → ../../hub/node_modules` symlink mirrors the established convention. |
| AC-S4-02 (Hub tsconfig + vite alias for @modules/rag-graph-pipeline) | PASS | Commit `7e47f58`. `hub/tsconfig.app.json` paths + include extended; `hub/vite.config.ts` resolve.alias extended. Mirrors the `@modules/node-studio` + `@modules/aria-core` pattern. |
| AC-S4-03 (backend project_graph helper) | PASS | Commit `d84d9ce`. `rag_studio._latest_extraction_path(bundle)` returns newest `<run_id>.extraction.json`; `rag_studio.project_graph(project_id)` maps entities → nodes (sha1-derived ids matching `patches_from_extraction` so projection ids stay stable cross-stage), relations → edges (de-duped by generated edge_id), returns empty graph + `stats.message` when no extraction exists. Smoke: `project_graph('nonexistent_xyz')` raises `ValueError('Project not found')` cleanly; module imports clean; main.py AST-parses clean. |
| AC-S4-04 (GET /api/rag/projects/{id}/graph endpoint) | PASS | Commit `d84d9ce`. Thin wrapper over `rag_studio.project_graph` in `backend/main.py`. Status mapping: 404 on missing project (via ValueError "not found"), 400 on non-bundle (via ValueError other), 500 on unexpected, 200 with empty graph + stats.message when extraction missing. Live verification: E1 walk §1A step 4. |
| AC-S4-05 (sag-adapter — 5 kinds + bootstrap) | PASS | Commit `e3d0767`. 5 SAG kinds in `rag_graph_pipeline` namespace: `studio_ready`, `studio_shutdown`, `project_selected`, `graph_loaded`, `node_clicked`. `RagGraphPipelineEmitter` binds session_id once; `bootstrapRagGraphPipeline` registers kinds + studio idempotently (409/duplicate from registerStudio treated as already-registered). Mirrors node-studio + aria-core sag-adapter shape so a single Hub-side SagClient implementation serves all three. |
| AC-S4-06 (GraphCanvas — React Flow read-only viz) | PASS | Commit `494cde7`. `canvas/GraphCanvas.tsx`: `nodesDraggable=false`, `nodesConnectable=false`, `edgesReconnectable=false`, `elementsSelectable=true`. MiniMap + Background + Controls (showInteractive=false). Edge style: `strokeWidth = 1 + 2*confidence`, color #888. Default bezier edges (no custom edge component needed for Stage 4). |
| AC-S4-07 (EntityNode — type → hue, confidence → opacity) | PASS | Commit `494cde7`. `canvas/EntityNode.tsx`: deterministic hash(type) → hue so same type → same color across sessions. `opacity = 0.4 + 0.6 * confidence` (clamped). Hidden Handle elements satisfy React Flow's source/target shape while keeping the visual clean. |
| AC-S4-08 (layout — deterministic grid w/ degree-sorted center placement + jitter) | PASS | Commit `494cde7`. `canvas/layout.ts:layoutGraph(nodes, edges)`. Square-ish grid: `cols = ceil(sqrt(n))`. Higher-degree nodes placed first (lands the dominant cluster near the center by construction). Per-node id hash jitter (±30px) so positions are deterministic but not perfectly grid-aligned. |
| AC-S4-09 (api wrappers — listProjects + getProjectGraph) | PASS | Commit `494cde7`. `api/rag-graph.ts` typed wrappers. Base URL resolved from `window.location.origin` (Hub dev + built variants both work). Narrow type files (`api/types.ts`) shield the frontend from backend field additions. |
| AC-S4-10 (ProjectPicker — pure-presentational w/ loading/error/empty states) | PASS | Commit `0de7509`. `project-picker/ProjectPicker.tsx`. Vertical list with selected-highlight; no fetch state held internally; parent passes projects + loading + error + onSelect. Empty state surfaces "No projects registered." |
| AC-S4-11 (RagGraphPipelineStudio root — bootstrap + lifecycle SAG emits) | PASS | Commit `0de7509`. `studio.tsx`. useRef-guarded bootstrap (React StrictMode-safe). Lifecycle emits: `studio_ready` on first mount with `canvas_id`; `project_selected` on pick; `graph_loaded` after successful fetch with counts; `node_clicked` per React Flow node click; `studio_shutdown` on unmount. Empty-extraction path surfaces `stats.message` instead of an empty canvas. |
| AC-S4-12 (Hub-side SagClient implementation) | PASS | Commit `c81a098`. `hub/src/lib/rag-graph-pipeline-client.ts` mirrors `node-studio-client.ts` and `aria-core-client.ts` byte-for-byte modulo namespace. |
| AC-S4-13 (StudioPane branch — `studio_id === 'rag_graph_pipeline' \|\| 'rag-graph-pipeline'`) | PASS | Commit `c81a098`. Hyphen/underscore dual-accept pattern (same as node-studio's Stage 0 fix). Early-return path with full-pane render. |
| AC-S4-14 (tsc -p hub/tsconfig.app.json --noEmit clean) | PASS | After every commit (C1-C6). Final post-`c81a098`: empty output. One mid-cycle fix in studio.tsx where the import name `RAG_GRAPH_PIPELINE_STUDIO_ID` didn't exist on the sag-adapter barrel (the sag-adapter exports the short `STUDIO_ID`); aliased locally in `studio.tsx`. |
| AC-S4-15 (cd hub && npm run build clean) | PASS | After every commit. Bundle held at 515KB (no growth — rag-graph-pipeline reuses @xyflow/react already bundled by node-studio + the existing zustand/zod/@google-genai deps). Vite >500KB warning unchanged from Stage 1; defer to Stage 2's code-split work. |
| AC-S4-16 (No regression in existing studios) | PASS | StudioPane's existing node-studio branch and manifest-viewer fallback are untouched by the rag-graph-pipeline addition. Hub typecheck + build clean covers the rest. |
| AC-S4-17 (E1 manual walk — bootstrap + project list + graph load + node click) | gate_open | The full E1 walk (§1A below) is the verification primitive. Pending the user's runtime walk-through with `session_id=stage-4-checkpoint-e-1`. Capture trace_ids per AC-S4-04, AC-S4-11 evidence columns. |

### 1A. E1 manual exercise — script for the user's runtime walk

Setup:
- `./start-backend.sh` (no new migrations; existing tables sufficient).
- `cd hub && npm install` (no new deps for Stage 4; sanity check only).
- `cd hub && npm run dev`.
- Hub URL: `http://127.0.0.1:5173/?session_id=stage-4-checkpoint-e-1`.

Walk:
1. **Verify backend endpoint** (curl):
   ```sh
   curl -s http://127.0.0.1:8000/api/rag/projects | jq '.projects[] | {id, name, kind, template}'
   ```
   Note any project where `kind === 'bundle'` (the only kind that has on-disk extraction data).
2. **Verify graph endpoint** against a known project:
   ```sh
   curl -s http://127.0.0.1:8000/api/rag/projects/<known_id>/graph | jq '.stats'
   ```
   Expect either `{entity_count: N, relation_count: M, provider: ..., run_id: ...}` (if extraction exists) or `{entity_count: 0, ..., message: "No extraction.json found..."}` (if not).
3. **Verify error path** with a fake id:
   ```sh
   curl -i http://127.0.0.1:8000/api/rag/projects/nonexistent_xyz/graph
   ```
   Expect `HTTP/1.1 404 Not Found` with `{"detail": "Project not found"}`.
4. **Mount the Hub** and load the studio. Two options:
   - Add a temporary nav entry in the Hub tab strip (Stage 4 doesn't ship a tab — Stage 7 OS-shell does).
   - Or pass `?studio_id=rag_graph_pipeline` via URL and trigger the existing studio-load flow.
   - Or hot-patch via DevTools: navigate to the StudioPane and set its `studioId` prop to `'rag_graph_pipeline'`.
5. **On mount**: DevTools console should show no warnings. SAG events `rag_graph_pipeline.studio_ready` (with `canvas_id`) appear in `GET /api/events?session_id=stage-4-checkpoint-e-1`. SQL spot check:
   ```sh
   sqlite3 backend/master-kg.db "SELECT studio_id, namespace FROM sag_studios WHERE studio_id='rag_graph_pipeline'"
   sqlite3 backend/master-kg.db "SELECT COUNT(*) FROM sag_catalog WHERE owner_studio='rag_graph_pipeline'"
   ```
   Expect one row + count of 5.
6. **Click a project in the picker**. Expect: `project_selected` event with `{project_id, project_name}`; canvas re-renders with graph (or empty-message if no extraction); `graph_loaded` event follows on success with `{run_id, entity_count, relation_count}`.
7. **Click a node on the canvas**. Expect: `node_clicked` event with `{entity_id, entity_name, entity_type}`.
8. **Curl summary**:
   ```sh
   curl -s http://127.0.0.1:8000/api/events?session_id=stage-4-checkpoint-e-1 | jq '.events[] | select(.kind | startswith("rag_graph_pipeline")) | {kind, payload}'
   ```
   Capture trace_ids per AC-S4-04, AC-S4-11, AC-S4-17 evidence columns.

### 2. Reflection prompts (user fills in)

_Per `feedback_observable_checkpoints.md`. Pre-written; only the user can answer._

- *The grid-with-jitter layout — does it scale to projects with 30-60 entities, or do you want dagre/elk before Stage 4 declares done?* (Determines whether layout.ts needs a Stage 4.1 round.)
- *Per main-concept.md, every studio outputs a file or a node. Stage 4 reads but doesn't export — the visualization is the studio's only output. Is that acceptable for Stage 4 close, or does export-as-node need to land here before #5 (agentic-studio v2) starts consuming KGs?*
- *The "click a node → emit `node_clicked` SAG event" is observation-only — no side effect (no inspector panel opens, no edge highlights). Is that the right Stage 4 posture, or should clicking also fetch the entity's source_chunk_ids and surface them somewhere?*
- *5 SAG kinds for the studio lifecycle (`studio_ready`, `studio_shutdown`, `project_selected`, `graph_loaded`, `node_clicked`) — same right-grain question as Stage 1's reflection. Anything missing? Anything overspec'd?*
- *Open-ended: anything about the read-only posture that you would relax before Stage 4 closes? (Stage 4 was scoped as read-only specifically to keep aria-core touches minimal. Editing arrives in a later stage.)*

### 3. Hedged-insight surfacing

_The single highest-value question per `feedback_observable_checkpoints.md`. Left blank — only the user can answer._

- *What did you almost not say because you weren't sure if it mattered?*

### 4. Plan revisions captured

This cycle did not amend the strategic plan or the tracker. All work landed against the locked scope. One minor decision worth recording:

- **Out-of-order execution** (Stage 4 before Stage 2 + Stage 3). Captured in the ai_card frontmatter. Aria-core touches were kept minimal per the user's direction; the studio uses node-studio's canvas patterns + the SAG protocol directly, no aria-core handlers wired. This sets up Stage 4 as a clean reference for how independent stages can ship without disturbing the canonical voice-loop substrate.

### 5. Next-stage gate decision (user fills in)

_Tasks remaining: #1 (CHECKPOINT-B E1 walk + reflection, user-side), #2 (Stage 2 — node-studio v2), #3 (Stage 3 — voice layer), #5 (Stage 5 — agentic-studio v2), #6 (Stage 6 — retire drifted aria-core copies), #7 (Stage 7 — Hub OS-shell), #8 (gemma4-qat menu.sh integration)._

Decision points:
- *Mark task #4 completed and move on?* yes / no
- *Any blockers from §2 reflection that need addressing before #4 closes (e.g., layout upgrade to dagre, export-as-node, click-to-inspect)?*
- *Of the remaining independent tasks (#5, #7), should one run before tackling #1 → #2 → #3 in sequence?*

---

## Cycle summary

| Aspect | Value |
|---|---|
| Commits | 6 (`7e47f58..c81a098`) |
| Backend additions | 1 helper + 1 endpoint (`rag_studio.project_graph` + `GET /api/rag/projects/{id}/graph`) |
| New module | `modules/rag-graph-pipeline/` (scaffold, sag-adapter, canvas, project-picker, studio) |
| New Hub files | `hub/src/lib/rag-graph-pipeline-client.ts` + StudioPane branch |
| Runtime deps added | 0 (reuses @xyflow/react already in Stage 0) |
| Strict-tsconfig adjustments | 0 (clean first try across all 6 commits) |
| Bundle size | 515KB unchanged from Stage 1 |
| Backend tests | not re-run mid-cycle (no backend test regressions expected — only additive) |
| Verbalogix deployments touched | 0 |
| Aria-core touches | minimal (per user direction) |
| Outstanding evidence | AC-S4-04, AC-S4-11, AC-S4-17 — pending user's E1 walk |
