# Postgres + pgvector + G6 Upgrade — Implementation Plan

## Context

KG Factory is moving from `SQLite + React Flow + hybrid (semantic + lexical) RAG` to `Postgres + pgvector + G6 visual workbench + semantic Graph-RAG`. This is one integrated cycle: persistence, retrieval, and visualization evolve together so the UI renders graph intelligence the backend computes, not heuristics the browser invents.

This plan lands in **13 atomic commits** distributed across 10 phases. Each commit leaves the worktree buildable; each phase has a clear sequencing rationale and a verification step. The shape mirrors the SAG plan (`jiggly-splashing-cupcake.md`): preparation first, schema before code that reads it, dual-emit during transitions, producers before consumers.

The four architecture-bigger-picture concerns directed at the embedder/pipeline (dual embedding paths, silent provider fallback, hand-tuned score formula, byte-window chunker) are folded into Phases 3 and 8 by name.

The known container-sizing bugs in `Layout.tsx` around line 495 (host `<div className="kg-canvas">`) and the mobile `safe-area-inset-bottom` issue under the bottom nav are deferred to Phase 6 where they belong — the fix lives in the shared host container so G6 inherits the same parent.

---

## Sequencing Principles

1. **Schema before code that reads it.** Alembic baseline + the first migration land before any repository function calls Postgres.
2. **Dual-read during transition.** A backend config flag (`KG_PERSISTENCE_BACKEND={sqlite,postgres,dual}`) switches the active path. `dual` runs both for parity testing; `postgres` retires SQLite reads.
3. **Producer before consumer.** Embeddings stored before retrieval flips to vector search. `/api/graph/view` shipped before G6 starts consuming it. Analytics overlays computed before the frontend renders them.
4. **Additive frontend types only.** `GraphViewResponse` and friends ship as new exports; nothing in `apiClient.ts` callers changes shape.
5. **Mutation boundary unchanged.** `/api/command` is not expanded. Pipeline output still passes through `intelligence.create_proposal` → `/api/ai/proposals/{id}/approve`.
6. **Multi-database registry preserved.** The Postgres import iterates `kg_databases.json` entries and consults `schema_types` per source DB; `from_node/to_node` and `sections/relationships` are mapped, not assumed.

---

## Phase 0 — Preparation (1 commit)

### Commit 1: `chore(plan): document SQLite schema variants and add DATABASE_URL config skeleton`

**Goal.** Capture the inventory of current SQLite schemas, register `DATABASE_URL` as a config var without making Postgres mandatory, and update the NPS state to mark the upgrade `in_progress`.

**Files to create/modify** (all absolute paths under `/data/data/com.termux/files/home/kg-factory/`):

- **create** `docs/plans/postgres-pgvector-g6-upgrade-implementation-plan.md` — this plan.
- **create** `docs/plans/sqlite-schema-inventory.md` — per-database fields-per-table inventory for `standard`, `gemini_cli`, `web_components`, `handbooks`. Source the column maps from `backend/kg_databases.json` `schema_types` block and the actual `nodes`/`edges`/`sections`/`relationships` schemas in each `.db` file (run `PRAGMA table_info` in a one-off sqlite session and paste into the doc).
- **modify** `.nps/state.yaml` — move the line `"Migration of backend persistence from SQLite to Postgres + pgvector ..."` from `planned:` into a new `in_progress:` section; add a `last_updated` bump. Add a `planned:` entry that retires React Flow once G6 stabilizes.
- **modify** `backend/.env.example` (create if absent) — add `DATABASE_URL=` (commented), `KG_PERSISTENCE_BACKEND=sqlite`, `KG_PRIMARY_EMBEDDING_PROFILE=onnx_minilm`. Document the four-env load order verbatim.
- **modify** `CLAUDE.md` — under `Environment loading order`, append the three new vars; under `Multi-database registry`, add a one-liner: "During the Postgres migration cycle these schemas are mapped per-source in `backend/import_sqlite_to_postgres.py`; see `docs/plans/`."
- **modify** `docs/architecture/backend/database.md` — under `risk_areas` add `"multi-schema import mapping must be updated for Postgres migration"`; bump `last_verified`.

**Sequencing rationale.** No code reads `DATABASE_URL` yet, so adding the var is safe. The schema inventory is the contract every later migration depends on; capturing it once prevents drift discoveries in Phase 2.

**Migrations.** None.

**Dual-emit / dual-read rules.** Not yet active. `KG_PERSISTENCE_BACKEND=sqlite` is the default.

**Verification.**
```sh
python3 -m py_compile backend/main.py backend/database.py
cd frontend/knowledge-graph-factory && node node_modules/typescript/bin/tsc --noEmit
# Manual: confirm `.nps/state.yaml` still parses as YAML.
python3 -c "import yaml, pathlib; yaml.safe_load(pathlib.Path('.nps/state.yaml').read_text())"
```

**Commit message.** `chore(plan): document SQLite schema variants and reserve DATABASE_URL config`

---

## Phase 0.5 — Pytest scaffold (1 commit)

### Commit 2: `chore(tests): scaffold pytest harness with TestClient + tmp_db + tmp_postgres fixtures`

**Goal.** Stand up `backend/tests/` so every later phase has somewhere to land assertions. Backend on `main` is shell-tested only (`test_backend.sh`), and the upcoming work needs structural unit + integration tests for migrations, repositories, and dual-read parity.

**Files to create/modify.**

- **create** `backend/tests/__init__.py`
- **create** `backend/tests/conftest.py` — exports:
  - `client` fixture wrapping `TestClient(app)` with `DATABASE_PATH` set to a tmp `.db` *before* `from main import app` evaluates;
  - `tmp_db` fixture (SQLite, schema bootstrapped via `intelligence.ensure_intelligence_tables()` and a hand-rolled `nodes`/`edges` create);
  - `tmp_postgres` fixture (lazy: tries `DATABASE_URL` env, otherwise skips with reason "no Postgres in test env" — keeps Termux happy when only SQLite is available);
  - `embed_provider_stub` fixture returning a deterministic 384-dim vector regardless of text (so Phase 3 tests are fast and provider-independent).
- **create** `backend/tests/test_smoke.py` — asserts `GET /api/stats` returns 200 against the existing endpoint.
- **modify** `backend/requirements.txt` — append `pytest`, `pytest-asyncio`, `httpx`, `psycopg[binary]>=3.1`, `pgvector>=0.2.5`, `SQLAlchemy>=2.0`, `alembic>=1.13`, `networkx>=3.2`.
- **modify** `test_backend.sh` — at the bottom, append `python3 -m pytest backend/tests -q || true` (non-fatal until Phase 9 so the curl suite keeps green during the cycle).

**Sequencing rationale.** Tests must precede the migrations they verify. The SAG plan put pytest as Stage 0 for the same reason. Doing both `tmp_db` and `tmp_postgres` here lets every phase pick the right fixture without re-scaffolding.

**Migrations.** None.

**Dual-emit / dual-read rules.** Not yet active.

