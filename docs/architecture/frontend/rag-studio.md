# Frontend RAG Studio

```yaml
ai_card:
  id: frontend.rag_studio
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: frontend
  main_files:
    - frontend/knowledge-graph-factory/components/Layout.tsx
    - frontend/knowledge-graph-factory/services/apiClient.ts
    - frontend/knowledge-graph-factory/types.ts
  public_interfaces:
    - Build task destination
    - RAG pipeline card UI
    - query test UI
  provides:
    - project selection/creation/import
    - source import
    - provider and extraction configuration
    - pipeline run lifecycle controls
    - proposal/query/graph-ready cards
  depends_on:
    - /api/rag/projects
    - /api/rag/providers
    - /api/rag/generation-providers
    - /api/rag/runtime
    - /api/ai/proposals
  safe_edit_points:
    - card ordering
    - collapsed advanced sections
    - status labels and summaries
  risk_areas:
    - enabling source actions for non-bundle projects
    - model/provider text overflow on mobile
    - changing run config keys without backend changes
  graph_rag_entities:
    - RAGStudio
    - PipelineStage
    - Provider
    - Proposal
  last_verified: 2026-06-04
```

RAG Studio is the `Build` task inside `Layout.tsx`. It is intentionally a vertical pipeline of cards instead of a dense control grid.

## Pipeline Cards

The UI stages are:

- `Project`: create/load/import project.
- `Sources`: add pasted text or path-backed sources.
- `Configure`: natural language command preview plus advanced providers/chunking.
- `Run`: start/cancel pipeline run and inspect progress/logs.
- `Proposal`: explains review-then-apply handoff.
- `Query`: test graph-grounded retrieval.
- `Graph Ready`: database/graph upgrade placeholder for the next cycle.

Advanced settings are collapsed by default:

- Embedders.
- Extraction providers.
- Chunk size and overlap.
- Runtime controls.
- Pipeline/runtime logs.

## State and Actions

`Layout.tsx` owns all RAG Studio state: active project, providers, runtime, sources, runs, logs, NL preview, query text, selected providers, chunking values, and source draft values.

Backend actions are called through `apiClient.ts` wrappers. The frontend should not directly mutate graph data from RAG Studio. Pipeline output is expected to become an AI proposal for review.

## Future Graph-RAG Slot

The `Graph Ready` card and `Graph` task are the front-end hooks for future graph visualization/codebase documentation upgrades. Do not add a new graph engine as part of RAG Studio edits unless that work is explicitly scoped.

