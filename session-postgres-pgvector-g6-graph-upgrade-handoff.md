# Postgres + pgvector + G6 Graph Upgrade Handoff Draft

## Goal

Move KG Factory from **SQLite + React Flow graph viewer + hybrid RAG** to **Postgres/pgvector graph substrate + semantic Graph-RAG + G6 2D visual graph workbench**.

This is one integrated upgrade cycle, not three unrelated projects. The backend persistence/RAG contract and frontend visual graph should evolve together so the UI renders graph intelligence returned by the backend rather than computing it ad hoc in the browser.

## Current System Baseline

- Backend entrypoint: `backend/main.py`
- Current persistence: SQLite through `backend/database.py`
- Current graph/RAG intelligence: `backend/kg_intelligence.py`
- Current RAG project lifecycle: `backend/rag_studio.py`
- Current embedder router: `backend/provider_router.py`
- Current frontend graph renderer: `frontend/knowledge-graph-factory/components/GraphView.tsx` using React Flow
- Frontend shell/state owner: `frontend/knowledge-graph-factory/components/Layout.tsx`
- Frontend API client/types: `frontend/knowledge-graph-factory/services/apiClient.ts`, `frontend/knowledge-graph-factory/types.ts`
- Architecture docs: `docs/architecture/`
- NPS state/manifest: `.nps/`

Current RAG is already graph-aware, but it is still transitional:

- Embeddings are routed through `provider_router.py`.
- Retrieval combines semantic scoring, lexical scoring, and one-hop graph expansion.
- Persistence is SQLite.
- `coverage.target_backend` already points toward `pgvector`.

## Default Product Decisions

Use these defaults unless the user explicitly changes direction:

- Migration style: **dual-read transition**. Keep SQLite available while Postgres is introduced.
- Visual upgrade: **G6 2D read-only exploration first**. Editing remains proposal-gated through inspector/actions.
- Renderer transition: keep React Flow as fallback/legacy until G6 is stable.
- Retrieval storage: store embeddings for **nodes, edges, sources, chunks, and AI-card architecture docs**.
- First graph overlays: **RAG query paths, communities/clusters, and graph gaps/health**.
- Backend graph analytics: use **NetworkX** for analytics/layout hints, not as persistence.
- Avoid Neo4j/neovis in this cycle unless the storage target changes.
- Do not directly integrate nano-graphrag in v1. Use it as a reference for Graph-RAG patterns and ingestion design.

## Why This Stack

### Postgres + pgvector

Postgres becomes the durable graph and RAG substrate. pgvector gives real vector indexing and semantic search while keeping relational graph structures, audit trails, proposal review, sessions, workflows, and import provenance in one database.

This is better than continuing to stretch SQLite because:

- embeddings, chunks, proposals, sessions, and graph entities need normalized durable storage;
- semantic search needs indexed vector operations;
- future codebase documentation needs many typed entity/edge/document records;
- migration can preserve stable frontend API contracts while backend implementation changes.

### G6 2D

G6 is a better fit than React Flow for semantic graph exploration:

- graph-native layouts and interactions;
- communities, combos, clusters, minimap, viewport controls;
- large graph exploration patterns;
- visual styles driven by centrality, type, health, or RAG state.

React Flow should remain only as fallback or for future workflow-style editors. It is not the ideal primary renderer for graph intelligence.

### NetworkX

NetworkX should power backend graph analytics:

- connected components;
- centrality;
- shortest paths;
- communities or component summaries;
- orphan/thin-context detection;
- layout hints if useful.

NetworkX should not become persistence. Postgres owns persistence; NetworkX computes derived graph intelligence.

### nano-graphrag

nano-graphrag is useful as a reference for ingestion, chunking, extraction, and graph retrieval patterns. It should not be dropped into the app as the first implementation step because KG Factory already has its own provider router, proposal queue, RAG Studio, and architecture-doc card model.

### neovis.js