**Verification.**
```sh
cd /data/data/com.termux/files/home/kg-factory
python3 -m pytest backend/tests -q
# Expect: 1 passed (smoke). Postgres-specific test marked skipped if DATABASE_URL absent.
```
Manual smoke: confirm `psycopg[binary]` actually installs on Termux. If wheels fail, document a `proot-distro` fallback in `docs/plans/postgres-pgvector-g6-upgrade-implementation-plan.md` ("Termux Notes") and have the implementer install via Ubuntu proot. **Cross-cutting decision row added: "Termux Postgres client install path".**

**Commit message.** `chore(tests): scaffold pytest harness with TestClient and tmp_db/tmp_postgres fixtures`

---

## Phase 1 — Postgres foundation (2 commits)

### Commit 3: `feat(db): add Postgres connection module, Alembic baseline, and graph/embedding schema`

**Goal.** Stand up the Postgres connection plumbing, register Alembic, and create the core schema in one migration so later commits get a clean target.

**Files to create/modify.**

- **create** `backend/db_postgres.py` — exports:
  - `engine` lazy-built from `DATABASE_URL` via SQLAlchemy 2.0;
  - `get_pg_connection()` context manager returning a psycopg connection;
  - `is_available()` that returns `False` if `DATABASE_URL` unset (so the app boots on SQLite alone);
  - `register_pgvector()` calling `pgvector.psycopg.register_vector()` per connection.
- **create** `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_baseline.py`.
- **migration `0001_baseline.py`** creates:
  - `graphs (id text pk, name text, schema_type text, source_db_path text, created_at timestamptz)`
  - `nodes (id text, graph_id text fk, type text, name text, description text, complexity text, syntax text, doc_reference text, json_fields jsonb, created_at timestamptz, updated_at timestamptz, pk (graph_id, id))`
  - `edges (id text, graph_id text fk, from_node text, to_node text, type text, weight real, confidence real, description text, synergy text, examples jsonb, conditions jsonb, impact text, anti_pattern text, created_at timestamptz, updated_at timestamptz, pk (graph_id, id))`
  - `sources (id text pk, graph_id text fk, title text, content text, source_type text, metadata jsonb, created_at timestamptz)`
  - `chunks (id text pk, source_id text fk, graph_id text fk, chunk_index int, text text, metadata jsonb, content_hash text, created_at timestamptz)`
  - `architecture_docs (id text pk, doc_id text unique, kind text, audience jsonb, status text, owner_area text, main_files jsonb, public_interfaces jsonb, provides jsonb, depends_on jsonb, safe_edit_points jsonb, risk_areas jsonb, graph_rag_entities jsonb, last_verified date, source_path text, embedding_profile text, dimensions int, created_at timestamptz, updated_at timestamptz)` — fields cover **both** open-decision branches in Phase 8 (frozen-shape or shape-plus-hints).
  - `embeddings (id bigserial pk, provider_id text, model_id text, purpose text, dimension int, entity_kind text, entity_id text, content_hash text, vector vector(384), updated_at timestamptz, unique (provider_id, model_id, entity_kind, entity_id))` — single primary indexed column at 384-dim for `onnx_minilm`. Non-primary profiles spill to a sibling table in Phase 3.
  - `proposals (id text pk, title, intent, status, provider, confidence, patches jsonb, affected_nodes jsonb, provenance jsonb, validation jsonb, created_at, reviewed_at, reviewer, result jsonb)`
  - `proposal_patches (id bigserial pk, proposal_id text fk, op text, type text, payload jsonb)` — splits the JSON blob for queryable review.
  - `audit_events (id text pk, event_type, actor, target_type, target_id, payload jsonb, created_at)`
  - `positions (graph_id text, node_id text, x real, y real, updated_at, pk (graph_id, node_id))`
  - `selections (id bigserial pk, name text, description text, node_ids jsonb, created_at)`
  - `workflows (id bigserial pk, name text, steps jsonb, created_at)`
  - `imports (id text pk, source_db_path text, schema_type text, status text, summary jsonb, started_at, finished_at)`
- **Indexes.**
  - `CREATE INDEX embeddings_vector_ivfflat ON embeddings USING ivfflat (vector vector_cosine_ops) WITH (lists = 100) WHERE dimension = 384;`
  - `CREATE INDEX embeddings_entity ON embeddings (entity_kind, entity_id);`
  - `CREATE INDEX edges_from ON edges (graph_id, from_node);`
  - `CREATE INDEX edges_to ON edges (graph_id, to_node);`
  - **Index choice.** Start with `ivfflat` because pgvector ships it as the default and it builds fast on small data; revisit `hnsw` in Phase 9 if recall/latency at ~50k vectors warrants. (Cross-cutting decision row.)
- **modify** `backend/main.py` — at startup, after `rag_studio.ensure_tables()` (find by grep `ensure_tables`), call `db_postgres.is_available() and run_alembic_upgrade_head()` (helper added in `db_postgres.py`). Failing alembic upgrade logs a warning and the app stays on SQLite. **Phase 1 does not flip any reads.**
- **modify** `.gitignore` — add `backend/alembic/versions/*.pyc`, `backend/.alembic-cache/`.
- **create** `backend/tests/test_migrations.py` — runs alembic against `tmp_postgres`, asserts `nodes`, `edges`, `embeddings`, `architecture_docs` tables exist, asserts `vector` extension installed, asserts ivfflat index reachable via `pg_indexes`.

**Sequencing rationale.** Alembic must land before any repository function. Embeddings table must exist before Phase 3 starts emitting. `architecture_docs` is included now (even though Phase 8 fills it) so Phase 3's embed-anything-with-text loop can already reach for it.

**Migrations.** `0001_baseline` — described above.

**Dual-emit / dual-read rules.** `KG_PERSISTENCE_BACKEND=sqlite` still default. SQLite remains authoritative.

**Verification.**
```sh
python3 -m py_compile backend/db_postgres.py backend/main.py
DATABASE_URL=postgresql://localhost/kgf_test alembic -c backend/alembic.ini upgrade head
python3 -m pytest backend/tests/test_migrations.py -q   # skipped if no DATABASE_URL
```
Manual: in psql, `\d embeddings`, confirm `vector(384)` and the ivfflat index. If alembic itself fails to install on Termux (the open decision), drop to a hand-rolled SQL migration runner stored under `backend/migrations/sql/0001_baseline.sql` invoked from `db_postgres.py`. **Cross-cutting decision row: "Alembic fallback".**

**Commit message.** `feat(db): add Postgres connection module, Alembic baseline, and core graph/embedding schema`

---

### Commit 4: `feat(db): add Postgres repository functions mirroring database.py reads`

**Goal.** Surface `get_nodes`, `get_node_by_id`, `get_node_relationships`, `get_edges`, `get_edge_by_id`, `search_nodes`, `get_stats`, and `get_or_create_embedding_pg` in a new module so Phase 2 can dual-read without touching call sites.

**Files to create/modify.**

