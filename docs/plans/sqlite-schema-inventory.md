# SQLite Schema Inventory + Postgres Target Contract

> Status: 📋 active contract — Commit 1 of the Postgres+pgvector+G6+SAG cycle.
> Linked from: `.scientifix/plan_20260606T131226.md` Commit 1.
> **This file is the schema source of truth for Commit 3's `0001_baseline.py` Alembic migration.** Both surfaces (graph + SAG) must materialize from the declarations here, not from disparate Python modules.

## Scope

We're migrating two distinct sets of tables from SQLite to Postgres in a single Alembic baseline:

1. **Graph KG tables** — currently 4 schema *variants* across multiple SQLite files registered in `backend/kg_databases.json`. Need to be flattened into ONE canonical Postgres schema with a per-row `graph_id` discriminator.
2. **SAG (Session-Awareness Gateway) tables** — currently 7 SQLite tables + 1 YAML profile file co-resident in whichever DB is active at startup. Idempotently created by `backend/collaboration.py:_ensure_tables()` and `_ensure_sag_tables()`.

Plus one **unified `events`** Postgres table that absorbs the old SAG `audit_log` + the originally-planned `audit_events` + Phase 6's `read_parity_drift` event type — Shortcut #2 from the council plan.

## Part 1: Graph KG schemas (current SQLite reality)

`backend/kg_databases.json` registers 5 databases across 4 declared variants. The variants differ in **table names** and **edge column names** only; node columns are identical.

| Variant | Used by (databases) | Nodes table | Edges table | Edge source col | Edge target col |
|---|---|---|---|---|---|
| `standard` | `p-np` | `nodes` | `edges` | `source_id` | `target_id` |
| `gemini_cli` | `integrated`, `gemini-cli` | `nodes` | `edges` | `from_node` | `to_node` |
| `web_components` | `web-components` (1770 nodes, 42218 edges) | `nodes` | `edges` | `source_id` | `target_id` |
| `handbooks` | `handbooks` (890 nodes, 98 edges) | `sections` | `relationships` | `source_id` | `target_id` |

**Observation**: `standard` and `web_components` are physically identical. They exist as separate variants so the registry can distinguish business-critical vs experimental, not because the schema differs.

### Canonical column shape (all variants share this for nodes)

```sql
-- as currently created by backend/database.py:init_graph_schema (PREREQ-A patch)
nodes:
  id TEXT PRIMARY KEY
  type TEXT NOT NULL
  name TEXT NOT NULL
  description TEXT
  complexity TEXT
  safety TEXT
  token_cost INTEGER
  use_frequency TEXT
  syntax TEXT
  doc_reference TEXT
  -- JSON-encoded blobs:
  behaviors TEXT  examples TEXT  patterns TEXT  use_cases TEXT
  best_practices TEXT  warnings TEXT  alternatives TEXT  prerequisites TEXT
  config TEXT  capabilities TEXT  advanced_features TEXT
  integration TEXT  limitations TEXT  performance TEXT
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP

edges:
  id TEXT PRIMARY KEY
  from_node TEXT NOT NULL          -- normalized name; SQLite variants differ
  to_node TEXT NOT NULL            -- normalized name; SQLite variants differ
  type TEXT NOT NULL
  weight REAL DEFAULT 0.5
  confidence REAL
  description TEXT
  synergy TEXT  examples TEXT (JSON)  conditions TEXT (JSON)  impact TEXT  anti_pattern TEXT
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
  FOREIGN KEY (from_node) REFERENCES nodes(id)
  FOREIGN KEY (to_node) REFERENCES nodes(id)
```

Indexes: `idx_nodes_type`, `idx_edges_from`, `idx_edges_to`, `idx_edges_type`.

### Migration to Postgres (Commit 3 target)

Single Postgres schema. Every node/edge gets a `graph_id` FK to a new `graphs` table that captures the registry semantics:

