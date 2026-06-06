# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

KG Factory is a full-stack knowledge-graph workbench: a FastAPI backend over SQLite KG databases, a Vite/React frontend with a React Flow canvas, and a "RAG Studio" project lifecycle for graph-grounded retrieval bundles. External Claude scripts in `claude_integration/` collaborate with the user in real time via `/api/context`, `/api/chat/claude`, `/api/command`, and `/ws/collaboration`.

## Architecture entrypoint

`docs/architecture/` is the canonical source. Each doc opens with an `ai_card` YAML block (main files, public interfaces, safe edit points, risk areas) — read it before changing a subsystem. Start at `docs/architecture/README.md`.

## Module map

Backend (`backend/`):
- `main.py` — FastAPI routes, Pydantic models, orchestration.
- `database.py` — SQLite access for graph + layout tables.
- `collaboration.py` — context, messages, command queue, WebSocket state.
- `kg_intelligence.py` — gap analysis, graph RAG retrieval, embedding cache.
- `provider_router.py` — embedding providers (local_hash → ONNX → GGUF HTTP → OpenAI/Gemini).
- `rag_studio.py` — RAG project bundles, source import, background runs, GGUF runtime profiles, KG database registry.

Frontend (`frontend/knowledge-graph-factory/`):
- `components/Layout.tsx` — app shell, task routing (Build / Graph / Query / Review / More).
- `components/{GraphView,ChatPanel}.tsx` — canvas and collaboration UI.
- `services/apiClient.ts` — single Axios SDK over `/api`.
- `types.ts` — shared DTOs.

Claude helper CLIs (`claude_integration/`):
- `kg_context.py` — read user's current view, selection, recent messages.
- `kg_execute.py` — send chat and graph mutations via `/api/command`.

## Commands

Backend (defaults: `127.0.0.1:8000`, DB = `backend/master-kg.db`):
```sh
./start-backend.sh                       # default ONNX MiniLM embeddings
./start-backend.sh --gguf-bge            # BGE GGUF runtime at :18181
./start-backend.sh --gguf-qwen           # Qwen3 GGUF runtime at :18182
```

GGUF embedding runtime (separate llama-server process):
```sh
./start-gguf-embeddings.sh --bge         # :18181, mean pooling
./start-gguf-embeddings.sh --qwen        # :18182, last pooling
```

Frontend (defaults: `0.0.0.0:3000`):
```sh
./start-frontend.sh [--screenshot]
cd frontend/knowledge-graph-factory && npm run build
cd frontend/knowledge-graph-factory && node node_modules/typescript/bin/tsc --noEmit
```

Tests (backend must be running):
```sh
./test_backend.sh                        # 20 curl-based API tests
./test_claude_scripts.sh                 # exercises kg_context.py / kg_execute.py
```

## Mutation boundaries

Graph writes are funneled through three paths — do not bypass them from the frontend:

1. **AI Proposal review** — `POST /api/ai/proposals` then `/approve`. Preferred path for AI-generated changes.
2. **`POST /api/command`** — used by `claude_integration/kg_execute.py` and Claude WebSocket flows. Privileged.
3. **Layout persistence** — `/api/positions`, `/api/selections`, `/api/workflows` for non-graph user state.

`POST /api/query` runs raw SQL but is restricted to `SELECT` — diagnostic only.

## Multi-database registry

`backend/kg_databases.json` registers several KG databases with **different SQL schemas**. The `schema_types` map declares per-database table/column names — most use `nodes`/`edges` with `source_id`/`target_id`, but `gemini_cli` uses `from_node`/`to_node`, and `handbooks` renames the tables to `sections`/`relationships`. Code that joins edges to nodes must consult the active database's `schema_type` instead of hard-coding column names. `/api/kg/databases/activate` switches the active DB at runtime.

## Persistence backends

The Postgres+pgvector+G6+SAG cycle (see `.scientifix/plan_20260606T131226.md`) is introducing a second persistence backend alongside SQLite. The runtime selector is:

```
KG_PERSISTENCE_BACKEND=sqlite     # default; legacy DATABASE_PATH
KG_PERSISTENCE_BACKEND=postgres   # reads + writes go to DATABASE_URL
KG_PERSISTENCE_BACKEND=dual       # writes → sqlite; reads → postgres; parity drift logged to events.kind='read_parity_drift'
```

**Schema contract**: `docs/plans/sqlite-schema-inventory.md` declares the canonical column shape both backends share, plus the unified `events` table that absorbs SAG's `audit_log`, the originally-planned `audit_events`, and Phase 6's `read_parity_drift` event type (one table, `kind` discriminator).

**Postgres on Termux**: native pgvector source build SIGILLs on Cortex-A715 during HNSW/ivfflat index builds. The supported path is Ubuntu via proot-distro with apt-installed `postgresql-18-pgvector` — full setup in `docs/plans/termux-postgres-install.md`. Backend connects via TCP loopback (`127.0.0.1:5433`).

**SQLite schema bootstrap**: `backend/database.py:init_graph_schema(db_path)` idempotently creates `nodes`/`edges` tables and indexes. Called from `backend/tests/conftest.py` when `master-kg.db` isn't present (SAG removed the tracked seed). SAG tables are still created by `collaboration.py:_ensure_tables()` / `_ensure_sag_tables()` on `CollaborationManager.__init__`.

## Environment loading order

`backend/main.py` and `backend/database.py` call `load_dotenv()` four times with `override=True` — **last one wins**:

1. `backend/.env`
2. `frontend/knowledge-graph-factory/.env.local`
3. root `.env.local`
4. `backend/.env.local`

Key vars: `DATABASE_PATH`, `DATABASE_URL`, `KG_PERSISTENCE_BACKEND`, `KG_PRIMARY_EMBEDDING_PROFILE`, `CORS_ORIGINS`, `HOST`, `PORT`, `KG_EMBEDDING_PROVIDER`, `KG_GGUF_BGE_EMBED_URL`, `KG_GGUF_QWEN_EMBED_URL`, `GEMINI_API_KEY`, `LLAMA_SERVER`.

See `.env.example` for the canonical list with defaults and inline documentation.

## Conventions

- Always parameterize SQL — never interpolate user values.
- Frontend must call backend through `apiClient.ts` wrappers, not raw axios. Keep DTOs in `types.ts`, not in components.
- API shape change order: Pydantic model → owning backend module → `docs/architecture/backend/api-endpoints.md` → `types.ts` → `apiClient.ts` → `tsc --noEmit` + `npm run build`.
- Commits use Conventional Commits (`feat:`, `chore:`, `fix:`, ...).

## Termux note

Backend Python deps (`onnxruntime`, `tokenizers`) may need `proot-distro` Ubuntu. The GGUF runtime defaults to `LLAMA_SERVER=~/llama.cpp/build/bin/llama-server`.