- **create** `backend/repository_pg.py` — every function from `backend/database.py` (lines 44–476) reproduced against Postgres with identical return shapes (dict/Row/list-of-dict). The JSON field parsing in `database.row_to_dict` is replicated. Returns must compare deep-equal to SQLite returns for the same inputs (Phase 2 will assert this).
- **create** `backend/embedding_repo_pg.py` — exports `upsert_embedding(provider_id, model_id, purpose, entity_kind, entity_id, dimension, content_hash, vector)` and `fetch_similar(query_vector, dimension, kinds, limit)`. The `fetch_similar` query is:
  ```sql
  SELECT entity_kind, entity_id, 1 - (vector <=> %s) AS similarity
  FROM embeddings
  WHERE dimension = %s AND entity_kind = ANY(%s)
  ORDER BY vector <=> %s
  LIMIT %s
  ```
- **modify** `backend/tests/conftest.py` — `tmp_postgres` fixture now also runs alembic upgrade and seeds a tiny 3-node / 2-edge `graphs` row so repository tests have data.
- **create** `backend/tests/test_repository_pg.py` — asserts shape-parity for `get_nodes`, `get_edges`, `get_stats` between the SQLite seed (loaded into tmp_db) and a hand-seeded Postgres mirror.

**Sequencing rationale.** Repository functions exist before the import script (Commit 5) calls them as targets. Tests assert shape-parity now so the dual-read switch in Phase 2 has a guarantee.

**Migrations.** None new.

**Dual-emit / dual-read rules.** No reads flipped yet. Repository module exists but is unused by `main.py`.

**Verification.**
```sh
python3 -m py_compile backend/repository_pg.py backend/embedding_repo_pg.py
python3 -m pytest backend/tests/test_repository_pg.py -q
```

**Commit message.** `feat(db): add Postgres repository and embedding-store modules with read-path parity tests`

---

## Phase 2 — SQLite → Postgres import + dual-read (2 commits)

### Commit 5: `feat(db): add SQLite-to-Postgres import script honoring multi-schema registry`

**Goal.** One CLI that iterates `backend/kg_databases.json` and copies each registered database into Postgres, mapping `from_node/to_node` and `sections/relationships` along the way. Writes an `imports` row per source.

**Files to create/modify.**

- **create** `backend/import_sqlite_to_postgres.py` — CLI:
  - `python backend/import_sqlite_to_postgres.py --all` imports every entry in `kg_databases.json`.
  - `python backend/import_sqlite_to_postgres.py --db <id>` imports one.
  - For each DB, reads `schema_type`, looks up the column map in `kg_databases.json["schema_types"]`, and emits canonical-shape inserts into `nodes`/`edges` with `graph_id = <db id>`.
  - **Mapping rules:**
    - `standard` / `web_components` → `edges.source_id → from_node`, `edges.target_id → to_node`.
    - `gemini_cli` → straight copy.
    - `handbooks` → `sections → nodes`, `relationships → edges`, `source_id → from_node`, `target_id → to_node`.
  - JSON fields (`behaviors`, `examples`, etc.) re-serialized into `jsonb`.
  - Upsert by `(graph_id, id)` so re-running is idempotent.
  - Writes `imports` row with `summary = {nodes: N, edges: M, sources: K}`.
- **create** `backend/tests/test_import.py` — builds a tmp_db with each schema variant in turn, runs the import against `tmp_postgres`, asserts node/edge counts round-trip and `from_node/to_node` always populate.
- **modify** `docs/architecture/backend/database.md` — add an `## Import to Postgres` section pointing at the script.

**Sequencing rationale.** The import has to land before the dual-read switch can be exercised. The four-schema mapping is the highest-risk piece of the cycle; doing it as its own commit isolates failures.

**Migrations.** None new.

**Dual-emit / dual-read rules.** Still SQLite-only at runtime; the import is a manual operator step.

**Verification.**
```sh
python3 -m py_compile backend/import_sqlite_to_postgres.py
python3 -m pytest backend/tests/test_import.py -q
# Manual smoke: with a real Postgres available,
DATABASE_URL=postgresql://localhost/kgf python3 backend/import_sqlite_to_postgres.py --all
# then verify counts in psql match each .db's stats block in kg_databases.json.
```

**Commit message.** `feat(db): add SQLite-to-Postgres import handling standard, gemini_cli, web_components, and handbooks schemas`

---

### Commit 6: `feat(db): wire dual-read backend switch behind KG_PERSISTENCE_BACKEND`

**Goal.** Route `/api/nodes`, `/api/nodes/{id}`, `/api/nodes/{id}/relationships`, `/api/edges`, `/api/edges/{id}`, `/api/search`, `/api/stats` through a router module that dispatches by `KG_PERSISTENCE_BACKEND ∈ {sqlite, postgres, dual}`. In `dual` mode both backends are queried and a diff is logged to a parity audit table when results disagree (does **not** fail the request).

**Files to create/modify.**

- **create** `backend/repository_router.py` — small façade that re-exports the union of `database.py` + `repository_pg.py` functions, dispatching via the env var. `dual` mode wraps both calls in a thread and logs `{endpoint, sqlite_count, pg_count, drift}` to `audit_events` (event_type `read_parity_drift`).
- **modify** `backend/main.py` — replace `import database as db` inside the affected route handlers (lines 243, 269, 283, 309, 330, 346, 412) with `import repository_router as db`. Other modules (`kg_intelligence.py`, `rag_studio.py`) keep importing `database` directly for now; they get migrated in their own phases.
- **modify** `backend/tests/conftest.py` — add a parametrized `backend_mode` fixture (sqlite/postgres/dual) so route tests can iterate.
- **create** `backend/tests/test_dual_read_parity.py` — for each affected route, hits it under each backend mode and asserts identical JSON.
- **modify** `docs/architecture/backend/api-endpoints.md` — note the new env switch under `risk_areas`.

**Sequencing rationale.** Once Phase 1+2 land, the read paths can switch without changing the frontend contract. This is the first commit where Postgres can serve a live request, but SQLite remains the default until the operator opts in.

**Migrations.** None new.

**Dual-emit / dual-read rules.**
- Stays on SQLite: `kg_intelligence.py`, `rag_studio.py`, `collaboration.py`, `claude_integration/`, every write path. (Writes still go to SQLite this phase.)
- Flips to router: graph read endpoints listed above.
- SQLite reads can be retired after Phase 4 ships and parity has been observed in `dual` mode in production for at least one day. The decision lives in Phase 9.

**Verification.**
```sh
python3 -m py_compile backend/repository_router.py backend/main.py
KG_PERSISTENCE_BACKEND=sqlite ./test_backend.sh
KG_PERSISTENCE_BACKEND=postgres DATABASE_URL=postgresql://localhost/kgf ./test_backend.sh   # after import
KG_PERSISTENCE_BACKEND=dual    DATABASE_URL=postgresql://localhost/kgf python3 -m pytest backend/tests/test_dual_read_parity.py -q
cd frontend/knowledge-graph-factory && node node_modules/typescript/bin/tsc --noEmit
# Manual: open the frontend in postgres mode, confirm Graph task still renders.
```

**Commit message.** `feat(db): route graph reads via KG_PERSISTENCE_BACKEND switch with dual-read parity logging`

---

## Phase 3 — pgvector retrieval (1 commit)

### Commit 7: `feat(rag): replace rag_query internals with pgvector retrieval and unified embedding store`