neovis is Neo4j/Bolt/Cypher-oriented. It is not aligned with the current SQLite to Postgres/pgvector target. Using it now would pull the architecture toward Neo4j without a product decision to adopt Neo4j.

## Target Architecture

### Backend

Add a Postgres persistence layer that can coexist with SQLite during transition.

Expected new backend areas:

- database configuration and connection management;
- schema migrations, preferably Alembic;
- graph repository functions for nodes/edges/types;
- embedding repository functions for pgvector;
- document/chunk repository for sources and AI-card docs;
- proposal/audit repository;
- visualization endpoint returning graph data plus analytics/overlay metadata.

Recommended route shape:

- Keep existing `/api/nodes`, `/api/edges`, `/api/rag/query`, `/api/ai/proposals`, `/api/gaps/analyze` stable where possible.
- Add new visualization-oriented endpoint, for example:
  - `GET /api/graph/view`
  - optional params: `limit`, `mode`, `focus_node`, `query_id`, `community`, `include_metrics`
- Add migration/diagnostic endpoints only if needed and admin-gated.

### Frontend

Add `G6GraphView.tsx` as a new graph renderer behind the existing `Graph` task.

Expected behavior:

- read-only graph exploration first;
- click node/edge opens shared inspector;
- multi-select updates collaboration context;
- RAG query results highlight primary matches, expanded neighbors, and connecting relationships;
- communities/clusters visually group nodes;
- gap/health overlays mark orphan/thin/weak regions;
- React Flow remains fallback until G6 is stable.

### Data Contract

Introduce a visualization contract that is richer than raw nodes/edges but not tied to G6 internals.

Suggested frontend-facing shape:

```ts
interface GraphViewResponse {
  nodes: GraphViewNode[];
  edges: GraphViewEdge[];
  overlays: {
    communities?: CommunityOverlay[];
    rag_paths?: RagPathOverlay[];
    gaps?: GapOverlay[];
    health?: GraphHealthSummary;
  };
  layout_hints?: {
    algorithm: string;
    positions?: Record<string, { x: number; y: number }>;
  };
  meta: {
    total_nodes: number;
    total_edges: number;
    active_database?: string;
    generated_at: string;
  };
}
```

Do not expose G6-specific config directly from the backend. Backend returns graph facts and visual metadata; frontend maps them into G6 options.

## Proposed Postgres Schema Areas

Use migrations rather than one-off table creation.

Minimum schema areas:

- `graphs`: graph registry and active graph metadata.
- `nodes`: normalized node records.
- `edges`: normalized edge records.
- `node_types` and `edge_types` if schema typing needs stronger validation.
- `sources`: imported source documents or files.
- `chunks`: chunk text, source provenance, metadata.
- `embeddings`: vector rows for nodes, edges, sources, chunks, and docs.
- `proposals`: proposal header/status/provider/confidence.
- `proposal_patches`: reviewable patch records.
- `audit_events`: graph mutation audit trail.
- `sessions`: collaboration/user sessions if needed.
- `messages`: collaboration messages if moving from SQLite.
- `positions`: visual positions/layout state.
- `selections`: saved selection sets.
- `workflows`: saved workflows.
- `imports`: source import jobs and provenance.
- `architecture_docs`: optional table for AI-card docs, or store as `sources/chunks` with doc metadata.

pgvector notes:

- choose vector dimensions per provider or store provider/dimension metadata per embedding row;
- avoid mixing incompatible dimensions in one indexed vector column unless using separate tables or dimension-specific columns;
- start with one primary embedding profile for pgvector indexing, then support multiple profiles after the contract stabilizes.

## Graph-RAG Retrieval Plan

Replace keyword-bridge RAG with semantic retrieval backed by pgvector.

Suggested retrieval flow:

1. Embed query through `provider_router`.
2. Query pgvector over eligible entity embeddings.
3. Retrieve top primary nodes/chunks/sources.
4. Expand graph neighborhood from primary nodes:
   - one-hop by default;
   - optionally weight by edge type, edge weight, centrality, and lexical edge text.