```sql
graphs (
  id            UUID PRIMARY KEY,
  slug          TEXT UNIQUE NOT NULL,      -- 'web-components', 'handbooks', etc.
  display_name  TEXT NOT NULL,
  description   TEXT,
  source_path   TEXT,                      -- original SQLite path (provenance)
  source_schema TEXT NOT NULL,             -- 'standard'|'gemini_cli'|'web_components'|'handbooks'
  business_critical BOOLEAN NOT NULL DEFAULT false,
  metrics_cache JSONB,                     -- Commit 8 caches last successful analytics here
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
)

nodes (
  id            TEXT NOT NULL,
  graph_id      UUID NOT NULL REFERENCES graphs(id) ON DELETE CASCADE,
  type          TEXT NOT NULL,
  name          TEXT NOT NULL,
  description   TEXT,
  attrs         JSONB,        -- absorbs the 14 JSON columns (behaviors, examples, ..., performance)
  scalars       JSONB,        -- absorbs the 6 scalar columns (complexity, safety, token_cost, ...)
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (graph_id, id)
)
CREATE INDEX idx_nodes_type   ON nodes (graph_id, type);
CREATE INDEX idx_nodes_attrs  ON nodes USING gin (attrs);

edges (
  id            TEXT NOT NULL,
  graph_id      UUID NOT NULL REFERENCES graphs(id) ON DELETE CASCADE,
  from_node     TEXT NOT NULL,    -- the importer normalizes source_id/target_id → from_node/to_node
  to_node       TEXT NOT NULL,    -- NOT NULL closes Red Team #5
  type          TEXT NOT NULL,
  weight        REAL NOT NULL DEFAULT 0.5,
  confidence    REAL,
  description   TEXT,
  attrs         JSONB,            -- synergy, examples, conditions, impact, anti_pattern
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (graph_id, id),
  FOREIGN KEY (graph_id, from_node) REFERENCES nodes (graph_id, id) ON DELETE CASCADE,
  FOREIGN KEY (graph_id, to_node)   REFERENCES nodes (graph_id, id) ON DELETE CASCADE
)
CREATE INDEX idx_edges_from   ON edges (graph_id, from_node);
CREATE INDEX idx_edges_to     ON edges (graph_id, to_node);
CREATE INDEX idx_edges_type   ON edges (graph_id, type);
```

**Importer's job** (Commit 5): for each registered SQLite DB, read its declared `schema_type` from `kg_databases.json`, map per-variant edge columns to canonical `from_node`/`to_node`, map `sections`/`relationships` to `nodes`/`edges` for handbooks, filter out rows with NULL source/target with a logged count, and emit one INSERT per row under a new `graph_id`.

## Part 2: SAG tables (current SQLite reality)

7 SQL tables + 1 YAML file. All managed by `backend/collaboration.py:CollaborationManager.__init__` → `_ensure_tables()` and `_ensure_sag_tables()`. Idempotent (CREATE TABLE IF NOT EXISTS + PRAGMA column-presence check before ALTER).

### Pre-SAG tables (`_ensure_tables`)

```sql
collaboration_context (
  id INTEGER PK AUTOINCREMENT, active_node TEXT, selected_nodes TEXT (JSON),
  view_mode TEXT, filters TEXT (JSON), user_message TEXT, timestamp TEXT
)

collaboration_messages (
  id INTEGER PK AUTOINCREMENT, sender TEXT, message TEXT,
  highlight_nodes TEXT (JSON), action_required BOOLEAN DEFAULT 0,
  timestamp TEXT, read BOOLEAN DEFAULT 0
)

collaboration_commands (
  id INTEGER PK AUTOINCREMENT, command_type TEXT, node_id TEXT, edge_id TEXT,
  updates TEXT (JSON), reason TEXT, status TEXT DEFAULT 'pending',
  result TEXT, timestamp TEXT
)
```

### SAG additions (`_ensure_sag_tables`)