**Goal.** Replace `kg_intelligence.rag_query` internals with pgvector semantic retrieval over nodes, edges, sources, chunks, and architecture docs. Resolve the **dual embedding paths** (chunks-in-JSON vs. nodes-in-rag_embeddings) by writing all vectors through `embedding_repo_pg.upsert_embedding`. Surface the **silent provider fallback** in the response (`coverage.embedding_provider_chain`). Move the **hand-tuned `semantic * 8.0 + lexical` formula** behind a documented constant. Address **byte-window chunking** for code/source chunks already produced by `rag_studio` by hashing-and-storing them.

**Files to create/modify.**

- **modify** `backend/kg_intelligence.py`:
  - `rag_query` (line 403–578): replace the per-node embed-and-score loop with a single `embedding_repo_pg.fetch_similar(query_vector, 384, kinds=['node','source','chunk','architecture_doc'], limit=limit*3)` call. Re-rank candidates via the documented formula constants (`SEMANTIC_WEIGHT = 8.0`, `EXPANSION_WEIGHT_ANCHOR = 0.35`, `EXPANSION_WEIGHT_EDGE = 0.5`) moved to module-top and named.
  - Implement a **deduplication / MMR-lite step** before returning top-K: drop candidates whose `content_hash` already appears in the result set. (Item 7 of the architecture-bigger-picture honest read.)
  - `coverage` block gains: `embedding_provider_chain: [primary, fallback1, ...]`, `embedding_profile`, `retrieval_path: "pgvector_ivfflat"`, `overlay_node_ids` (primary), `overlay_expanded_ids` (expanded), `overlay_edge_ids` (relationship context) — the last three feed Phase 5's overlays directly. **No existing `RagResult` field is removed.**
  - Add an `embed_and_store_all(provider)` helper that walks `nodes`, `edges`, `sources`, `chunks`, `architecture_docs` and upserts vectors. Skips entities whose `content_hash` already matches stored.
- **modify** `backend/rag_studio.py`:
  - `run_pipeline_worker` (line 856–951): after the `provider.embed(...)` call (line 888), call `embedding_repo_pg.upsert_embedding` for each chunk in addition to the existing JSON dump. The JSON dump is retained for one cycle (Phase 9 decides its fate).
  - `chunk_text` (line 634): leave behavior unchanged for non-markdown sources; Phase 8 introduces the markdown-aware path. This phase fixes only the storage split, not the chunking strategy.
- **modify** `backend/provider_router.py`: add `get_embedding_provider_chain(requested)` returning `[primary, fallback, fallback]` so `rag_query` can declare the chain it tried instead of silently swallowing failures. Add `EmbeddingProvider.last_used_provider_id` written on every `embed_one`/`embed` so the chain reflects reality.
- **create** `backend/cli_embed_corpus.py` — CLI: `python backend/cli_embed_corpus.py --kinds node,edge,source,chunk,architecture_doc` calls `intelligence.embed_and_store_all`. Operator runs once after each `import_sqlite_to_postgres` and after each `docs/architecture/` edit (until automated in Phase 8).
- **modify** `frontend/knowledge-graph-factory/types.ts` — extend `RagResult.coverage` with `embedding_provider_chain?: string[]`, `embedding_profile?: string`, `retrieval_path?: string`, `overlay_node_ids?: string[]`, `overlay_expanded_ids?: string[]`, `overlay_edge_ids?: string[]`. **All additive.**
- **modify** `frontend/knowledge-graph-factory/services/apiClient.ts` — no signature changes; the existing `queryRag` already returns `RagResult` and TypeScript will pick up the new optional fields.
- **create** `backend/tests/test_rag_pgvector.py` — seeds 5 nodes + 10 edges + 3 chunks into tmp_postgres, embeds with `embed_provider_stub`, asserts `rag_query("foo")` returns coverage with `retrieval_path == "pgvector_ivfflat"` and `embedding_provider_chain == ["stub"]`.

**Sequencing rationale.** Vector retrieval depends on Phase 1's `embeddings` table and Phase 2's import. Surfacing the provider chain in the response is decoupled from the visual contract but lands here so Phase 4's analytics can already attach overlay metadata to a known-good result shape.

**Migrations.** None new. The `embeddings(vector vector(384))` column from `0001` is the target.

**Dual-emit / dual-read rules.**
- `rag_query` flips to Postgres-only **iff** `DATABASE_URL` is set and `KG_PERSISTENCE_BACKEND != sqlite`. SQLite fallback path: if Postgres unavailable, log a one-line warning and fall through to the legacy `rag_embeddings`-based path (preserved as `_rag_query_sqlite_legacy` in the same file). **Cross-cutting decision row: "Postgres unavailable at startup".**
- Pipeline embeddings dual-emit: JSON-on-disk **and** `embeddings` table for one cycle.

**Verification.**
```sh
python3 -m py_compile backend/kg_intelligence.py backend/rag_studio.py backend/provider_router.py
python3 -m pytest backend/tests/test_rag_pgvector.py -q
DATABASE_URL=postgresql://localhost/kgf python3 backend/cli_embed_corpus.py --kinds node,edge,source
# Manual: in frontend, run RAG query, confirm new coverage fields appear in DevTools network response.
```

**Commit message.** `feat(rag): replace rag_query with pgvector retrieval, expose provider chain, dedup top-K`

---

## Phase 4 — Graph analytics service (1 commit)

### Commit 8: `feat(graph): add NetworkX analytics service for centrality, components, communities, orphans`

**Goal.** Compute graph analytics (degree, betweenness/closeness centrality, weakly-connected components, Louvain communities, orphan/thin nodes, gap density) in a backend service so overlays come from the backend, not the browser.

**Files to create/modify.**

- **create** `backend/graph_analytics.py` — exports:
  - `build_networkx_graph(graph_id)` — pulls nodes+edges via `repository_router`, builds a `networkx.DiGraph`.
  - `compute_metrics(graph_id, include=['degree','centrality','components','communities','orphans'])` — returns `{node_metrics: {id: {degree, in_degree, out_degree, betweenness}}, components: [[ids]], communities: [{id, members}], orphans: [ids], summary: {density, n_components}}`. Communities via `networkx.community.louvain_communities` (NetworkX 3.2+).
  - `analytics_cache_get/set(graph_id, key)` — in-process TTL cache (5 min) so `/api/graph/view` doesn't recompute per request.
