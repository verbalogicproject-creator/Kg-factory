# KG Factory Session Continuation

## Current State Snapshot

The project was copied from the external-storage path into:

```sh
/data/data/com.termux/files/home/kg-factory
```

Use this copied path for the next session. The old external-storage path could not run the full frontend build because Termux/Android could not `dlopen` Rollup native modules from `/storage/emulated/0`.

Current implementation status:

- Backend has a new KG Studio V1 intelligence layer.
- Frontend has a new mobile-first KG Studio shell.
- AI-assisted graph edits now create proposals for user approval instead of directly mutating the graph.
- SQLite is still the current runtime bridge, but the documented target architecture is Postgres + pgvector.
- `KG-STUDIO-V1-IMPLEMENTATION.md` documents what was implemented and the next slices.

## Important Files Changed

- `backend/kg_intelligence.py`
  - New graph-intelligence service module.
  - Creates support tables:
    - `ai_proposals`
    - `audit_events`
    - `rag_sources`
    - `kg_templates`
    - `kg_todos`
  - Implements:
    - `ensure_intelligence_tables`
    - `analyze_gaps`
    - `rag_query`
    - proposal create/list/approve/reject
    - audit event writes

- `backend/main.py`
  - Imports `kg_intelligence`.
  - Adds Pydantic request models for RAG and proposals.
  - Adds endpoints:
    - `GET /api/v1/capabilities`
    - `GET /api/gaps/analyze`
    - `POST /api/rag/query`
    - `GET /api/ai/proposals`
    - `POST /api/ai/proposals`
    - `POST /api/ai/proposals/{proposal_id}/approve`
    - `POST /api/ai/proposals/{proposal_id}/reject`
  - Startup now calls `intelligence.ensure_intelligence_tables()`.

- `frontend/knowledge-graph-factory/components/Layout.tsx`
  - Replaced old split graph/chat layout with KG Studio shell.
  - Modes:
    - Edit
    - 3D
    - Gaps
    - RAG
    - Workflows
    - AI
  - Uses mobile-first layout with graph canvas and bottom/side panel.

- `frontend/knowledge-graph-factory/index.css`
  - New design-token CSS.
  - Distinct high-contrast editorial/utility visual direction.
  - Responsive mobile-first layout.

- `frontend/knowledge-graph-factory/components/GraphView.tsx`
  - Deterministic fallback positions instead of random positions.
  - Updated visual styling.
  - Supports `reloadKey` to refresh after approved proposals.

- `frontend/knowledge-graph-factory/components/ChatPanel.tsx`
  - Edge suggestions now create proposals.
  - UI label changed from `Create Edge` to `Propose Edge`.

- `frontend/knowledge-graph-factory/services/apiClient.ts`
  - New client functions:
    - `fetchCapabilities`
    - `analyzeGaps`
    - `queryRag`
    - `fetchAiProposals`
    - `approveAiProposal`
    - `rejectAiProposal`
  - `createEdge` now creates an AI proposal rather than calling `/api/command`.

- `frontend/knowledge-graph-factory/types.ts`
  - Added:
    - `GapItem`
    - `GapReport`
    - `RagResult`
    - `AiProposal`

- `frontend/knowledge-graph-factory/App.tsx`
  - Imports `index.css`.
  - Uses `.kg-app`.

- `frontend/knowledge-graph-factory/index.html`
  - Adds Google Fonts:
    - Fraunces
    - IBM Plex Sans

- `KG-STUDIO-V1-IMPLEMENTATION.md`
  - Records the implemented V1 slice and next backend/frontend slices.

## Verification Already Done

From the old location:

```sh
python3 -m py_compile backend/main.py backend/database.py backend/collaboration.py backend/kg_intelligence.py
```

Passed.

```sh
node node_modules/typescript/bin/tsc --noEmit
```

Passed.

Backend smoke test passed when using an explicit DB path:

```sh
DATABASE_PATH=backend/master-kg.db python3 - <<'PY'
import sys
sys.path.insert(0, 'backend')
import kg_intelligence as ki
ki.ensure_intelligence_tables()
report = ki.analyze_gaps(limit=3)
rag = ki.rag_query('graph architecture', limit=2)
print({'gaps': report['summary']['gaps'], 'rag_matches': rag['coverage']['matched_nodes']})
PY
```

Observed output:

```py
{'gaps': 3, 'rag_matches': 1}
```

Full frontend build was blocked only by the external-storage native module issue:

