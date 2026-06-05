# Glossary

```yaml
ai_card:
  id: shared.glossary
  kind: glossary
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: shared
  main_files:
    - docs/architecture/README.md
  provides:
    - stable vocabulary for KG Factory architecture docs
    - terms for future Graph-RAG ingestion
  depends_on:
    - frontend and backend architecture docs
  safe_edit_points:
    - adding terms
    - clarifying implemented vs planned concepts
  risk_areas:
    - redefining terms inconsistently across docs
    - treating roadmap terms as implemented behavior
  graph_rag_entities:
    - Glossary
    - Term
  last_verified: 2026-06-04
```

## Terms

- **AI-CARD**: YAML metadata block at the top of each architecture doc. It is the compact machine-readable summary for AI agents and future Graph-RAG ingestion.
- **Build task**: Frontend task destination for RAG Studio pipeline cards.
- **Command sheet**: Floating chat/assistant panel opened from the frontend shell.
- **Graph task**: Frontend task destination for graph canvas and inspector.
- **Graph RAG**: Retrieval flow that combines embeddings, graph nodes/edges, citations, and neighborhood expansion.
- **Graph-RAG codebase documentation**: Future workflow where code/docs become graph entities and relationships for retrieval and editing assistance.
- **Inspector**: Responsive details panel. Mobile uses a bottom sheet; desktop uses a right drawer.
- **KG database registry**: Backend registry of available graph databases exposed through `/api/kg/databases`.
- **Pipeline run**: Background RAG Studio run with status, progress, logs, summary, and optional proposal ID.
- **Proposal**: Reviewable AI-generated patch set. Approval applies graph mutations.
- **RAG Studio**: Project/source/config/run/query workspace exposed through the frontend `Build` task and backend `/api/rag/*` routes.
- **Runtime profile**: Backend-managed GGUF embedding runtime definition, typically started through `llama-server`.
- **Task shell**: Frontend app frame with five core tasks: Build, Graph, Query, Review, More.