5. Build citation set:
   - primary semantic matches;
   - expanded neighbor nodes;
   - relationship context;
   - source/chunk provenance.
6. Return `RagResult` with `graph_context` suitable for visual overlay.

The response should still satisfy the current frontend `RagResult` contract where possible, but add optional fields for richer overlays rather than breaking existing fields.

## G6 Visual Workbench Plan

### First G6 View

Add a G6 graph component with:

- dark professional workbench styling;
- node color by type;
- node size by degree or centrality;
- edge style by relationship type/weight;
- hover tooltip or inspector handoff;
- click selection;
- multi-select if practical;
- fit view and reset view controls;
- minimap if performance allows;
- loading/error/empty states.

### Visual Modes

Initial modes:

- `Topology`: plain graph exploration.
- `Communities`: cluster/community coloring.
- `RAG Paths`: highlights query matches and expansion paths.
- `Health`: gaps, orphan nodes, thin context, sparse areas.

Do not add too many modes before the first G6 renderer is stable.

### Inspector Integration

The inspector remains shared:

- selected node/edge details;
- graph metrics for selected entity;
- related paths;
- proposal actions;
- source/chunk provenance where available.

Mobile still uses bottom sheet. Desktop still uses right drawer.

## Migration Strategy

### Phase 0: Preparation

- Document current SQLite schema variants.
- Identify minimum graph fields required by existing frontend.
- Add environment config for Postgres URL without making it mandatory.
- Add migration docs and update `.nps/state.yaml` planned/current status when implementation begins.

### Phase 1: Postgres Foundation

- Add Postgres dependencies and connection module.
- Add Alembic or equivalent migration setup.
- Create base schema for graphs, nodes, edges, sources, chunks, embeddings, proposals, audit events, positions, selections, workflows.
- Add repository functions that mirror current `database.py` read paths.
- Keep existing routes stable.

### Phase 2: Dual Read and Import

- Add SQLite-to-Postgres import script.
- Add backend config switch for active persistence backend.
- Validate `/api/nodes`, `/api/edges`, `/api/stats`, `/api/rag/query` against both backends.
- Keep SQLite fallback until Postgres read paths are stable.

### Phase 3: pgvector Retrieval

- Store embeddings in Postgres.
- Build vector search path.
- Replace RAG query internals with pgvector retrieval plus graph expansion.
- Preserve current `RagResult` response fields.
- Add overlay metadata for visual graph highlighting.

### Phase 4: Graph Analytics

- Add NetworkX analytics service.
- Compute degree, connected components, centrality, community/component grouping, orphan status, and gap summaries.
- Expose analytics through `/api/graph/view` and/or existing gap endpoints.

### Phase 5: G6 2D Renderer

- Add G6 dependency.
- Add `G6GraphView.tsx`.
- Add frontend API wrapper/types for graph view response.
- Wire `Graph` task to G6 with React Flow fallback.
- Integrate selection, inspector, RAG highlights, communities, and gaps.

### Phase 6: Stabilization

- Run mobile and desktop viewport checks.
- Compare SQLite and Postgres route outputs.
- Update architecture docs and NPS state.
- Decide whether to deprecate React Flow or keep it as workflow editor/fallback.

## Important Compatibility Rules

- Frontend should keep calling stable v1 contracts where possible.
- New G6 graph endpoint should be additive.
- Do not remove SQLite until migration/import confidence is high.
- Do not break proposal-gated graph mutation.
- Do not expose raw G6 config as backend API.
- Do not loosen GGUF runtime allowlisting.
- Do not expand `/api/query` or `/api/command`; this cycle should move toward safer replacements.

## Risks And Mitigations

### Risk: migration breaks multi-schema KG registry

Mitigation:

- explicitly map current schema variants before import;
- test standard, gemini_cli, web_components, and handbooks mappings;
- keep SQLite activation path until Postgres import is verified.

### Risk: vector dimensions conflict

Mitigation:

