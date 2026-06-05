# Backend Editing Guide

```yaml
ai_card:
  id: backend.editing_guide
  kind: editing_guide
  audience: [human, ai_agent]
  status: implemented
  owner_area: backend
  main_files:
    - backend/main.py
    - backend/database.py
    - backend/kg_intelligence.py
    - backend/provider_router.py
    - backend/rag_studio.py
  provides:
    - safe backend change process
    - route/DTO update checklist
    - validation commands
  depends_on:
    - FastAPI
    - SQLite
    - frontend TypeScript contracts
  safe_edit_points:
    - read-only route additions
    - optional response metadata
    - provider status fields
  risk_areas:
    - raw SQL
    - command mutation interface
    - proposal patch application
    - runtime process spawning
    - source path access
  graph_rag_entities:
    - EditingGuide
    - ValidationCommand
  last_verified: 2026-06-04
```

## Change Process

For API changes:

1. Update or add the Pydantic model in `main.py`.
2. Implement behavior in the owning module.
3. Keep SQL parameterized.
4. Update `docs/architecture/backend/api-endpoints.md`.
5. Update `frontend/knowledge-graph-factory/services/apiClient.ts` and `types.ts` if the frontend consumes it.

For RAG/provider changes:

1. Update `provider_router.py`, `kg_intelligence.py`, or `rag_studio.py` as appropriate.
2. Preserve fallback behavior.
3. Keep runtime process management backend-owned.
4. Update `embedders.md` or `rag-pipeline.md`.

## Validation

Backend shell tests expect the backend to be running:

```sh
./test_backend.sh
```

Frontend contract checks after API shape changes:

```sh
cd frontend/knowledge-graph-factory
node node_modules/typescript/bin/tsc --noEmit
npm run build
```

