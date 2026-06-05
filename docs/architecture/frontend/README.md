# Frontend Architecture

```yaml
ai_card:
  id: frontend.overview
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: frontend
  main_files:
    - frontend/knowledge-graph-factory/components/Layout.tsx
    - frontend/knowledge-graph-factory/components/GraphView.tsx
    - frontend/knowledge-graph-factory/components/ChatPanel.tsx
    - frontend/knowledge-graph-factory/services/apiClient.ts
    - frontend/knowledge-graph-factory/types.ts
  public_interfaces:
    - Vite React app
    - /api frontend proxy targets
    - /ws/collaboration WebSocket
  provides:
    - mobile-first task shell
    - graph canvas and inspector
    - RAG Studio pipeline UI
    - query and review workspaces
    - command/chat sheet
  depends_on:
    - backend REST API
    - backend collaboration WebSocket
    - reactflow
  safe_edit_points:
    - task page composition
    - card layout and responsive CSS
    - API client wrappers when backend contracts are unchanged
  risk_areas:
    - changing DTO shapes without backend updates
    - mobile drawer/nav overlap
    - opening inspector on every task click
    - provider/model name overflow
  graph_rag_entities:
    - FrontendApp
    - ReactComponent
    - ServiceClient
    - DataContract
  last_verified: 2026-06-04
```

The frontend is a Vite React app in `frontend/knowledge-graph-factory`. It is currently a single-page knowledge graph workbench with a mobile-first task shell.

## Main Shape

`Layout.tsx` owns the application shell, most screen-level state, data loading, and task routing. The five task destinations are:

- `Build`: RAG Studio pipeline cards.
- `Graph`: graph canvas and shared inspector.
- `Query`: graph-grounded RAG query workspace.
- `Review`: AI proposal queue and gaps summary.
- `More`: runtime, workflow, database, and legacy utility entry points.

`GraphView.tsx` owns React Flow rendering and graph interaction. `ChatPanel.tsx` owns collaboration chat, edge suggestions, and relationship analysis actions. `apiClient.ts` is the frontend SDK over the backend REST API.

## Data Flow

The app loads RAG Studio state, proposals, KG databases, provider status, runtime status, sources, and pipeline runs through `services/apiClient.ts`.

Graph selection flows from `GraphView` to `Layout`, then into:

- `selectedItem` for the inspector.
- `selectedNodes` for graph highlighting and chat context.
- `updateContext()` for backend collaboration state.

Chat uses REST for sending messages and WebSocket for Claude responses. Highlighted node IDs returned from chat update `highlightNodes`, which is passed back into `GraphView`.

## UI Responsibilities

The frontend does not own graph mutation policy. It presents proposal creation/review flows and calls backend approval endpoints. Graph writes should remain backend-mediated.

The mobile shell uses:

- Bottom navigation for core tasks.
- Bottom inspector sheet with a visible closed handle.
- Floating command button for chat.

Desktop/tablet use:

- Left task rail.
- Right inspector drawer.
- Floating command sheet.

## Related Docs

- [Frontend diagram](architecture.mmd)
- [API client](api-client.md)
- [RAG Studio](rag-studio.md)
- [Frontend editing guide](editing-guide.md)

