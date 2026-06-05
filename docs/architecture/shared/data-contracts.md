# Shared Data Contracts

```yaml
ai_card:
  id: shared.data_contracts
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: shared
  main_files:
    - frontend/knowledge-graph-factory/types.ts
    - frontend/knowledge-graph-factory/services/apiClient.ts
    - backend/main.py
  public_interfaces:
    - frontend TypeScript DTOs
    - backend Pydantic request models
    - REST request/response payloads
  provides:
    - cross-layer DTO map
    - frontend/backend contract ownership notes
  depends_on:
    - backend route models
    - frontend API wrappers
  safe_edit_points:
    - adding optional response fields
    - documenting new contracts after implementation
  risk_areas:
    - changing required fields without frontend update
    - duplicating DTO shape in components
    - undocumented endpoint payload changes
  graph_rag_entities:
    - DataContract
    - Endpoint
    - Type
  last_verified: 2026-06-04
```

## Contract Ownership

Backend request validation lives in `backend/main.py` Pydantic models. Frontend response/request consumption lives in `frontend/knowledge-graph-factory/types.ts` and `services/apiClient.ts`.

## Core Frontend DTOs

- `ApiNode`: graph node shown in graph and inspector.
- `ApiEdge`: graph edge shown in graph and inspector.
- `ApiMessage`: collaboration chat message.
- `AppContext`: active node, selected nodes, and view mode sent to backend.
- `GapReport`: graph quality report.
- `RagResult`: graph RAG answer, citations, graph context, and coverage.
- `RagProject`: RAG project/bundle metadata.
- `RagProviderStatus`: embedding provider status.
- `RagRuntimeStatus`: runtime profile status.
- `RagSource`: project source metadata.
- `RagPipelineRun`: pipeline run status/progress/config/summary.
- `AiProposal`: reviewable AI patch proposal.

## Backend Request Models

Important request models include:

- `SearchRequest`
- `QueryRequest`
- `ContextUpdate`
- `ChatMessage`
- `CommandRequest`
- `RagQueryRequest`
- `CreateRagProjectRequest`
- `ActivateDatabaseRequest`
- `RagSourceRequest`
- `PipelineRunRequest`
- `NaturalLanguagePreviewRequest`
- `CreateProposalRequest`
- `ReviewProposalRequest`
- `EdgeSuggestionRequest`
- `EdgeAnalysisRequest`
- `NodePosition`
- `SelectionSet`
- `WorkflowConnection`

## Editing Rule

When a contract changes:

1. Update backend Pydantic models or response shape.
2. Update frontend `types.ts`.
3. Update `apiClient.ts` wrappers.
4. Update endpoint docs.
5. Run TypeScript and build.

