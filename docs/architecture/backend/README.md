# Backend Architecture

```yaml
ai_card:
  id: backend.overview
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: backend
  main_files:
    - backend/main.py
    - backend/database.py
    - backend/collaboration.py
    - backend/kg_intelligence.py
    - backend/provider_router.py
    - backend/rag_studio.py
  public_interfaces:
    - FastAPI REST API under /api
    - /ws/collaboration WebSocket
    - SQLite KG databases
  provides:
    - graph read/write API
    - collaboration context and chat
    - RAG query and provider routing
    - RAG Studio project/source/run lifecycle
    - AI proposal review boundary
  depends_on:
    - SQLite
    - optional Gemini/OpenAI/ONNX/GGUF dependencies
    - environment configuration from backend/.env and .env.local files
  safe_edit_points:
    - adding read-only endpoints
    - extending DTOs with optional fields
    - adding provider status metadata
  risk_areas:
    - /api/query raw SQL
    - /api/command graph mutation interface
    - source path import
    - proposal approval mutations
    - runtime process start/stop
  graph_rag_entities:
    - BackendApp
    - Endpoint
    - Module
    - DatabaseTable
  last_verified: 2026-06-04
```

The backend is a FastAPI app in `backend/main.py`. It exposes REST endpoints under `/api`, a collaboration WebSocket at `/ws/collaboration`, and SQLite-backed graph/RAG/collaboration state.

## Module Map

- `main.py`: route definitions, Pydantic request models, orchestration across modules.
- `database.py`: core KG SQLite access for nodes, edges, positions, selections, workflows, and graph mutations.
- `collaboration.py`: context, messages, command queue, and WebSocket broadcast state.
- `kg_intelligence.py`: gap analysis, graph RAG query, embedding cache, retrieval context.
- `provider_router.py`: embedding provider abstraction and fallback/provider status.
- `rag_studio.py`: RAG project bundles, source import, pipeline runs, runtime profiles, KG database registry.

## Mutation Boundaries

Graph mutations should flow through one of these boundaries:

- AI proposal creation and approval.
- `/api/command` for Claude integration operations.
- position/selection/workflow persistence endpoints.

Do not bypass these boundaries from frontend code.

## Related Docs

- [Backend diagram](architecture.mmd)
- [API endpoints](api-endpoints.md)
- [RAG pipeline](rag-pipeline.md)
- [Embedders](embedders.md)
- [Database](database.md)
- [Collaboration](collaboration.md)
- [Backend editing guide](editing-guide.md)

