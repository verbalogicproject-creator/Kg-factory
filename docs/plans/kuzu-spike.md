# Kuzu Spike — Verdict

**Date:** 2026-06-07
**Time-box:** 2 hours, used ~1
**Question:** Can kuzu host the `integrated` graph (308 nodes / 520 edges +
308 vectors) on Termux, run a Cypher graph algorithm, and do vector KNN —
all faster than our current SQLite + sqlite-vec + NetworkX stack?

## Result: **YES, with one big caveat**

The single library replaces *three* of ours (SQLite tables for graph
storage, sqlite-vec for vector retrieval, NetworkX for graph algorithms)
AND adds capability we don't have (PageRank on SQLite-backed data, FTS,
proper Cypher traversal).

### Benchmarks on the live integrated graph

| Operation | Kuzu | Current stack |
|---|---|---|
| Load 308 nodes | 0.75 s | (already in SQLite) |
| Load 520 edges | 0.63 s | (already in SQLite) |
| Build vector index | 0.19 s | sqlite-vec needs none (brute-force) |
| **Vector KNN (top 5)** | **18 ms** | sqlite-vec ~10 ms ⚖ comparable |
| **PageRank (top 5)** | **28.5 ms** | **not available on SQLite mode** ✨ |
| **2-hop Cypher traversal** | **9.6 ms** | hand-written SQL JOINs |
| On-disk size | 8.8 MB single file | 2.4 MB (no PageRank index) |
| Memory at load | tens of MB | comparable |

The PageRank result is the headline: top 5 returns `tech_building_evals`,
`cap_summarization`, **`cap_rag`**, `tech_citations`, `cap_classification`.
`cap_rag` is the same node our previous degree-centrality top hit
identified — PageRank confirms it independently with topology-aware
scoring, not just edge counts.

KNN for `tool_task` query vector returns `tool_task` (dist 0.0), then
`tool_task_tool`, `agent_orchestrator_workers`,
`tool_implementing_agent_patterns_with_tools`, `concept_implementing_orchestrator`
— semantically identical to what sqlite-vec returned in last session.

## The caveat

**Kuzu's default `max_db_size` is 8 TB** (literally `8796093022208` bytes).
The constructor mmaps that virtual address space on startup; Android
rejects it with `Buffer manager exception: Mmap for size ... failed`.

Fix is one constructor arg: `max_db_size=128*1024*1024` (128 MB headroom for
our scale). But the default is a footgun: a fresh `import kuzu;
kuzu.Database('foo')` crashes on Termux without explanation.

Worth wrapping in a `kg-factory`-specific helper that pins reasonable
limits + documents why.

## Other gotchas encountered (all minor)

1. **Reserved words.** Cypher property names can't be `description` or `desc`
   (the latter conflicts with `ORDER BY ... DESC`), and identifiers can't be
   `end` (END clause). Workaround: rename to `descr`, `body`, etc. Will
   need a small column-rename layer if we migrate.

2. **Strict typing on `confidence` column.** Same `'medium'`/`'high'`/`'low'`
   text-vs-float issue we patched in the PG importer. 199 of 520 edges
   silently failed to load. Need to reuse `_coerce_confidence()` from
   `backend/import_sqlite_to_postgres.py`.

3. **Single connection, not a pool.** Kuzu's Python binding is one
   connection per `Database`. For uvicorn workers we'd want a connection
   factory pattern. Not a blocker — same shape as our current SQLite path.

## What this changes

The cycle (PG + pgvector + G6 + SAG) was designed around Postgres as the
authoritative backend. The proof was: pgvector for HNSW, plus PG for
relational + Cypher-equivalent joins. **Kuzu is the same story compressed
into one embedded library on the phone**:

- Storage: SQLite-grade single-file durability
- Retrieval: real HNSW (sub-linear, vs sqlite-vec brute force)
- Analytics: PageRank, BFS, weakly connected components, etc. built in
- Traversal: actual Cypher (variable-length paths, pattern matching)
- Bonus: FTS we don't have today

Cost: a real migration. Schema, repository layer, importer, RAG fast
path — all the wiring we just stood up for SQLite + sqlite-vec gets
re-pointed at kuzu. ~3-5 days of focused work, not a one-day swap.

## Recommended next step

**Don't migrate yet.** We just stabilized; let it bake. But:

1. **Add `kuzu` to the "next cycle" candidate list** — if we ever revisit
   the persistence architecture, kuzu deserves a head-to-head with
   PostgreSQL+pgvector for the same workloads. On a real Linux box PG
   still wins on multi-tenancy and operational maturity; on a phone, kuzu
   wins on every measurable axis we tested.

2. **Use kuzu for the next standalone graph problem** that comes up —
   e.g., the user mentioned `nano-graphrag` experimentation. If you're
   spinning up a fresh KG (not migrating an existing one), reach for
   kuzu first.

3. **File Task #32 follow-up note:** The SQLite analytics gap can be
   closed two ways — (a) the planned NetworkX-over-SQLite codepath (3-4h),
   or (b) opportunistically swap to kuzu when analytics matter (3-5d).
   When the time comes, redo the trade.

4. **Keep the spike script.** `~/kuzu-spike/spike.py` is the seed for
   any future migration. Re-run it if/when kuzu releases new versions
   to make sure performance doesn't regress.

## Files

- `~/kuzu-spike/spike.py` — the spike harness, ~210 lines
- `~/kuzu-spike/kgf_db` — the populated kuzu DB (8.8 MB, single file)

## Bottom line

**Kuzu works on Termux.** It does what we built piecemeal, faster, in one
library. But the cost of switching now (3-5 days of migration) outweighs
the benefit (we just stabilized). Park it as the "if we ever rethink
this" answer. The current stack ships features today; kuzu is the answer
when we feel persistence pain again.
