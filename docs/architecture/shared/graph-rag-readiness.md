# Graph-RAG Codebase Documentation Readiness

```yaml
ai_card:
  id: shared.graph_rag_readiness
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: planning_ready
  owner_area: shared
  main_files:
    - docs/architecture/README.md
    - docs/architecture/frontend/README.md
    - docs/architecture/backend/README.md
  provides:
    - ingestion-friendly documentation pattern
    - suggested graph entities and relationships
    - guidance for token-efficient AI retrieval
  depends_on:
    - embedded ai_card blocks
    - stable doc paths
  safe_edit_points:
    - entity/edge taxonomy
    - chunking guidance
    - future ingestion notes
  risk_areas:
    - treating this roadmap as implemented ingestion
    - over-chunking docs into low-signal fragments
    - losing source file provenance
  graph_rag_entities:
    - ArchitectureDoc
    - CodeModule
    - Endpoint
    - DataContract
    - EditGuide
  last_verified: 2026-06-04
```

These architecture docs are structured so they can later become a Graph-RAG codebase documentation source.

## Ingestion Pattern

Each doc should become an `ArchitectureDoc` node. The top YAML `ai_card` is the metadata seed. The remaining Markdown content is the expanded context.

Recommended chunk order:

1. Parse `ai_card`.
2. Store doc-level metadata.
3. Chunk by `##` sections.
4. Link chunks to files, endpoints, and DTOs mentioned in the card/prose.

## Suggested Entities

- `ArchitectureDoc`
- `CodeModule`
- `ReactComponent`
- `ServiceClient`
- `Endpoint`
- `DataContract`
- `DatabaseTable`
- `EmbeddingProvider`
- `RuntimeProfile`
- `PipelineStage`
- `EditingGuide`
- `ValidationCommand`

## Suggested Relationships

- `DESCRIBES`: doc describes code module, endpoint, or contract.
- `DEPENDS_ON`: subsystem or module dependency.
- `PROVIDES`: module or doc provides capability.
- `CALLS`: frontend SDK calls backend endpoint.
- `OWNS_CONTRACT`: file owns a DTO or request model.
- `PERSISTS_TO`: module writes table/file/directory.
- `SAFE_EDIT_POINT`: doc identifies safer edit area.
- `RISK_AREA`: doc identifies high-risk area.

## Token Strategy

For AI agents:

- Read `docs/architecture/README.md` first.
- Read relevant `ai_card` blocks before full docs.
- Open full docs only for the subsystem being edited.
- Use endpoint and contract docs before changing request/response shapes.

For future automation:

- Treat `ai_card.id` as stable.
- Preserve stable paths.
- Prefer appending new cards/docs over renaming established IDs.

