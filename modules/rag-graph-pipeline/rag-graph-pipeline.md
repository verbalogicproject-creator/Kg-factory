<!-- last-verified: 2026-06-16 -->
<!-- status: scaffold — sections fill in as code lands across Stage 4 commits -->

# rag-graph-pipeline/ — RAG / Graph-RAG Visualization Studio

## Manifest

| Field | Value |
|---|---|
| **Library** | `modules/rag-graph-pipeline/src/` |
| **Purpose** | Visualizes existing `rag-projects/proj_*/` bundles as graphs on a node-studio-style canvas. Read-only viz in Stage 4. |
| **Framework** | React 19 + TypeScript + @xyflow/react v12 |
| **Entry point** | `studio.tsx` (RagGraphPipelineStudio component) + `index.ts` barrel |
| **External runtime deps** | `@xyflow/react` (already in hub/package.json from Stage 0); no new deps for Stage 4 |
| **Hub consumption** | tsconfig path alias `@modules/rag-graph-pipeline` |
| **Stage 4 status** | Scaffold only — ctx docs + alias wiring committed. Backend endpoint + frontend follow. |
| **Aria-core touches** | minimal (per user direction) — uses SAG protocol directly, no aria-core handlers wired |

---

## File Tree (target)

```
modules/rag-graph-pipeline/
├── concept.md
├── start-here.md
├── rag-graph-pipeline.ctx
├── rag-graph-pipeline.md
└── src/
    ├── index.ts                # barrel
    ├── studio.tsx              # RagGraphPipelineStudio root
    ├── sag-adapter/
    │   ├── index.ts
    │   ├── types.ts            # SagClient interface (mirrors node-studio shape)
    │   ├── manifest.ts         # STUDIO_ID + RAG_GRAPH_PIPELINE_KINDS (5 kinds)
    │   ├── emitter.ts          # binds session_id once
    │   └── bootstrap.ts        # registerKinds + registerStudio idempotent
    ├── api/
    │   ├── index.ts
    │   └── rag-graph.ts        # listProjects + getProjectGraph wrappers
    ├── canvas/
    │   ├── GraphCanvas.tsx     # React Flow read-only viz
    │   ├── EntityNode.tsx      # custom node renderer
    │   ├── RelationEdge.tsx    # custom edge renderer
    │   └── layout.ts           # auto-layout (borrowed from node-studio/canvas/layout.ts)
    └── project-picker/
        └── ProjectPicker.tsx   # lists projects, on-select fires loadGraph
```

---

## Component Index

> Most sections below are placeholders — they fill in per follow-up commit. Anchors are stable so cross-references in `start-here.md` and `rag-graph-pipeline.ctx` resolve.

---

<a id="manifest"></a>
### sag-adapter/manifest.ts — `rag_graph_pipeline` namespace, 5 kinds

**(Build pending — Stage 4 commit 3.)**

5 SAG kinds covering the studio lifecycle:

- `rag_graph_pipeline.studio_ready` — payload: `{ canvas_id }`
- `rag_graph_pipeline.studio_shutdown` — payload: `{ reason? }`
- `rag_graph_pipeline.project_selected` — payload: `{ project_id, project_name }`
- `rag_graph_pipeline.graph_loaded` — payload: `{ project_id, run_id, entity_count, relation_count }`
- `rag_graph_pipeline.node_clicked` — payload: `{ entity_id, entity_name, entity_type }`

`STUDIO_ID = 'rag_graph_pipeline'`, `STUDIO_NAMESPACE = 'rag_graph_pipeline'`, `STUDIO_DISPLAY_NAME = 'RAG / Graph-RAG Pipeline'`.

---

<a id="sag-adapter"></a>
### sag-adapter/

**(Build pending.)** Mirrors `modules/node-studio/src/sag-adapter/` and `modules/aria-core/src/sag-adapter/` (Stage 0/1 patterns). `SagClient` interface, `Emitter` binds session_id, `bootstrapRagGraphPipeline` registers kinds + studio on first mount.

---

<a id="api"></a>
### api/rag-graph.ts

**(Build pending — Stage 4 commit 2.)**

Two HTTP wrappers:

- `listProjects() → Promise<{ projects: Array<{id, name, ...}> }>` — calls existing `GET /api/rag/projects`.
- `getProjectGraph(project_id) → Promise<{ nodes, edges, stats }>` — calls **new** `GET /api/rag/projects/{id}/graph`.

