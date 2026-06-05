# Embedders and Provider Routing

```yaml
ai_card:
  id: backend.embedders
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: backend
  main_files:
    - backend/provider_router.py
    - backend/kg_intelligence.py
    - backend/rag_studio.py
  public_interfaces:
    - /api/rag/providers
    - /api/rag/runtime
    - /api/rag/runtime/start
    - /api/rag/runtime/stop
    - /api/rag/query
  provides:
    - embedding provider abstraction
    - local hash fallback
    - ONNX local providers
    - GGUF HTTP runtime integration
    - OpenAI/Gemini embedding providers when configured
  depends_on:
    - models directory
    - optional onnxruntime/tokenizers
    - optional openai/google SDKs
    - optional llama-server
  safe_edit_points:
    - provider status metadata
    - fallback order
    - runtime profile labels
  risk_areas:
    - provider dimension mismatches
    - missing model files
    - changing default provider without frontend expectations
    - runtime process management
  graph_rag_entities:
    - EmbeddingProvider
    - RuntimeProfile
    - Model
    - RAGQuery
  last_verified: 2026-06-04
```

`provider_router.py` defines the embedding provider contract. Each provider implements `available()`, `status()`, `embed()`, and `embed_one()`.

## Provider Types

- `local_hash`: always-available deterministic fallback.
- ONNX providers: local model/tokenizer backed providers under `models/onnx`.
- GGUF HTTP providers: use `llama-server` runtime URLs from environment variables.
- OpenAI/Gemini providers: cloud embedding APIs when SDKs and keys are configured.

`kg_intelligence.rag_query()` asks `provider_router.get_embedding_provider()` for a provider, embeds the query/documents, and falls back when provider embedding fails.

## Runtime Profiles

`rag_studio.py` defines GGUF runtime profiles for managed `llama-server` processes. Runtime endpoints expose profile availability, running state, start/stop actions, and logs.

The frontend should display runtime status and start/stop controls, but provider availability and process control remain backend-owned.

## Editing Guidance

When adding a provider:

- Implement the provider class in `provider_router.py`.
- Add it to provider construction/status.
- Document dimensions, model ID, availability requirements, and fallback behavior.
- Confirm `/api/rag/providers` still returns frontend-compatible fields.

