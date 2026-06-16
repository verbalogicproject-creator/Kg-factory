<!-- last-verified: 2026-06-16 -->
> Parent: [../main-concept.md](../main-concept.md)
> Repo entry: [../../CLAUDE.md](../../CLAUDE.md)

# rag-graph-pipeline — Start Here

> Read this first. Drill into [rag-graph-pipeline.ctx](rag-graph-pipeline.ctx) for local topology, [rag-graph-pipeline.md](rag-graph-pipeline.md) only for the component you need.

`rag-graph-pipeline` is the Atlas studio that visualizes existing `rag-projects/proj_*/` bundles as graphs on a node-studio-style canvas. Reads each project's KG extraction (`proj_*/kg/run_<id>.extraction.json`) and renders entities as nodes, relations as edges. Read-only in Stage 4 — editing and export-as-node come later.

Per `modules/main-concept.md`: every studio outputs either a file or a node. rag-graph-pipeline's planned output: export the visualized KG as a node consumable by other studios (Stage 5+ — agentic-studio v2 will consume these directly).

## Status

| Stage | What | When |
|---|---|---|
| **Scaffold** | This file + ctx + Hub alias | 2026-06-16 (current commit) |
| Backend `/api/rag/projects/{id}/graph` | New endpoint projects KG extraction as `{nodes, edges, stats}` | Stage 4 follow-up commits |
| Frontend manifest + SAG bootstrap | Studio registers `rag_graph_pipeline` namespace with 5 kinds | Stage 4 follow-up commits |
| Canvas (read-only viz) | React Flow renderer for the project graph | Stage 4 follow-up commits |
| Project picker + studio root | Lists rag-projects, on select loads + renders graph | Stage 4 follow-up commits |
| Hub mount via StudioPane | `studio_id === 'rag_graph_pipeline'` branch | Stage 4 follow-up commits |
| Exit gate | `docs/plans/checkpoints/CHECKPOINT-E.md` | Stage 4 close |

## Component Index (target — fills in as code lands)

| Component | What it will be | rag-graph-pipeline.md anchor |
|---|---|---|
| **manifest** | SAG kinds + studio identity (`rag_graph_pipeline` namespace) | [manifest](rag-graph-pipeline.md#manifest) |
| **sag-adapter/** | Mirror node-studio's pattern: SagClient interface, emitter, bootstrap | [sag-adapter](rag-graph-pipeline.md#sag-adapter) |
| **api/** | Typed wrapper around `GET /api/rag/projects` + `GET /api/rag/projects/{id}/graph` | [api](rag-graph-pipeline.md#api) |
| **canvas/** | React Flow read-only viz: entity nodes + relation edges with confidence-driven styling | [canvas](rag-graph-pipeline.md#canvas) |
| **project-picker/** | Lists rag-projects, highlights ones with extractions | [project-picker](rag-graph-pipeline.md#project-picker) |
| **studio.tsx** | Root: bootstrap, project picker, canvas mount, lifecycle SAG emits | [studio](rag-graph-pipeline.md#studio) |

## Hub integration

Consumed via the tsconfig path alias `@modules/rag-graph-pipeline` (same model as `@modules/node-studio` and `@modules/aria-core`).

```ts
import { RagGraphPipelineStudio, bootstrapRagGraphPipeline } from "@modules/rag-graph-pipeline"
```

Alias wired in `hub/tsconfig.app.json` paths + include and `hub/vite.config.ts` resolve.alias.

## Backend Counterpart

| Router | What rag-graph-pipeline uses it for | Entry point |
|---|---|---|
| **rag** | `GET /api/rag/projects` (existing) + `GET /api/rag/projects/{id}/graph` (NEW in Stage 4) — project list and KG projection | `backend/main.py` `/api/rag/*` + `backend/rag_studio.py:project_graph` |
| **sag** | `POST /api/sag/operation` for every studio emit; `POST /api/sag/catalog/register` + `POST /api/sag/register_studio` on first mount | `backend/main.py` `/api/sag/*` |
| **atlas** | `POST /api/atlas/studio_state` for canvas snapshot; `POST /api/atlas/errors` for runtime failures | `backend/main.py` `/api/atlas/*` |

## Aria-core touches: minimal

Stage 4 explicitly avoids deep aria-core integration (per user direction during the build session). The studio uses node-studio's canvas patterns + the SAG protocol directly, same as node-studio Stage 0. Aria-core can chat about loaded graphs later through the existing context-tracks surface; that's not Stage 4's job.

## Plan reference

[docs/plans/atlas-build-tracker.md](../../docs/plans/atlas-build-tracker.md) — Task #4. Strategic-plan reference: `~/.claude/plans/polymorphic-finding-hamming.md`.