Graph payload shape (from backend):
```ts
type GraphNode = {
  id: string            // entity name (slugged if needed)
  label: string         // entity name as displayed
  type: string          // entity type ("Concept", "Person", "Tool", ...)
  confidence: number    // 0..1
  source_chunk_ids: string[]
  description: string
}

type GraphEdge = {
  id: string            // generated from source/target/type
  source: string        // GraphNode.id
  target: string        // GraphNode.id
  type: string          // relation type
  confidence: number    // 0..1
  description: string
}

type GraphStats = {
  entity_count: number
  relation_count: number
  provider: string      // 'gemini' | 'heuristic' | ...
  run_id: string
}
```

---

<a id="canvas"></a>
### canvas/

**(Build pending — Stage 4 commit 4.)**

- `GraphCanvas.tsx` — React Flow read-only canvas. `defaultEdgeOptions={ animated: false }`, `nodesDraggable={false}` for Stage 4 (Stage 5+ may flip this when editing arrives).
- `EntityNode.tsx` — type-driven color, confidence-driven opacity (`opacity = 0.4 + 0.6 * confidence`).
- `RelationEdge.tsx` — confidence-driven stroke width (`strokeWidth = 1 + 2 * confidence`).
- `layout.ts` — auto-layout helper. Stage 4 uses a simple force-directed initial placement; can be upgraded to dagre layered layout later if cluster sizes warrant it.

---

<a id="project-picker"></a>
### project-picker/ProjectPicker.tsx

**(Build pending — Stage 4 commit 5.)**

Dropdown / sidebar list of `rag-projects/proj_*` with: project name, template, source count, run count, last-run timestamp. Projects with no extraction.json are greyed out. On select: emits `rag_graph_pipeline.project_selected` and fires `getProjectGraph(id)`.

---

<a id="studio"></a>
### studio.tsx — RagGraphPipelineStudio root

**(Build pending — Stage 4 commit 5.)**

Top-level component. Props: `{ session_id, sagClient }`. On mount:

1. `await bootstrapRagGraphPipeline(sagClient)` (idempotent).
2. `await emitter.emit('rag_graph_pipeline.studio_ready', { canvas_id })`.
3. Render `<ProjectPicker>` + `<GraphCanvas>` (empty until project selected).
4. On project selection: emit `project_selected`, fetch + render graph, emit `graph_loaded` with counts.
5. On unmount: emit `studio_shutdown`.

Mirrors the pattern in `modules/node-studio/src/studio.tsx`.

---

## Backend addition

### `backend/rag_studio.py:project_graph(project_id) → dict`

**(Build pending — Stage 4 commit 2.)**

```python
def project_graph(project_id: str) -> dict:
    """
    Project a rag-project's latest KG extraction as graph nodes + edges.

    Reads the most recent proj_<id>/kg/run_<run_id>.extraction.json. Returns
    { nodes: [...], edges: [...], stats: {...} }.

    If no extraction exists, returns empty arrays + an explanatory stats.message.
    """
```

### `backend/main.py:GET /api/rag/projects/{project_id}/graph`

Thin wrapper over `rag_studio.project_graph`. 404 if project doesn't exist; 200 with empty graph if extraction missing.

---

## Stage 4 commit plan

Detailed AC table lands in `docs/plans/checkpoints/CHECKPOINT-E.md` at Stage 4 close.

1. **`chore(rag-graph-pipeline): scaffold module dir + ctx docs + Hub alias`** ← *current commit*
2. `feat(rag-graph-pipeline): backend project_graph helper + GET /api/rag/projects/{id}/graph`
3. `feat(rag-graph-pipeline): manifest + sag-adapter (5 kinds, bootstrap)`
4. `feat(rag-graph-pipeline): GraphCanvas + EntityNode + RelationEdge + layout`
5. `feat(rag-graph-pipeline): ProjectPicker + RagGraphPipelineStudio root`
6. `feat(hub): mount rag-graph-pipeline via StudioPane`
7. `docs(checkpoint-e): Stage 4 AC table populated`

Each commit ends with `cd hub && npx tsc -p tsconfig.app.json --noEmit && npm run build` clean. Backend gate: `./test_backend.sh` green.

---

## Plan reference

- Strategic lock: `~/.claude/plans/polymorphic-finding-hamming.md` — Stage 4 line
- Tracker: `docs/plans/atlas-build-tracker.md` — Task #4
- Canvas pattern source: `modules/node-studio/src/canvas/`
- sag-adapter pattern source: `modules/node-studio/src/sag-adapter/` + `modules/aria-core/src/sag-adapter/`
