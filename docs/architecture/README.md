# KG Factory Architecture Docs

```yaml
ai_card:
  id: architecture.index
  kind: architecture_index
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: shared
  main_files:
    - backend/main.py
    - frontend/knowledge-graph-factory/components/Layout.tsx
    - frontend/knowledge-graph-factory/services/apiClient.ts
  provides:
    - architecture documentation entrypoint
    - frontend/backend doc map
    - future Graph-RAG ingestion anchors
  depends_on:
    - docs/architecture/frontend/README.md
    - docs/architecture/backend/README.md
    - docs/architecture/shared/graph-rag-readiness.md
  safe_edit_points:
    - doc links
    - ownership notes
    - verification dates
  risk_areas:
    - mixing implemented behavior with roadmap behavior
    - stale endpoint or DTO references
  graph_rag_entities:
    - ArchitectureIndex
    - ArchitectureDoc
    - Subsystem
  last_verified: 2026-06-04
```

This directory is the stable architecture entrypoint for humans, AI agents, and future Graph-RAG codebase documentation.

Use the `ai_card` block at the top of each document as the compact machine-readable summary. Read the prose below the card when you need implementation context, edit guidance, or diagrams.

## Reading Path

Start here:

- [Frontend architecture](frontend/README.md)
- [Backend architecture](backend/README.md)
- [Shared glossary](shared/glossary.md)
- [Data contracts](shared/data-contracts.md)
- [Graph-RAG readiness](shared/graph-rag-readiness.md)

For a focused task:

- UI shell, task navigation, RAG Studio: [frontend/README.md](frontend/README.md)
- Frontend API calls and TypeScript DTOs: [frontend/api-client.md](frontend/api-client.md)
- Backend route groups: [backend/api-endpoints.md](backend/api-endpoints.md)
- RAG project/source/run lifecycle: [backend/rag-pipeline.md](backend/rag-pipeline.md)
- Embedding providers and runtime profiles: [backend/embedders.md](backend/embedders.md)
- Chat/context/WebSocket flow: [backend/collaboration.md](backend/collaboration.md)
- SAG as a diagnostic substrate: [sag-as-diagnostic-substrate.md](sag-as-diagnostic-substrate.md)
- `.agent.md` file format (graph + markdown hybrid): [agent-md-format.md](agent-md-format.md) + [schema](agent-md-format.schema.json)

## Documentation Rules

- Keep each doc card and prose in the same file to avoid duplicated card drift.
- Keep docs practical: identify responsibilities, public contracts, safe edit points, and risks.
- Mark future behavior explicitly as future. Do not present roadmap items as implemented facts.
- Prefer stable file paths and route groups over fragile line numbers.
- Update `last_verified` whenever a doc is materially checked against code.

