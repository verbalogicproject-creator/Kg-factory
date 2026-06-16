<!-- last-verified: 2026-06-16 -->
<!-- status: scaffold — sections fill in as code lands across Stage 5 commits -->

# agentic-studio/ — NOF Workflow Visualization Studio (Minimal Stage 5)

## Manifest

| Field | Value |
|---|---|
| **Library** | `modules/agentic-studio/src/` (frontend) + `backend/agentic_studio.py` (backend helper) |
| **Purpose** | Visualizes existing `.nof.md` workflow definitions as node-edge graphs on a node-studio-style canvas. Read-only Stage 5; round-trip editing arrives once Stage 2 ships the per-node model selector. |
| **Framework** | React 19 + TypeScript + @xyflow/react v12 |
| **Entry point** | `studio.tsx` (AgenticStudio component) + `index.ts` barrel |
| **External runtime deps** | None new (reuses @xyflow/react bundled by Stage 0) |
| **Hub consumption** | tsconfig path alias `@modules/agentic-studio` |
| **Stage 5 status** | Scaffold only — ctx docs + alias wiring. Backend + frontend follow. |
| **Aria-core touches** | minimal — uses SAG protocol directly |

## File Tree (target)

```
modules/agentic-studio/
├── concept.md
├── start-here.md
├── agentic-studio.ctx
├── agentic-studio.md
├── NOF-FORMAT-SPEC.md          # pre-existing, kept
├── NOF-CASCADE-DIALECT.md      # pre-existing, kept
├── nof_parser.py               # pre-existing, kept (340 lines, NOFParser class)
└── src/
    ├── index.ts                # barrel
    ├── studio.tsx              # AgenticStudio root
    ├── sag-adapter/
    │   ├── index.ts
    │   ├── types.ts            # SagClient interface
    │   ├── manifest.ts         # STUDIO_ID + 6 kinds
    │   ├── emitter.ts          # binds session_id once
    │   └── bootstrap.ts        # registerKinds + registerStudio idempotent
    ├── api/
    │   ├── index.ts
    │   ├── types.ts            # WorkflowItem, WorkflowGraphPayload
    │   └── agentic.ts          # listWorkflows + getWorkflowGraph wrappers
    ├── canvas/
    │   ├── WorkflowCanvas.tsx  # React Flow read-only viz
    │   ├── AgentNode.tsx       # model-colored agent node renderer
    │   └── layout.ts           # grid layout (borrowed pattern)
    └── file-picker/
        └── WorkflowPicker.tsx  # lists discovered .nof.md, on-select fires loadGraph
```

## Backend additions

### `backend/agentic_studio.py` (new helper module)

Thin Python module wrapping the existing `modules/agentic-studio/nof_parser.py`:

```python
def discover_workflows() -> list[dict]:
    """List .nof.md files under KG_NOF_WORKFLOWS_DIR (default ~/gemini-sdk/agents/level2).
    Returns [{id, name, path, parse_status}, ...] where id is a path-safe hash."""

def workflow_graph(workflow_id: str) -> dict:
    """Parse the .nof.md file for workflow_id; return Workflow.to_dict()."""
```

### `backend/main.py` endpoints

- `GET /api/agentic/workflows` — calls `discover_workflows()`, returns `{workflows: [...]}`.
- `GET /api/agentic/workflows/{workflow_id}/graph` — calls `workflow_graph(workflow_id)`, returns the parsed Workflow as JSON.

## Component Index

> Placeholders — fill in per follow-up commit. Anchors are stable so cross-references in `start-here.md` and `agentic-studio.ctx` resolve.

---

<a id="nof-parser"></a>
### nof_parser.py (pre-existing — kept as-is)

**(Already shipped.)** 340 lines. Exports `WorkflowNode`, `WorkflowEdge`, `Workflow`, `ValidationResult`, `NOFParser`. NOFParser methods: `parse(content)`, `parse_file(path)`, `validate(wf)`, `to_nof(wf)` — full round-trip. Workflow has `to_dict()` + `from_dict()` for JSON serialization.

**Connects to:** standalone; backend's `agentic_studio.py` (new in Stage 5) imports it.

---

<a id="nof-format-spec"></a>
### NOF-FORMAT-SPEC.md (pre-existing — kept as-is)

Format documentation; not loaded by code.

---

<a id="nof-cascade-dialect"></a>
### NOF-CASCADE-DIALECT.md (pre-existing — kept as-is)

Dialect notes; not loaded by code.

---

<a id="manifest"></a>
### sag-adapter/manifest.ts — `agentic_studio` namespace, 6 kinds

**(Build pending — Stage 5 commit 3.)**

6 SAG kinds:

