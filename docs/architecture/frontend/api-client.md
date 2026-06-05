# Frontend API Client

```yaml
ai_card:
  id: frontend.api_client
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: frontend
  main_files:
    - frontend/knowledge-graph-factory/services/apiClient.ts
    - frontend/knowledge-graph-factory/types.ts
    - frontend/knowledge-graph-factory/services/websocket.ts
  public_interfaces:
    - apiClient axios instance with baseURL /api
    - typed exported API wrapper functions
    - connectWebSocket callback interface
  provides:
    - frontend SDK over backend REST routes
    - shared TypeScript DTOs for UI state
    - WebSocket subscription wrapper
  depends_on:
    - backend/main.py route contracts
    - Vite dev proxy / deployment proxy for /api
  safe_edit_points:
    - adding wrapper functions for new backend endpoints
    - narrowing TypeScript types after backend verification
    - grouping SDK functions by feature
  risk_areas:
    - changing request/response names without backend changes
    - duplicating DTO definitions outside types.ts
    - assuming backend fields are always present when marked optional
  graph_rag_entities:
    - ServiceClient
    - Endpoint
    - DataContract
  last_verified: 2026-06-04
```

`services/apiClient.ts` is the frontend SDK. It creates one Axios instance with `baseURL: "/api"` and exports small typed functions grouped by feature.

## Route Groups

- Graph read/search: `fetchNodes`, `fetchEdges`, `fetchNode`, `analyzeGaps`, `queryRag`.
- Collaboration: `updateContext`, `sendMessage`, `fetchMessages`.
- Positions/selections/workflows: `saveNodePosition`, `fetchNodePositions`, `saveSelectionSet`, `fetchSelectionSets`, `saveWorkflow`, `fetchWorkflows`.
- Edge intelligence: `suggestEdges`, `analyzeRelationships`, `createEdge`.
- RAG Studio: provider status, KG database activation, projects, sources, pipeline runs, NL command preview, runtime controls.
- Proposals: fetch, approve, reject.

## DTO Ownership

`types.ts` owns DTOs consumed across components:

- Core graph: `ApiNode`, `ApiEdge`, `DetailItem`.
- Collaboration: `ApiMessage`, `AppContext`.
- RAG query: `RagResult`.
- RAG Studio: `RagProject`, `RagProviderStatus`, `RagRuntimeStatus`, `RagSource`, `RagPipelineRun`, `RagNlCommandPreview`.
- Review: `AiProposal`, `GapReport`.

Endpoint-specific request/response interfaces that are only used inside the SDK can stay in `apiClient.ts`.

## Editing Guidance

When adding a backend endpoint, add exactly one SDK wrapper and import/use that wrapper from components. Avoid raw `apiClient.get/post` calls inside components.

When changing response shape, update `types.ts` first, then compile with:

```sh
node node_modules/typescript/bin/tsc --noEmit
```

