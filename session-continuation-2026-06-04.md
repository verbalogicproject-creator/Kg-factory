# KG Factory Session Continuation - 2026-06-04

## Current Workspace

Use:

```sh
/data/data/com.termux/files/home/kg-factory
```

The previous continuation context has been archived under `session-context-archive/`.

## Current Running Shape

- Backend runtime is still SQLite via explicit `DATABASE_PATH`.
- Target architecture remains Postgres + pgvector.
- KG Studio V1 is implemented as a mobile-first graph workspace with proposal-gated AI mutations.
- Frontend build works from the Termux home filesystem.

## Changes Since Archive

- `frontend/knowledge-graph-factory/package.json`
  - `dev`, `build`, and `preview` scripts now call `node node_modules/vite/bin/vite.js` directly.
  - This avoids copied/broken `.bin` shims on Termux.

- `backend/main.py`
  - Legacy `google.generativeai` import is optional.
  - Backend starts when only the newer `google.genai` package is installed.
  - Gemini-specific calls currently fall back to local/mock behavior until provider routing is updated.

- `frontend/knowledge-graph-factory/components/Layout.tsx`
  - Mode buttons moved to the top bar.
  - Details panel became a left side drawer with a pull tab.
  - Drawer opens for selected items, gaps, RAG, and AI review.
  - Mobile node selection is click-on/click-off so multiple nodes can remain selected without Shift.

- `frontend/knowledge-graph-factory/index.css`
  - Mobile graph canvas gets the full workspace instead of a permanent bottom panel.
  - Analyze/review buttons are smaller.
  - Drawer now closes fully offscreen; only the pull tab remains visible.

## Verification Completed

```sh
python3 -m py_compile backend/main.py backend/database.py backend/collaboration.py backend/kg_intelligence.py
```

Passed earlier after backend changes.

```sh
cd frontend/knowledge-graph-factory
node node_modules/typescript/bin/tsc --noEmit
npm run build
```

Passed after frontend layout changes.

Backend API smoke checks passed:

- `GET /api/v1/capabilities`
- `GET /api/gaps/analyze`
- `POST /api/rag/query`
- AI proposal create, approve, and cleanup delete flow

## Known Caveats

- `backend/venv` was copied from an x86-64 environment and is not usable in Termux.
- System Python is Python 3.13.
- `google.genai` is installed, but current backend Gemini call sites still use the old `google.generativeai` API shape.
- `pip install -r backend/requirements.txt` attempted to build `grpcio` and was interrupted/abandoned.
- The app currently uses local/mock AI fallback for Gemini-dependent paths when the legacy SDK is absent.
- The repo copy does not appear as a Git worktree from `git status`.

## Next Implementation Cycle Ideas

1. Replace legacy Gemini calls with a provider router using installed `google.genai`.
2. Add OpenAI, Claude, Gemini, and local provider adapters behind one proposal-generation interface.
3. Build the real KG creation wizard:
   - domain seed
   - source text/file import
   - schema strictness
   - initial proposal diff
4. Replace the 3D preview with a real Three.js read-only graph.
5. Add Postgres + pgvector schema and repository layer.
6. Replace keyword RAG scaffold with semantic search plus graph-neighborhood expansion.
7. Harden or remove legacy `/api/query` and direct `/api/command` for production mode.
8. Flesh out workflow/TODO/template panels.
9. Continue mobile UX tuning:
   - verify drawer tab position on real device
   - improve React Flow control placement
   - make selected-node actions easier to reach

## Useful Commands

Backend:

```sh
cd /data/data/com.termux/files/home/kg-factory/backend
DATABASE_PATH="$PWD/master-kg.db" python3 main.py
```

Frontend:

```sh
cd /data/data/com.termux/files/home/kg-factory/frontend/knowledge-graph-factory
npm run dev -- --host 0.0.0.0 --port 3000
```

Verification:

```sh
cd /data/data/com.termux/files/home/kg-factory/frontend/knowledge-graph-factory
node node_modules/typescript/bin/tsc --noEmit
npm run build
```