- store provider ID, model ID, purpose, dimension, entity kind, entity ID;
- begin with one primary indexed embedding profile;
- support alternate providers as re-embedding jobs, not mixed ad hoc vectors.

### Risk: G6 performance on mobile

Mitigation:

- start with read-only exploration and capped graph size;
- add backend summaries/focus filters;
- render focused subgraphs for query/selection modes;
- defer very large graph rendering until endpoint filtering is mature.

### Risk: visual graph and RAG diverge

Mitigation:

- make RAG return node/edge IDs used by the graph endpoint;
- drive overlays from backend IDs;
- avoid separate frontend-only graph inference.

### Risk: too much scope

Mitigation:

- ship in phases;
- first visible win: G6 read-only graph using existing API or new `/api/graph/view`;
- first backend win: Postgres read model plus import script;
- first RAG win: pgvector primary retrieval with existing graph expansion.

## Acceptance Criteria

Backend:

- Postgres schema can be created from migrations.
- SQLite graph can be imported into Postgres.
- Existing node/edge/stats endpoints work against Postgres.
- `/api/rag/query` uses pgvector primary retrieval.
- Graph-neighborhood expansion still returns primary and expanded IDs.
- Proposal approval remains the AI graph mutation boundary.
- NetworkX analytics produce graph summary, communities/components, and gap metadata.

Frontend:

- `Graph` task can render a G6 2D graph.
- Node/edge click opens the existing inspector.
- RAG query highlights primary matches, expanded neighbors, and relationships.
- Community and gap overlays are visible and toggleable.
- React Flow fallback still works or is intentionally kept behind a legacy toggle.
- Mobile has no horizontal scroll and graph controls remain usable.

Docs/NPS:

- Architecture docs reflect Postgres/pgvector/G6 changes.
- `.nps/state.yaml` current/planned facts are updated.
- `.nps/manifest.yaml` offers/needs are updated if the spoke gains new capabilities.

## Verification Commands

Backend:

```sh
python3 -m py_compile backend/main.py backend/database.py backend/kg_intelligence.py backend/provider_router.py backend/rag_studio.py
./test_backend.sh
```

Frontend:

```sh
cd frontend/knowledge-graph-factory
node node_modules/typescript/bin/tsc --noEmit
npm run build
```

Docs:

```sh
python3 - <<'PY'
from pathlib import Path
for path in Path("docs/architecture").rglob("*.md"):
    text = path.read_text()
    if "ai_card:" not in text:
        print("missing ai_card", path)
PY
```

Migration-specific checks should be added once the Postgres scripts exist.

## Suggested First Implementation Slice

Start with the smallest vertical slice that proves the new architecture:

1. Add Postgres config and connection module.
2. Add migrations for `graphs`, `nodes`, `edges`, and `embeddings`.
3. Add SQLite-to-Postgres import for active KG.
4. Add `/api/graph/view` returning nodes, edges, and simple metrics.
5. Add G6 dependency and `G6GraphView.tsx`.
6. Render `/api/graph/view` in the `Graph` task with read-only selection.
7. Keep all mutation and proposal behavior unchanged.

This slice proves the new substrate and visual direction without requiring the full pgvector RAG rewrite on day one.

## Open Decisions For Implementation Agent

Defaults are chosen, but these should be verified at implementation time:

- exact Postgres connection env var name;
- migration tool choice if Alembic is unavailable in Termux;
- primary embedding model/dimension for first pgvector index;
- whether G6 is installed from npm or vendored from the local research folder;
- exact `/api/graph/view` response type names in `types.ts`.

Recommended defaults:

- `DATABASE_URL` for Postgres connection.
- Alembic if dependencies install cleanly.
- `onnx_minilm` as first indexed embedding profile unless dimensions/provider availability argue otherwise.
- npm package `@antv/g6`, not direct vendoring.
- additive frontend types: `GraphViewResponse`, `GraphViewNode`, `GraphViewEdge`, `GraphOverlayState`.