```sql
collaboration_events (                  -- immutable broadcast log
  id INTEGER PK AUTOINCREMENT,
  event_id TEXT UNIQUE NOT NULL,
  event_type TEXT NOT NULL,
  sequence INTEGER NOT NULL,            -- UNIQUE INDEX; supports /api/events?since_sequence=N
  schema_version TEXT NOT NULL,
  session_id TEXT NOT NULL,
  timestamp TEXT NOT NULL,
  active_profile TEXT,
  payload TEXT NOT NULL (JSON),
  delivered_at TEXT
)
INDEX idx_events_sequence (UNIQUE), idx_events_session_seq, idx_events_type

agent_registry (
  agent_id TEXT PK,
  display_name TEXT NOT NULL,
  api_key_hash TEXT NOT NULL,
  permission_tier TEXT NOT NULL,
  allowed_command_types TEXT (JSON),
  created_at TEXT NOT NULL,
  last_seen TEXT,
  active INTEGER NOT NULL DEFAULT 1
)

audit_log (                             -- immutable forensic trail (renamed in Commit 3, see Part 3)
  id INTEGER PK AUTOINCREMENT,
  timestamp TEXT NOT NULL,
  agent_id TEXT, action TEXT NOT NULL, target TEXT,
  request_payload TEXT (JSON), result TEXT, result_detail TEXT
)
INDEX idx_audit_agent, idx_audit_timestamp

sag_runtime_config (                    -- k/v overrides (tier_policy:*, directive_*)
  key TEXT PK,
  value TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  updated_by TEXT
)
```

### SAG ALTER columns (added on top of pre-SAG tables)

- `collaboration_messages` += (agent_id TEXT, event_id TEXT)
- `collaboration_commands` += (kind TEXT NOT NULL DEFAULT 'command', agent_id, active_profile, reviewer, reviewed_at, decision_note, proposal_event_id, execution_event_id)
- `collaboration_context` += (active_db, schema_type, viewport_bounds, search_state, undo_redo_history, panel_state, session_id, active_profile)

### Context-visibility profiles (8th SAG "table" — actually YAML)

`backend/sag_profiles.yaml` defines named visibility profiles (e.g. `chat_only`, `default`). Not a SQLite table. Postgres target: stays YAML-on-disk (no semantic gain from porting; live reload is desired).

## Part 3: The naming reconciliations (the "naming bombs" — RESOLVED)

The council plan called out three places where the upgrade and SAG plans collided. All three are resolved IN this inventory so Commit 3 has zero ambiguity.

### 3a. `audit_log` ≠ `audit_events` — unified into `events`