- `npm run build` resolved a global unrelated `/data/data/com.termux/files/usr/bin/vite`.
- Direct local Vite invocation failed because Rollup native module could not be loaded from `/storage/emulated/0`.
- This should be fixed by working in `~/kg-factory`.

## First Commands For Next Session

Start in the copied repo:

```sh
cd ~/kg-factory
```

Check AGENTS instructions:

```sh
sed -n '1,220p' AGENTS.md
```

Set a stable database path for backend work:

```sh
export DATABASE_PATH="$PWD/backend/master-kg.db"
```

Run backend syntax check:

```sh
python3 -m py_compile backend/main.py backend/database.py backend/collaboration.py backend/kg_intelligence.py
```

Run backend smoke:

```sh
DATABASE_PATH=backend/master-kg.db python3 - <<'PY'
import sys
sys.path.insert(0, 'backend')
import kg_intelligence as ki
ki.ensure_intelligence_tables()
print(ki.analyze_gaps(limit=3)['summary'])
print(ki.rag_query('graph architecture', limit=2)['coverage'])
PY
```

Refresh dependencies on the home filesystem:

```sh
cd frontend/knowledge-graph-factory
npm install
```

Run TypeScript:

```sh
node node_modules/typescript/bin/tsc --noEmit
```

Run local Vite build directly if `npm run build` still resolves the wrong global binary:

```sh
node node_modules/vite/bin/vite.js build
```

If build passes, start servers:

```sh
cd ~/kg-factory/backend
DATABASE_PATH="$PWD/master-kg.db" python main.py
```

In another shell:

```sh
cd ~/kg-factory/frontend/knowledge-graph-factory
node node_modules/vite/bin/vite.js --host 0.0.0.0 --port 3000
```

## Important Product Decisions Locked

- Rebuild posture: reuse concepts, not incremental patch-only and not total blank-slate.
- Primary user: you + AI agents.
- Primary goal: graph intelligence.
- UI: mobile-first graph studio.
- Storage target: Postgres + pgvector.
- Current runtime: SQLite bridge until Postgres repositories/migrations are added.
- Graph rendering target:
  - 2D editor for mutation.
  - 3D read-only exploration for v1.
- AI provider strategy: provider router for OpenAI, Claude, Gemini, and local adapters.
- AI mutation authority: suggest then approve.
- KG creation flow: guided wizard plus freeform canvas/chat.
- First-class input sources: text, files, chat, existing KG/DB import.
- Gaps and RAG pipelines are first-class product areas.

## Next Implementation Priorities

1. Verify build in `~/kg-factory`.
2. Fix any TypeScript/Vite issues that only appear during bundling.
3. Run backend and frontend together.
4. Test UI flows:
   - Graph renders.
   - Gaps panel runs.
   - RAG panel returns citations.
   - Chat edge suggestion creates proposal.
   - AI panel approves proposal and graph reloads.
5. Add real KG creation wizard.
6. Replace 3D preview with real Three.js read-only graph.
7. Add Postgres + pgvector schema and repository layer.
8. Replace SQLite RAG scaffold with semantic search plus graph-neighborhood expansion.
9. Add provider-router proposal generation.
10. Lock or remove legacy `/api/query` and direct `/api/command` for production mode.

## Known Caveats

- The copied repo may include `__pycache__`, DB files, and `node_modules`; do not treat them as source.
- `backend/database.py` still uses a relative default DB path. Prefer explicit `DATABASE_PATH`.
- `kg_intelligence.approve_proposal` relies on existing `database.create_node/create_edge` schemas, which are still legacy SQLite-shaped.
- `create_edge` requires an edge `id`; `kg_intelligence.approve_proposal` auto-generates one if missing.
- RAG is currently keyword-based over graph nodes; pgvector is not implemented yet.
- 3D mode is currently a visual preview, not a real Three.js graph.
- The old `ChatPanel` still has legacy styling and Gemini-specific suggestion logic; it now routes accepted suggestions through proposals.

## Suggested Opening Prompt For New Session

```text
We are continuing KG Factory in ~/kg-factory. Read AGENTS.md and session-continuation.md first. Verify the build now that the repo is on the Termux home filesystem, then fix any build/runtime issues. Do not restart from the old /storage/emulated path. Continue from the KG Studio V1 implementation slice: proposal-gated AI mutations, gaps/RAG endpoints, mobile-first graph studio shell, and Postgres/pgvector as target architecture.
```
