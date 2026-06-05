# RAG Studio Implementation Packet

## Goal

Build the first implementation cycle for a mobile-first RAG Project Studio inside KG Factory. This cycle is an inspectable shell plus registry, not a runnable ingestion/build pipeline.

## Current KG Factory Shape

- Backend entrypoint: `backend/main.py`
- SQLite access: `backend/database.py`
- RAG/gap/proposal logic: `backend/kg_intelligence.py`
- Embedding provider router: `backend/provider_router.py`
- Frontend shell: `frontend/knowledge-graph-factory/components/Layout.tsx`
- Frontend API client/types: `frontend/knowledge-graph-factory/services/apiClient.ts`, `frontend/knowledge-graph-factory/types.ts`
- Existing start scripts:
  - `./start-backend.sh`
  - `./start-frontend.sh`
  - `./start-gguf-embeddings.sh`

## Model And Runtime State

- Default embedder: `onnx_minilm`
- Optional ONNX embedder: `onnx_embeddinggemma`
- GGUF embedders:
  - `gguf_bge`, model `models/gguf/bge-large/bge-large-en-v1.5.Q4_K_M.gguf`, default port `18181`, mean pooling
  - `gguf_qwen`, model `models/gguf/qwen/Qwen3-Embedding-0.6B-Q4_K_M.gguf`, default port `18182`, last pooling
- GGUF runtime must stay allowlisted:
  - no arbitrary shell commands
  - known `llama-server` binary only
  - known model paths only
  - validated numeric params only
  - stop only processes started by KG Factory

## Existing RAG/KG Assets To Surface

- `backend/kg_databases.json` lists existing KG DB candidates and schema mappings.
- `~/openai-cookbook-kg-rag` is a full bundle:
  - `config/config.json`
  - `config/schema.json`
  - `config/prompts.json`
  - `sources/*.json`
  - `kg/kg.db`
  - `embeddings/vectors.db`
  - `eval/queries.json`
- `~/kg-rag-toolkit` contributes the bundle architecture and scaffold workflow ideas.

## Product Decisions

- Add a new top-level mode: `RAG Studio`.
- First screen is a dense mobile-first pipeline board.
- Stages: Project, Sources, Schema, Chunk, Embed, Graph, Retrieve/Eval.
- V1 can create/load project records, inspect providers/KGs/sources/config, switch RAG provider, and run query tests.
- Runnable ingestion/chunk/embed/graph/eval pipelines are explicitly next cycle.
- New project opens a template picker.
- Load supports `backend/kg_databases.json` plus the OpenAI Cookbook bundle.
- Runtime console is allowlisted and local-admin oriented.

## Verification Commands

```sh
python3 -m py_compile backend/main.py backend/database.py backend/kg_intelligence.py backend/provider_router.py backend/rag_studio.py
cd frontend/knowledge-graph-factory
node node_modules/typescript/bin/tsc --noEmit
npm run build
```