- SAG ships `audit_log` (existing, populated).
- Original upgrade plan declared `audit_events` (new, never created).
- Phase 6 of the upgrade declared a separate event_type for `read_parity_drift`.
- **Resolution (Shortcut #2)**: Postgres baseline creates ONE `events` table with a `kind` discriminator column. Both surfaces write here.

```sql
events (
  id            BIGSERIAL PRIMARY KEY,
  kind          TEXT NOT NULL,         -- 'audit'|'envelope'|'rag_query'|'directive'|'context_update'|'read_parity_drift'
  sequence      BIGINT NOT NULL,       -- monotonic, unique within kind='envelope' (catchup support)
  session_id    TEXT,                  -- null for purely-server events
  agent_id      TEXT,
  active_profile TEXT,
  timestamp     TIMESTAMPTZ NOT NULL DEFAULT now(),
  payload       JSONB NOT NULL,
  delivered_at  TIMESTAMPTZ,           -- for envelope kind: when WS confirmed; for audit: NULL
  CONSTRAINT events_kind_check CHECK (kind IN
    ('audit','envelope','rag_query','directive','context_update','read_parity_drift'))
)
CREATE INDEX idx_events_kind_seq   ON events (kind, sequence);
CREATE INDEX idx_events_session    ON events (session_id, timestamp) WHERE session_id IS NOT NULL;
CREATE INDEX idx_events_agent      ON events (agent_id, timestamp)   WHERE agent_id IS NOT NULL;
CREATE INDEX idx_events_kind_ts    ON events (kind, timestamp);
```

`sag_repository_pg.get_audit_via_events_kind()` (Commit 5) does `SELECT … FROM events WHERE kind = 'audit'` — the old `audit_log` table shape is reconstructed on read. `/api/events?since_sequence=N&kind=envelope` for the WS catchup (Commit 12) uses the same index.

### 3b. `collaboration_commands.kind` already exists (no migration needed)

SAG already added `kind TEXT NOT NULL DEFAULT 'command'` (Stage 10b) to distinguish `/api/command` proposals from tier-4 UI directive proposals. Postgres target column matches:

```sql
collaboration_commands (
  ...
  kind TEXT NOT NULL DEFAULT 'command'  -- preserved verbatim from SQLite
  CHECK (kind IN ('command','directive'))
)
```

No `ALTER TABLE` needed on first migration.

### 3c. `from_node`/`to_node` vs `source_id`/`target_id`

The graph importer normalizes ALL variants to `from_node`/`to_node` at write time. The `nodes_table=sections, edges_table=relationships` handbooks variant similarly normalizes to `nodes`/`edges` table names. Postgres has only ONE set of names.

## Part 4: Reserved environment variables

These are added in `.env.example` and become the canonical knobs Commits 3+ depend on:

| Var | Default | Purpose | Introduced |
|---|---|---|---|
| `DATABASE_URL` | `postgresql://postgres@127.0.0.1:5433/kgf_test` | Postgres connection string. Read by `backend/db_postgres.py` (Commit 3) and `alembic`. | Commit 1 (this) |
| `DATABASE_PATH` | `backend/master-kg.db` | Legacy SQLite path. Stays for `KG_PERSISTENCE_BACKEND=sqlite\|dual`. | (existing) |
| `KG_PERSISTENCE_BACKEND` | `sqlite` | One of `sqlite\|postgres\|dual`. Switched at runtime by `repository_router.py` (Commit 6). | Commit 1 |
| `KG_PRIMARY_EMBEDDING_PROFILE` | `onnx_minilm` | Default provider for `provider_router` semantic chain. Was implicit. | Commit 1 |

## Part 5: Failure modes pre-named here so Commit 3 can't accidentally re-introduce them

| ID | Failure | Pre-emptive guard in this inventory |
|---|---|---|
| Red Team #5 | Silent NULL `from_node`/`to_node` in edges (handbooks DB) | Postgres `edges.from_node`/`to_node` are NOT NULL (Part 1) |
| Red Team #8 | ivfflat lists=100 seq-scan trap | Inventory declares HNSW (m=16, ef_construction=64), not ivfflat. Commit 3 implements. |
| Adversarial "audit naming bomb" | Two audit tables collide | Single unified `events` table (Part 3a) |
| Outside-the-Box blind spot 2 | LEXICAL_WEIGHT silently → 0 | (Commit 7 makes it explicit; not a schema issue) |
| C1 decision row | "ivfflat vs HNSW later" | Killed: HNSW from day one (Part 1, Commit 3) |

## Part 6: What this inventory does NOT cover

Out of scope (will be specified in the relevant commit, not pre-locked here):

- `embeddings` table column shape (Commit 3 — needs `vector(384)` from pgvector and the HNSW index)
- `proposals` / `proposal_patches` (Commit 3 — needed for AI write path retention)
- `sources`, `chunks`, `architecture_docs`, `imports`, `query_cache` (Commit 3 — RAG Studio + Phase 7)
- `positions`, `selections`, `workflows` (Commit 3 — frontend layout persistence; current SQLite equivalents already exist)
- Alembic env.py revision-history wiring (Commit 3 — operational, not a schema decision)

## Status checklist for Commit 3

When `0001_baseline.py` lands, the migration MUST create exactly the tables declared in Parts 1, 2, and 3 of this document. Verify with:

```sh
DATABASE_URL=postgresql://postgres@127.0.0.1:5433/kgf_test \
  alembic -c backend/alembic.ini upgrade head
psql -h 127.0.0.1 -p 5433 -U postgres -d kgf_test -c "\dt"
# Expected tables:
#   graphs, nodes, edges, sources, chunks, architecture_docs,
#   embeddings, proposals, proposal_patches, positions, selections,
#   workflows, imports, query_cache,
#   collaboration_context, collaboration_messages, collaboration_commands,
#   collaboration_events, agent_registry, sag_runtime_config,
#   events
# alembic_version
```
