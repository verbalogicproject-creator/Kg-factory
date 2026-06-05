# Repository Guidelines

## Project Structure & Module Organization

KG Factory is a full-stack knowledge graph workspace. Backend code lives in `backend/` with `main.py` for FastAPI routes, `database.py` for SQLite access, and `collaboration.py` for chat/context/WebSocket state. Frontend code lives in `frontend/knowledge-graph-factory/` with React components in `components/`, API clients in `services/`, shared types in `types.ts`, and Vite config in `vite.config.ts`. Claude helper CLIs are in `claude_integration/`. Root scripts `test_backend.sh` and `test_claude_scripts.sh` exercise API and integration flows. Project notes and audits are kept as Markdown files at the root.

## Build, Test, and Development Commands

Backend:

```sh
cd backend
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Frontend:

```sh
cd frontend/knowledge-graph-factory
npm install
npm run dev
npm run build
```

Tests:

```sh
./test_backend.sh
./test_claude_scripts.sh
```

The shell tests expect the backend to be running and reachable at the configured API port.

## Coding Style & Naming Conventions

Python uses 4-space indentation, type hints where useful, and small module-level functions for database operations. Keep SQL parameterized; never interpolate user values. React/TypeScript uses functional components, `PascalCase` component filenames, and `camelCase` functions/variables. Keep API DTO shapes aligned with `types.ts` and `services/apiClient.ts`.

## Testing Guidelines

Run `npm run build` after frontend changes. Run backend shell tests after API, database, or collaboration changes. For command or context workflow changes, run `test_claude_scripts.sh`. Add focused tests or curl checks for new endpoints, especially mutation paths.

## Commit & Pull Request Guidelines

Recent history uses Conventional Commit-style messages, for example `feat: ...` and `chore: ...`. Keep commits short and scoped. Pull requests should include a summary, changed backend/frontend surfaces, test results, and screenshots for UI changes. Call out database migrations, port changes, or environment requirements explicitly.

## Security & Configuration Tips

Do not commit real API keys. Configure database paths and CORS through `backend/.env`. Be careful with `/api/command` and `/api/query`; these are powerful graph/database interfaces and should stay constrained. In Termux, backend Python dependencies may require Ubuntu via `proot-distro`.