- `agentic_studio.studio_ready` — payload: `{ canvas_id }`
- `agentic_studio.studio_shutdown` — payload: `{ reason? }`
- `agentic_studio.workflow_selected` — payload: `{ workflow_id, workflow_name }`
- `agentic_studio.graph_loaded` — payload: `{ workflow_id, node_count, edge_count, routing }`
- `agentic_studio.node_clicked` — payload: `{ node_id, node_name, agent, model }`
- `agentic_studio.edge_clicked` — payload: `{ edge_id, source, target, edge_type }`

`STUDIO_ID = 'agentic_studio'`, `STUDIO_NAMESPACE = 'agentic_studio'`, `STUDIO_DISPLAY_NAME = 'Agentic Studio'`.

---

<a id="sag-adapter"></a>
### sag-adapter/

**(Build pending.)** Mirrors `node-studio` / `aria-core` / `rag-graph-pipeline` sag-adapters.

---

<a id="api"></a>
### api/agentic.ts

**(Build pending — Stage 5 commit 2.)**

Two HTTP wrappers:

- `listWorkflows()` → `{ workflows: WorkflowItem[] }`
- `getWorkflowGraph(workflow_id)` → `WorkflowGraphPayload`

`WorkflowGraphPayload` shape mirrors `Workflow.to_dict()`:

```ts
type WorkflowGraphPayload = {
  id: string
  name: string
  description: string
  version: string
  routing: 'sequential' | 'hierarchical' | 'dynamic'
  nodes: Array<{
    id: string
    name: string
    agent: string
    model: string
    inputs: string[]
    outputs: string[]
    prompt_template: string
    color: string
    config: Record<string, unknown>
  }>
  edges: Array<{
    source: string
    target: string
    condition: string
    edge_type: 'sequential' | 'conditional' | 'parallel'
  }>
  state_schema: Record<string, unknown>
  metadata: Record<string, unknown>
}
```

---

<a id="canvas"></a>
### canvas/

**(Build pending — Stage 5 commit 4.)**

- `WorkflowCanvas.tsx` — React Flow read-only canvas. Same posture as Stage 4's GraphCanvas: `nodesDraggable=false`, `elementsSelectable=true`.
- `AgentNode.tsx` — color from the node's `color` field (purple/blue/green/amber — already declared by NOF's per-model convention). Shows: name (bold), agent, model.
- `layout.ts` — grid layout borrowed from `modules/rag-graph-pipeline/src/canvas/layout.ts`. Same deterministic grid + degree-sorted center placement + hash jitter.

Edges styled by `edge_type`:
- `sequential` → solid 1.5px
- `conditional` → dashed 1.5px (5,3 dash array) — also shows condition string as edge label
- `parallel` → solid 2.5px (visually heavier to convey concurrency)

---

<a id="file-picker"></a>
### file-picker/WorkflowPicker.tsx

**(Build pending — Stage 5 commit 5.)**

Vertical list of discovered `.nof.md` files. Per item: name, parse_status (valid / parse_error), node_count + edge_count if parsable. Mirrors `rag-graph-pipeline/src/project-picker/ProjectPicker.tsx`.

---

<a id="studio"></a>
### studio.tsx — AgenticStudio root

**(Build pending — Stage 5 commit 5.)**

Top-level component. Props: `{ session_id, sagClient }`. On mount: bootstrap → emit `studio_ready` → fetch workflow list. On workflow selection: emit `workflow_selected` → fetch graph → emit `graph_loaded`. On node/edge click: emit corresponding event. On unmount: emit `studio_shutdown`.

Mirrors `modules/rag-graph-pipeline/src/studio.tsx`.

---

## Stage 5 commit plan

Detailed AC table lands in `docs/plans/checkpoints/CHECKPOINT-F.md`.

1. **`chore(agentic-studio): scaffold src/ + ctx docs + Hub alias`** ← *current commit*
2. `feat(agentic-studio): backend agentic_studio.py + /api/agentic/workflows + /{id}/graph`
3. `feat(agentic-studio): manifest + sag-adapter (6 kinds, bootstrap)`
4. `feat(agentic-studio): WorkflowCanvas + AgentNode + layout + api wrappers`
5. `feat(agentic-studio): WorkflowPicker + AgenticStudio root`
6. `feat(hub): mount agentic-studio via StudioPane`
7. `docs(checkpoint-f): Stage 5 AC table populated`

Each commit ends with hub typecheck + build clean.

## Plan reference

- Strategic lock: `~/.claude/plans/polymorphic-finding-hamming.md` — Stage 5
- Tracker: `docs/plans/atlas-build-tracker.md` — Task #5
- Pattern source: `modules/rag-graph-pipeline/` (Stage 4 — same read-only viz posture)
- NOF source: `modules/agentic-studio/nof_parser.py` (kept as-is)