- **modify** `backend/kg_intelligence.py` — `analyze_gaps` (line 135–240) keeps its current shape but its `gaps` items gain a `community_id` field sourced from `graph_analytics.compute_metrics`. (Additive, won't break the existing UI.)
- **create** `backend/tests/test_graph_analytics.py` — uses a tiny 6-node Karate-club-style fixture, asserts components count, asserts Louvain produces ≥1 community, asserts orphan list matches expectations.

**Sequencing rationale.** Analytics is pure compute over Phase 2's data; it has no dependency on Phase 3. Landing it before Phase 5 lets the visualization endpoint expose overlay metadata in its first version.

**Migrations.** None.

**Dual-emit / dual-read rules.** Analytics reads via `repository_router`, so it inherits whatever `KG_PERSISTENCE_BACKEND` says.

**Verification.**
```sh
python3 -m py_compile backend/graph_analytics.py
python3 -m pytest backend/tests/test_graph_analytics.py -q
```
Manual: `python3 -c "import graph_analytics; print(graph_analytics.compute_metrics('integrated'))"` with backend importable.

**Commit message.** `feat(graph): add NetworkX analytics service for centrality, components, communities, orphans`

---

## Phase 5 — `/api/graph/view` endpoint (1 commit)

### Commit 9: `feat(api): add GET /api/graph/view returning nodes, edges, overlays, layout hints`

**Goal.** Ship the visualization contract exactly as specified in the binding handoff. Backend returns graph facts plus overlay metadata; frontend types match.

**Files to create/modify.**

- **modify** `backend/main.py` — add `GET /api/graph/view` near the `/api/stats` block (after line 412). Query params: `limit: int = 200`, `mode: str | None = None ∈ {'topology','communities','rag_paths','health'}`, `focus_node: str | None = None`, `query_id: str | None = None`, `community: str | None = None`, `include_metrics: bool = False`. Handler:
  - resolves active graph via `kg_databases.active_database()`;
  - calls `repository_router.get_nodes(limit=limit)` + `get_edges`;
  - if `mode in {'communities','health'}` or `include_metrics`, calls `graph_analytics.compute_metrics`;
  - if `mode == 'rag_paths' and query_id`, looks up the cached query in a new `query_cache` table (created here as migration `0002_query_cache`) and pulls its `overlay_node_ids` / `overlay_expanded_ids` / `overlay_edge_ids` from Phase 3's `coverage` block;
  - builds `GraphViewResponse` (handoff section "Data Contract") and returns it.
- **create** `backend/alembic/versions/0002_query_cache.py` — `CREATE TABLE query_cache (id text pk, query text, coverage jsonb, created_at timestamptz)`.
- **modify** `backend/kg_intelligence.py` — `rag_query` now writes its result into `query_cache` and returns `query_id` in the response (additive; the cached row is the canonical source for `/api/graph/view?mode=rag_paths`).
- **modify** `frontend/knowledge-graph-factory/types.ts` — add:
  ```ts
  export interface GraphViewNode { id: string; type: string; name: string; description?: string; community_id?: string; degree?: number; centrality?: number; orphan?: boolean; }
  export interface GraphViewEdge { id: string; from_node: string; to_node: string; type: string; weight?: number; description?: string; community_id?: string; in_rag_path?: boolean; }
  export interface CommunityOverlay { id: string; label?: string; member_node_ids: string[]; }
  export interface RagPathOverlay { query_id: string; primary_node_ids: string[]; expanded_node_ids: string[]; edge_ids: string[]; }
  export interface GapOverlay { node_id: string; kind: 'orphan'|'thin'|'sparse_type'; severity: 'low'|'medium'|'high'; }
  export interface GraphHealthSummary { density: number; n_components: number; orphan_count: number; thin_count: number; }
  export interface GraphOverlayState { mode: 'topology'|'communities'|'rag_paths'|'health'; communities?: CommunityOverlay[]; rag_paths?: RagPathOverlay[]; gaps?: GapOverlay[]; health?: GraphHealthSummary; }
  export interface GraphViewResponse { nodes: GraphViewNode[]; edges: GraphViewEdge[]; overlays: Omit<GraphOverlayState,'mode'>; layout_hints?: { algorithm: string; positions?: Record<string,{x:number;y:number}>; }; meta: { total_nodes: number; total_edges: number; active_database?: string; generated_at: string; }; }
  ```
- **modify** `frontend/knowledge-graph-factory/services/apiClient.ts` — add:
  ```ts
  export const fetchGraphView = async (params: { limit?: number; mode?: GraphOverlayState['mode']; focus_node?: string; query_id?: string; community?: string; include_metrics?: boolean; }): Promise<GraphViewResponse> => { ... };
  ```
- **create** `backend/tests/test_graph_view.py` — covers each `mode`, asserts overlays present/absent, asserts `meta.total_nodes` matches `get_nodes` total.
- **modify** `docs/architecture/backend/api-endpoints.md` — add the `/api/graph/view` entry with full param list and response shape.

**Sequencing rationale.** Endpoint must exist before G6 component imports the wrapper. The query_cache migration is bundled here because it's `/api/graph/view`'s direct dependency.

**Migrations.** `0002_query_cache`.

**Dual-emit / dual-read rules.** Reads via `repository_router` and `graph_analytics`. No legacy endpoint changes.

**Verification.**
```sh
python3 -m py_compile backend/main.py
DATABASE_URL=postgresql://localhost/kgf alembic -c backend/alembic.ini upgrade head
python3 -m pytest backend/tests/test_graph_view.py -q
cd frontend/knowledge-graph-factory && node node_modules/typescript/bin/tsc --noEmit && npm run build
# Manual: curl 'http://127.0.0.1:8000/api/graph/view?mode=communities&include_metrics=true' | jq '.overlays.communities | length'
```

**Commit message.** `feat(api): add GET /api/graph/view with nodes, edges, overlays, layout hints`

---

## Phase 6 — G6 dependency + `G6GraphView.tsx` + container-sizing fixes (2 commits)

### Commit 10: `feat(ui): fix Layout.tsx graph host container sizing for desktop inspector and mobile safe area`

**Goal.** Fix the two known bugs **before** G6 mounts inside the same parent. The fixes live in `Layout.tsx` near line 495 and in `index.css`. They benefit both React Flow (immediately) and G6 (in Commit 11).

**Files to create/modify.**

- **modify** `frontend/knowledge-graph-factory/components/Layout.tsx` (line 428–518 area):
  - The host `<div className="kg-canvas">` at line 429 needs a deterministic height. Wrap the graph branch (line 508–517) in a `<div ref={canvasHostRef} className="kg-canvas-host" style={{ position: 'relative', height: '100%', minHeight: 0 }}>`. The parent `.kg-canvas` keeps its existing styles.
  - Add a `ResizeObserver` against `canvasHostRef.current` and pass a `width/height` prop or a "container ready" callback into `GraphView` (and into the soon-to-arrive `G6GraphView`) so children can re-fit when the inspector opens/closes.
  - Hook the existing `isPanelOpen` state changes: when `isPanelOpen` flips, dispatch a `window.dispatchEvent(new Event('kg-canvas-resize'))` so child renderers can listen and refit. The React Flow child uses its own `fitView` API on this event; G6 uses `graph.fitView()`.
- **modify** `frontend/knowledge-graph-factory/components/GraphView.tsx`:
  - Wrap `ReactFlow` in a ref-having `<div>` and call `reactFlowInstance.fitView()` on the `kg-canvas-resize` event.
- **modify** `frontend/knowledge-graph-factory/index.css`:
  - `.kg-canvas` (line 180): add `position: relative; display: flex; flex-direction: column;` so the inner host can fill.
  - Add `.kg-canvas-host { flex: 1 1 auto; min-height: 0; position: relative; }`.
  - Mobile rule (under existing `@media (max-width: ...)`): `.kg-canvas { padding-bottom: max(64px, env(safe-area-inset-bottom)); }` so the canvas reserves space for the bottom nav. The 64px matches the existing bottom-nav height (line 776 / line 782 area in `index.css`).
  - Minimap collision: scope `.react-flow__minimap { bottom: max(72px, calc(env(safe-area-inset-bottom) + 72px)); }` so it sits above the Command pill (`.kg-command-pill` lives around line 1090–1092 with similar bottom math).

**Sequencing rationale.** The container fix touches the shared host so G6 inherits a correct parent. Doing it first means Commit 11 is purely additive renderer work, not entangled with layout debugging.

**Migrations.** None.

**Dual-emit / dual-read rules.** None.

**Verification.**
```sh
cd frontend/knowledge-graph-factory && node node_modules/typescript/bin/tsc --noEmit && npm run build
```
**Honest manual smoke test.** Automation cannot reach this. Open Graph task on:
- Desktop wide (>1024px): toggle inspector closed and open; React Flow must re-fit, not crowd into a corner. Confirm no stale-fit residue.
- Mobile (<700px or via Termux phone): scroll, confirm React Flow stops above the bottom nav (no nodes hidden under it); confirm minimap sits above the Command pill.

**Commit message.** `fix(ui): pin deterministic height on graph host and reserve bottom safe-area on mobile`

---

### Commit 11: `feat(ui): add G6GraphView with read-only Topology mode behind a fallback toggle`

**Goal.** Add `@antv/g6` and a new `G6GraphView.tsx` that consumes `/api/graph/view` in `mode=topology`. React Flow stays selectable via a localStorage-backed toggle (`KG_GRAPH_RENDERER=g6|reactflow`, default `g6`).

**Files to create/modify.**

- **modify** `frontend/knowledge-graph-factory/package.json` — add `"@antv/g6": "^5.0.0"` (use latest stable on Termux npm). Confirm install via `npm install @antv/g6` on Termux works without native dep failures; if `@antv/g6@5` requires canvas bindings that fail Termux, fall back to `^4.8`. **Cross-cutting decision row: "G6 version & Termux install".**
- **create** `frontend/knowledge-graph-factory/components/G6GraphView.tsx`:
  - Same prop shape as `GraphView.tsx` (`onElementClick`, `onPaneClick`, `highlightNodes`, `selectedNodes`, `onSelectionChange`, `reloadKey`).
  - `useEffect` mounts a `G6.Graph` instance against a ref div, calls `fetchGraphView({ limit: 200, mode: 'topology', include_metrics: true })`, transforms `GraphViewNode`/`GraphViewEdge` into G6 model nodes/edges.
  - Node color by type (reuse `getNodeColor` from `utils/colors.ts`); size by `node.degree` (fall back to 24 if absent).
  - Click handler maps a clicked node/edge back to the legacy `ApiNode`/`ApiEdge` shape so the inspector code path stays unchanged.
  - Listens to `window.addEventListener('kg-canvas-resize', () => graph.fitView())`.
  - Cleans up the G6 instance on unmount.
- **modify** `frontend/knowledge-graph-factory/components/Layout.tsx`:
  - Read `localStorage.getItem('KG_GRAPH_RENDERER') ?? 'g6'`. Branch the graph render at line 508 between `G6GraphView` and `GraphView`.
  - Add a header toggle (next to the existing mode buttons around line 401) that flips the localStorage key. This is the **React Flow fallback** required by the binding constraints.
- **modify** `frontend/knowledge-graph-factory/services/apiClient.ts` — confirm `fetchGraphView` exists (added in Commit 9) and is exported.
- **modify** `docs/architecture/frontend/README.md` — add a short paragraph under `## Graph Rendering` describing the two renderers and the toggle.

**Sequencing rationale.** Needs Commit 9's endpoint and Commit 10's container fix. React Flow stays alive so Phase 7 can iterate G6 modes without making the toggle a one-way door.

**Migrations.** None.

**Dual-emit / dual-read rules.** Frontend renderer toggle is a soft switch; default flips to G6 here.

**Verification.**
```sh
cd frontend/knowledge-graph-factory && npm install @antv/g6
node node_modules/typescript/bin/tsc --noEmit && npm run build
```
**Manual smoke.** Open Graph task — confirm G6 renders a 50+ node graph from a graph that has at least that many (use `integrated` or `web-components`). With inspector closed/open the graph must re-fit on each toggle. Flip the renderer toggle to `reactflow` — old view must still render.

**Commit message.** `feat(ui): add G6GraphView for read-only Topology mode behind a renderer toggle`

---

## Phase 7 — Visual modes (1 commit)

### Commit 12: `feat(ui): render Communities, RAG Paths, and Health overlays from backend metadata`

**Goal.** Implement the three additional modes the handoff names. All visual state is **driven by backend overlay metadata**, not frontend inference (handoff Risk: "visual graph and RAG diverge").

**Files to create/modify.**

- **modify** `frontend/knowledge-graph-factory/components/G6GraphView.tsx`:
  - Accept a `mode: GraphOverlayState['mode']` prop.
  - When `mode === 'communities'`: refetch `/api/graph/view?mode=communities&include_metrics=true`, group nodes into G6 combos keyed by `node.community_id`; color combos via a stable hash-to-palette.
  - When `mode === 'rag_paths'`: refetch with `query_id` (latest); style `overlay_node_ids` as primary (filled, larger), `overlay_expanded_ids` as expanded (outlined), `overlay_edge_ids` as highlighted edges. Other nodes/edges dimmed.
  - When `mode === 'health'`: refetch `?mode=health&include_metrics=true`; render `gaps[].node_id` with severity-tinted halos; show `health` summary in a small overlay panel.
- **modify** `frontend/knowledge-graph-factory/components/Layout.tsx`:
  - Promote the existing mode dropdown (line 55–63) to feed G6's `mode` prop when `task === 'graph'`. The existing `'edit'`/`'explore'` mode strings stay; add `'graph-communities'`, `'graph-rag-paths'`, `'graph-health'` aliases that map to G6 modes without changing legacy React Flow paths.
  - When the user runs a RAG query (in Query task), capture `query_id` from the response and stash it in component state so flipping to `graph-rag-paths` later replays it.
- **modify** `frontend/knowledge-graph-factory/services/apiClient.ts` — `queryRag` should now return the `query_id` (which Phase 3 added to the response body); confirm typed.
- **create** `frontend/knowledge-graph-factory/components/G6OverlayLegend.tsx` — small legend component placed inside the canvas; explains current mode coloring.

**Sequencing rationale.** Depends on Phase 4 (analytics) and Phase 5 (endpoint) for the overlay data, Phase 6 for the renderer. Lands after the renderer stabilizes so each mode can be eyeballed in isolation.

**Migrations.** None.

**Dual-emit / dual-read rules.** None.

**Verification.**
```sh
cd frontend/knowledge-graph-factory && node node_modules/typescript/bin/tsc --noEmit && npm run build
```
**Manual smoke.**
- Switch to `Communities` mode on a graph with ≥3 communities; confirm combos render.
- Run a RAG query, switch to `RAG Paths`; confirm exactly the `primary_node_ids` from the response are emphasized.
- Switch to `Health`; confirm orphan nodes match `/api/gaps/analyze` output.

**Commit message.** `feat(ui): add Communities, RAG Paths, and Health overlays driven by backend metadata`

---

## Phase 8 — Architecture-doc ingestion (1 commit)

### Commit 13: `feat(rag): ingest docs/architecture into architecture_docs with card-aware chunking`

**Goal.** Make the 14 files under `docs/architecture/` first-class corpus citizens. This phase exercises **both open decisions** with explicit branch points.

**Files to create/modify.**

- **create** `backend/ingest_architecture_docs.py` — CLI: `python backend/ingest_architecture_docs.py [--root docs/architecture] [--reembed]`. For each `*.md`:
  1. Parse the leading ```yaml ai_card``` block via PyYAML.
  2. **Open decision A — `ai_card` shape evolution.** Branch point:
     - **Branch A1 (freeze shape):** treat `ai_card.id` as the `entity_id`. No new fields written to the card.
     - **Branch A2 (freeze + hints):** also expect optional `ai_card.embedding_profile` and `ai_card.dimensions`; if present, write them to `architecture_docs.embedding_profile` and `architecture_docs.dimensions` (already nullable columns added in Phase 1's `0001`).
     - **File that changes per branch:** the parse + write block in `ingest_architecture_docs.py` (the only file that *interprets* the card's shape). No other file needs to differ.
  3. Insert/upsert into `architecture_docs` with `doc_id = ai_card.id`, JSONB columns from card fields, `source_path` = repo-relative path.
  4. **Open decision B — chunker for `docs/architecture/`.** Branch point:
     - **Branch B1 (card-aware + per-`##` section, code-docs only):** new function `chunk_architecture_doc(path, text)` in `backend/rag_studio.py` produces one card chunk + one chunk per top-level `##` section, preserving the surrounding heading as `metadata.section`. Used only for `architecture_docs` ingestion; existing `chunk_text` continues to serve `RagProjectSource` content.
     - **Branch B2 (markdown-structure-aware for all `.md` sources):** the same `chunk_architecture_doc` is wired into `run_pipeline_worker` (line 875 of `rag_studio.py`) as the default for sources whose path or `content` starts with markdown signals. Existing `chunk_text` becomes the fallback.
     - **File that changes per branch:** `backend/rag_studio.py` — Branch B1 adds a new function and a single caller in the new ingest script. Branch B2 also modifies `run_pipeline_worker` around line 875 to dispatch on source type.
  5. Embed each chunk via `provider_router.get_embedding_provider('onnx_minilm')`, upsert into `embeddings` with `entity_kind='architecture_doc_chunk'` and `entity_id=f"{doc_id}#section_{i}"`. Card-level chunk uses `entity_kind='architecture_doc'`.
- **modify** `backend/kg_intelligence.py` — `rag_query` already pulls `entity_kind in (...,'architecture_doc')` from Phase 3. Extend to also pull `'architecture_doc_chunk'` and surface the source path + section heading in the citation.
- **create** `backend/tests/test_architecture_ingest.py` — ingests the actual `docs/architecture/` tree into tmp_postgres, asserts 14 docs present, asserts each card's `ai_card.id` is the row's `doc_id`, asserts ≥1 chunk per doc.
- **modify** `docs/architecture/shared/graph-rag-readiness.md` — strike "no embeddings of docs themselves yet" from the "What the format is set up for" section once this lands; bump `last_verified`.

**Sequencing rationale.** Final ingestion phase. Depends on Phase 3's storage and Phase 5's overlay surface (so retrieved doc chunks can appear in RAG Paths overlays).

**Migrations.** None — `architecture_docs` was added in `0001` to keep both decision branches viable.

**Dual-emit / dual-read rules.** None.

**Verification.**
```sh
python3 -m py_compile backend/ingest_architecture_docs.py backend/rag_studio.py backend/kg_intelligence.py
python3 -m pytest backend/tests/test_architecture_ingest.py -q
DATABASE_URL=postgresql://localhost/kgf python3 backend/ingest_architecture_docs.py
# Manual: open RAG task, query "ai_card chunk", confirm at least one citation has kind 'architecture_doc' or 'architecture_doc_chunk'.
# Manual: in Graph task switch to RAG Paths mode after that query; confirm any returned architecture_doc citations appear as overlay metadata (frontend already handles the kind).
```

**Commit message.** `feat(rag): ingest docs/architecture with ai_card-aware chunking into architecture_docs and embeddings`

---

## Phase 9 — Stabilization (1 commit)

### Commit 14: `chore(stabilization): retire SQLite reads where Postgres parity holds; refresh architecture docs and NPS state`

**Goal.** Take the operational risks of the dual-read window off the table: confirm Postgres parity, default `KG_PERSISTENCE_BACKEND=postgres`, decide React Flow's fate, refresh `docs/architecture/` and `.nps/state.yaml`.

**Files to create/modify.**

- **modify** `backend/repository_router.py` — default `KG_PERSISTENCE_BACKEND` becomes `postgres` when `DATABASE_URL` is set, `sqlite` otherwise. `dual` stays available behind an explicit env override.
- **modify** `backend/rag_studio.py` — `run_pipeline_worker` stops dual-emit; chunk vectors written only to `embeddings`. The JSON-on-disk dump is reduced to a small `summary.json` (chunk_ids + content_hashes only).
- **modify** `frontend/knowledge-graph-factory/components/Layout.tsx` — change the graph renderer toggle default order (G6 stays default; React Flow stays as the explicit fallback option). If the team decides React Flow goes away entirely, that's a separate follow-up — this commit does *not* delete React Flow.
- **manual** desktop + mobile viewport check using the same procedure as Commit 10's manual smoke; recorded as a checklist in the commit body.
- **manual** route-output comparison: run `./test_backend.sh` under both `KG_PERSISTENCE_BACKEND=sqlite` and `=postgres`, diff the outputs. Any drift gets a TODO row in `docs/plans/`.
- **modify** `docs/architecture/README.md`, `backend/README.md`, `backend/database.md`, `backend/rag-pipeline.md`, `backend/embedders.md`, `backend/api-endpoints.md`, `shared/data-contracts.md`, `shared/graph-rag-readiness.md` — bump `last_verified`, reflect Postgres + pgvector + G6 + analytics + new endpoint + ingestion. Replace any sentence that says "SQLite" as the present where Postgres is now the truth.
- **modify** `.nps/state.yaml` — move `"Migration of backend persistence from SQLite to Postgres + pgvector ..."` out of `in_progress:` into `built:`. Same for the pgvector and G6 lines. Add a new `planned:` entry for "React Flow deprecation decision".
- **modify** `.nps/manifest.yaml` — add `offers: postgres-pgvector-graph-substrate, g6-2d-visual-workbench, semantic-graph-rag, networkx-graph-analytics, architecture-doc-ingestion`. Remove the now-fulfilled `needs:` entries.
- **modify** `docs/architecture/backend/embedders.md` — under `provides`, document the chain-surface change.
- **modify** `CLAUDE.md` — under `## What this repo is`, replace `"SQLite KG databases"` with `"Postgres + pgvector primary persistence with SQLite import bridge"`; add a `## Persistence` heading right after `## Module map` listing the new env vars and the `dual` mode.

**Sequencing rationale.** Stabilization closes the dual-read window. Doing it after Phase 8 means architecture-doc ingestion is in scope of the "what built means" claim, not a follow-up promise.

**Migrations.** None new.

**Dual-emit / dual-read rules.** SQLite reads retired by default. Manual `KG_PERSISTENCE_BACKEND=sqlite` still works for emergency rollback. Pipeline dual-emit retired. Frontend renderer toggle stays.

**Verification.**
```sh
KG_PERSISTENCE_BACKEND=postgres DATABASE_URL=... ./test_backend.sh
python3 -m pytest backend/tests -q
cd frontend/knowledge-graph-factory && node node_modules/typescript/bin/tsc --noEmit && npm run build
python3 - <<'PY'
from pathlib import Path
for p in Path("docs/architecture").rglob("*.md"):
    if "ai_card:" not in p.read_text():
        print("missing ai_card", p)
PY
```
**Manual smoke.**
- Open Graph task on a fresh shell (Postgres mode default).
- Switch through all four G6 modes; confirm no console errors.
- On phone viewport: confirm Command pill, minimap, and bottom nav do not collide.
- Run a RAG query; confirm `coverage.embedding_provider_chain` is populated and includes at most the providers the operator configured.

**Commit message.** `chore(stabilization): default to Postgres reads, retire pipeline dual-emit, refresh docs and NPS state`

---

## Cross-Cutting Decisions

| # | Decision | Resolution | Phase |
|---|---|---|---|
| C1 | pgvector index choice | `ivfflat` with `lists=100` at 384 dim as the default; revisit `hnsw` in Phase 9 only if recall/latency at the largest registered DB (`web-components`, ~1770 nodes today, far more once chunks land) shows degradation. | 1 |
| C2 | Embedding dimension per provider | One indexed column at 384 (`onnx_minilm`). Alternate providers spill to a sibling table `embeddings_alt(vector vector)` (created lazily in Phase 3 if anyone embeds with a non-384 model) and are **not** consulted by `fetch_similar` until re-projected. Re-embed jobs migrate, never mix. | 1, 3 |
| C3 | Postgres unavailable at startup | `db_postgres.is_available()` returns `False`; `repository_router` falls back to SQLite; `rag_query` falls back to legacy SQLite vector cache via the preserved `_rag_query_sqlite_legacy`. A one-line WARN logs the fallback so it's never silent. | 1, 3, 9 |
| C4 | Termux without Postgres | Document that on a Termux node without `pkg install postgresql`, leaving `DATABASE_URL` unset is the supported mode — SQLite stays primary. `KG_PERSISTENCE_BACKEND=postgres` will refuse to start if `DATABASE_URL` is unset (fail-fast). The G6 frontend works against either backend. | 0, 9 |
| C5 | Alembic install on Termux | Try `pip install alembic` first; if it fails, switch to hand-rolled `backend/migrations/sql/*.sql` invoked from `db_postgres.py` (already wired as a fallback). Choice recorded in the commit body of Commit 3. | 1 |
| C6 | Termux Postgres client install path | Prefer `pkg install postgresql && pip install psycopg[binary] pgvector`. If `psycopg[binary]` wheel fails, document `proot-distro install ubuntu` path. | 0.5 |
| C7 | G6 version & Termux install | Try `@antv/g6@^5.0.0` first. If install fails (canvas binding), fall back to `^4.8` (last v4 stable; documented in the binding doc as acceptable). | 6 |
| C8 | React Flow fate | Kept as fallback through Phase 9. **Not** deprecated in this cycle. A separate planned NPS item ("React Flow deprecation decision") is opened in Phase 9. | 6, 9 |
| C9 | `ai_card` shape evolution | Open until Phase 8 dispatch — `architecture_docs` table accepts both `embedding_profile` and `dimensions` (nullable). Branch chosen in Commit 13's CLI behavior. | 8 |
| C10 | Chunker for `docs/architecture/` | Open until Phase 8 dispatch — branch B1 is the safer default (card-aware + `##` only for arch docs), branch B2 (markdown-aware for all `.md`) is the broader move. Branch chosen in Commit 13's `run_pipeline_worker` wiring. | 8 |
| C11 | `query_id` durability | Stored in `query_cache` (Phase 5 migration `0002`). Retention: 7 days, pruned by the existing `audit_events` housekeeping job (not yet implemented; logged as a follow-up). | 5 |
| C12 | Score formula refactor | `SEMANTIC_WEIGHT = 8.0`, `EXPANSION_WEIGHT_ANCHOR = 0.35`, `EXPANSION_WEIGHT_EDGE = 0.5` lifted to named module-level constants in `kg_intelligence.py`. Not re-tuned in this cycle; tuning is a separate planned NPS item. | 3 |
| C13 | Mutation boundary | Unchanged. `/api/command` not expanded. Pipeline output, including new chunk-driven extractions, continues to flow through `/api/ai/proposals` → `/approve`. | All |
| C14 | SAG compatibility | The new endpoints (`/api/graph/view`, `/api/cli_embed_corpus` script-only, no new chat surfaces) do not touch `/api/agent/*` or `/api/snapshot` and do not introduce profile gates. A future SAG merge that adds profile-gated graph views can intersect `KG_PERSISTENCE_BACKEND` and `active_profile` then; no upgrade-cycle code blocks that. | All |

---

## Verification Summary

**Per-commit minimum bar.** Every commit must, at minimum:
- `python3 -m py_compile` succeed on every touched `*.py`;
- `cd frontend/knowledge-graph-factory && node node_modules/typescript/bin/tsc --noEmit` succeed on every commit that touches TS;
- relevant pytest module green (`python3 -m pytest backend/tests/<module>.py -q`).

**Final-bar.** Before Phase 9 merges:
- `python3 -m pytest backend/tests -q` all green under both `KG_PERSISTENCE_BACKEND=sqlite` and `=postgres`;
- `./test_backend.sh` green under both modes;
- `cd frontend/knowledge-graph-factory && npm run build` clean;
- Manual desktop + mobile smoke confirms Layout sizing fixes and G6 modes render correctly;
- All 14 `docs/architecture/*.md` files have an updated `last_verified` date.

---

### Critical Files for Implementation

- `/data/data/com.termux/files/home/kg-factory/backend/main.py`
- `/data/data/com.termux/files/home/kg-factory/backend/database.py`
- `/data/data/com.termux/files/home/kg-factory/backend/kg_intelligence.py`
- `/data/data/com.termux/files/home/kg-factory/backend/rag_studio.py`
- `/data/data/com.termux/files/home/kg-factory/backend/kg_databases.json`
- `/data/data/com.termux/files/home/kg-factory/frontend/knowledge-graph-factory/components/Layout.tsx`
- `/data/data/com.termux/files/home/kg-factory/frontend/knowledge-graph-factory/components/GraphView.tsx`
- `/data/data/com.termux/files/home/kg-factory/frontend/knowledge-graph-factory/types.ts`
- `/data/data/com.termux/files/home/kg-factory/frontend/knowledge-graph-factory/services/apiClient.ts`
- `/data/data/com.termux/files/home/kg-factory/frontend/knowledge-graph-factory/index.css`

(These are the files the upgrade cycle touches in nearly every phase; everything else listed in the per-phase sections is additive.)
