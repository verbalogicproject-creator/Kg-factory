# Termux Stability — Why dev runs on SQLite, not Postgres

## Background

The Postgres+pgvector+G6+SAG cycle (commits `33dae1e`..`ebe087c`) gave the
project a real persistence + vector-retrieval backend. We ran it on the
phone first because that's where the dev loop lives. The phone kept crashing.

This file pins the diagnosis and the rollback so the next operator (or
future-us six months from now) doesn't re-litigate the choice.

## The compounding overhead

Termux on Android isn't a Linux server. Five overhead sources stacked on top of
each other during the migration:

| # | Cost source | Severity |
|---|---|---|
| 1 | `uvicorn --reload=true` (default) forked workers per file change; each re-imported the full provider chain, ONNX session, SQLAlchemy engine. State duplicated per worker. | HIGH |
| 2 | SQLAlchemy `create_engine()` ran without `pool_size` → default 15 conns × N workers → 30–60 PG conns. proot's TCP open is ~100KB / conn. | HIGH |
| 3 | ONNX runtime's Python API is **officially unsupported on Termux/Android** ([onnxruntime#16514](https://github.com/microsoft/onnxruntime/issues/16514)). We were running an unaccelerated generic CPU codepath (no NEON, no Kleidi, no SVE2). | HIGH |
| 4 | proot-distro adds ~10–15% I/O and 3–8% CPU per syscall ([Termux PRoot wiki](https://wiki.termux.com/wiki/PRoot)). PG is syscall-heavy → magnified. | HIGH |
| 5 | Vite dev server + Node + esbuild watcher on the same device alongside backend + PG + proot. | MED |

Each costs 10–30%. They compound, not add. The result on a phone with
limited RAM is the OOM killer firing on something — sometimes backend,
sometimes Postgres, sometimes Termux itself.

## Why PG was in proot in the first place

The *only* documented reason: pgvector's HNSW `CREATE INDEX` SIGILLs on
Cortex-A715 during native Termux builds. Vector type, INSERTs, distance
operators (`<=>`, `<->`, `<#>`), and seq-scan retrieval *all work* natively
([`docs/plans/termux-postgres-install.md`](termux-postgres-install.md)).
Only the HNSW index build is broken.

So we forced PG into a proot Ubuntu container to dodge one bug — and paid
the full container's overhead on every read for the rest of the runtime.

## Scale check

The `integrated` graph is **308 nodes**. At 384-dim embeddings, that's 0.45 MB
of vectors total. pgvector's HNSW exists to make >10k-vector search fast;
under that, a numpy linear scan or sqlite-vec's brute-force MATCH finishes in
single-digit ms. **We built a Postgres tower for graphs we hadn't imported.**

The 500-node RAM guard in `kg_intelligence.py` is what protects the
old O(n) Python embedding loop. Below 500 it's fine. The cycle's `rag_query()`
refused to run *only* because the guard was scoped to "anything not SQLite."

## What we changed

- `start-backend.sh`: `RELOAD` default → `false`. Added `--reload` opt-in flag.
- `backend/db_postgres.py`: explicit `pool_size=2, max_overflow=2,
  pool_recycle=300` on `create_engine()`. Caps conns even when PG is alive.
- `backend/.env.local`:
  - `KG_PERSISTENCE_BACKEND=sqlite` (PG dormant)
  - `KG_PRIMARY_EMBEDDING_PROFILE=local_hash` (deterministic, free, no ONNX)
  - DATABASE_URL kept for production deploy rollforward
- Stopped the proot PG wrapper; left proot Ubuntu installed.
- Next: sqlite-vec for the vector path (see plan file at
  `.claude/plans/read-data-data-com-termux-files-home-kg-enumerated-mccarthy.md`).

## Forward path (planned)

`sqlite-vec` v0.1.9 ships a `manylinux_2_17_aarch64` Python wheel and Android
aarch64 binaries. It loads as a SQLite extension, providing
`vec_distance_cosine()` and a `vec0` virtual table for KNN. Vectors store as
BLOBs in our existing `integrated-kg.db`. C-speed, no proot, no ONNX
unsupported-platform warning.

After the integration:
- Same dev loop on phone
- Same RAG semantics
- No proot
- No Postgres process running
- ~200MB RAM freed
- Vector retrieval restored

## Rollback to PG (production deploy)

When the workbench moves off Termux to a real Linux box:

```sh
# 1. Bring up Postgres (native, no proot needed on Linux)
sudo systemctl start postgresql
psql -U postgres -d kgf_test -c "CREATE EXTENSION IF NOT EXISTS vector"

# 2. Apply alembic baseline
cd backend && alembic upgrade head

# 3. Migrate data from current SQLite
python3 backend/import_sqlite_to_postgres.py \
    --registry backend/kg_databases.json \
    --sag-source backend/integrated-kg.db \
    --target postgresql://postgres@127.0.0.1:5432/kgf_test \
    --only integrated

# 4. Re-embed
python3 backend/cli_embed_corpus.py --graph integrated

# 5. Flip
echo "KG_PERSISTENCE_BACKEND=postgres" >> backend/.env.local
```

All pgvector code (`backend/embedding_repo_pg.py`, `repository_pg.py`,
`alembic/versions/0001_baseline.py`) stays in `main` untouched. The
production path is a 5-step config change away.

## Rollback to PG (here on phone, if you absolutely must)

```sh
setsid nohup ~/pg-wrapper.sh > ~/pg-wrapper.log 2>&1 < /dev/null &
disown
# wait for PG
until python3 -c "import socket; s=socket.socket(); s.settimeout(1); s.connect(('127.0.0.1', 5433))" 2>/dev/null; do sleep 2; done
# flip env
sed -i 's/KG_PERSISTENCE_BACKEND=sqlite/KG_PERSISTENCE_BACKEND=postgres/' backend/.env.local
# restart backend
pkill -f "python3 main.py"; sleep 2; ./start-backend.sh
```

Known cost: 4 of the 5 overhead sources from the table above come back. Use
only for parity-drift testing or short-lived production rehearsals, not for
daily dev work.

## See also

- `docs/plans/termux-postgres-install.md` — pgvector HNSW SIGILL diagnosis.
- `docs/plans/post-sag-merge.md` — gitignored-`.db` data-locality breadcrumb.
- `.scientifix/plan_20260606T131226.md` — canonical cycle plan with reasoning.
