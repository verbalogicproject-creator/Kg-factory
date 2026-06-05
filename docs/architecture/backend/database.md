# Backend Database Architecture

```yaml
ai_card:
  id: backend.database
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: backend
  main_files:
    - backend/database.py
    - backend/collaboration.py
    - backend/kg_intelligence.py
    - backend/rag_studio.py
    - backend/kg_databases.json
  public_interfaces:
    - DATABASE_PATH environment variable
    - /api/kg/databases
    - /api/kg/databases/activate
  provides:
    - SQLite connection helper
    - graph node/edge access
    - collaboration tables
    - RAG embedding and RAG Studio tables
    - KG database registry
  depends_on:
    - SQLite
    - backend/.env and .env.local configuration
  safe_edit_points:
    - adding new tables through ensure functions
    - adding optional JSON fields with parsing support
    - registry metadata
  risk_areas:
    - SQL interpolation
    - schema drift across KG databases
    - changing active database path at runtime
    - mutation endpoints without validation
  graph_rag_entities:
    - Database
    - Table
    - Node
    - Edge
    - Registry
  last_verified: 2026-06-04
```

The backend uses SQLite. `database.py` loads `DATABASE_PATH` from environment files and returns row-dict data for graph APIs.

## Database Responsibilities

- Core graph: `nodes` and `edges`.
- Layout persistence: positions, selections, workflows.
- Collaboration: `collaboration_context`, `collaboration_messages`, `collaboration_commands`.
- RAG intelligence: `rag_embeddings`.
- RAG Studio: `rag_projects`, `rag_studio_state`, `rag_project_sources`, `rag_pipeline_runs`.
- KG registry: `backend/kg_databases.json` plus activation endpoints.

## Access Pattern

Use parameterized SQL for user values. `database.py` generally opens a connection per operation, converts rows to dicts, parses known JSON fields, commits mutation queries, and closes the connection.

Raw SQL exists at `/api/query`; treat it as a powerful diagnostic interface, not a normal app feature.

## Editing Guidance

When adding schema:

- Add idempotent table creation to the owning module.
- Keep JSON serialization/deserialization explicit.
- Document new tables here and in relevant subsystem docs.
- Add or update endpoint docs if a new API exposes the table.

