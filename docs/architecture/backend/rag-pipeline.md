# Backend RAG Pipeline

```yaml
ai_card:
  id: backend.rag_pipeline
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: backend
  main_files:
    - backend/rag_studio.py
    - backend/kg_intelligence.py
    - backend/main.py
  public_interfaces:
    - /api/rag/projects
    - /api/rag/projects/{project_id}/sources
    - /api/rag/projects/{project_id}/pipeline-runs
    - /api/rag/pipeline-runs/{run_id}
    - /api/rag/projects/{project_id}/nl-command-preview
  provides:
    - RAG templates
    - project bundle initialization
    - source import tracking
    - background pipeline run status
    - proposal handoff
  depends_on:
    - backend.provider_router
    - backend.kg_intelligence
    - backend.database
    - rag-projects directory
  safe_edit_points:
    - template descriptions
    - default project config
    - run summary fields
    - log presentation
  risk_areas:
    - path-backed source imports
    - background thread cancellation
    - applying graph patches outside proposal review
    - assuming all projects are mutable bundles
  graph_rag_entities:
    - RAGPipeline
    - RAGProject
    - Source
    - PipelineRun
    - Proposal
  last_verified: 2026-06-04
```

`rag_studio.py` owns RAG Studio project lifecycle and pipeline run state. `main.py` exposes the route layer. `kg_intelligence.py` owns graph RAG retrieval and embedding cache.

## Lifecycle

1. A project is created from a template or discovered/imported as a bundle.
2. Bundle directories are initialized under `rag-projects/`.
3. Sources are added as pasted text or allowlisted path references.
4. A pipeline run is created with config such as embedding provider, extraction provider, chunk size, overlap, and apply policy.
5. The run updates status/progress/logs in SQLite and project files.
6. Output is handed to the AI proposal queue before graph mutation.
7. Review endpoints approve or reject proposal patches.

## Project Templates

Built-in templates include:

- `generic`
- `code-docs`
- `api-cookbook`
- `research`

The future Graph-RAG codebase documentation flow should build on `code-docs`, but must remain separate from implemented RAG Studio behavior until shipped.

## Persistence

`ensure_tables()` creates RAG Studio tables:

- `rag_projects`
- `rag_studio_state`
- `rag_project_sources`
- `rag_pipeline_runs`

Project bundles also contain `config`, `sources`, `embeddings`, `kg`, `eval`, `runs`, and `.cache` directories.

