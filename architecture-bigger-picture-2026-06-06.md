# Architecture — Bigger Picture (2026-06-06)

> Companion read-out written by Claude after one full pass through `docs/architecture/`.
> Two parts: (A) what the ecosystem actually is, end-to-end, (B) how the docs are
> structured and what they're optimized for. Plus an honest read on the embedder /
> pipeline today before the planned Graph-RAG upgrade lands.

---

## A. What KG Factory is, as an ecosystem

KG Factory is a **graph-grounded knowledge workbench** with three loosely-coupled
layers plus a collaboration overlay. The doc cards expose the seams; the prose
fills them in. Reading the cards plus this report should be enough to navigate the
codebase without grepping.

### 1. The four planes

| Plane | Role | Concrete files |
|---|---|---|
| **Backend service plane** | FastAPI app, SQLite, all mutation policy | `backend/main.py`, `database.py`, `collaboration.py` |
| **Knowledge / RAG plane** | Embedders, retrieval, gap analysis, proposals | `backend/provider_router.py`, `kg_intelligence.py`, `rag_studio.py` |
| **Frontend workbench plane** | Vite + React Flow canvas, mobile-first shell, RAG Studio UI | `frontend/.../Layout.tsx`, `GraphView.tsx`, `ChatPanel.tsx`, `apiClient.ts` |
| **External agent plane** | Out-of-process collaborators (Claude scripts, future MCP, future AI-less workers) | `claude_integration/kg_context.py`, `kg_execute.py`, plus the **SAG** worktree work |

The architecture treats the backend as the **single point of truth for mutation
policy**. Every plane that wants to change graph state has to pass through one of
three boundaries:

1. **AI Proposal review** → `POST /api/ai/proposals` → `/approve`. This is the
   "thoughtful" path. The RAG pipeline ends here, not in the graph directly.
2. **`POST /api/command`** → privileged shortcut used by `kg_execute.py` and
   WebSocket flows. In the SAG cycle this got tightened from auto-execute to
   user-gated with audit + profile + tier policy on top.
3. **Layout persistence** → `/api/positions`, `/api/selections`, `/api/workflows`
   for non-graph state. Cheap, frequent, low-risk.

`POST /api/query` runs raw SQL but is restricted to `SELECT` — explicitly framed
in the docs as "powerful diagnostic interface, not a normal app feature."

That mutation discipline is the spine of the project. Everything else hangs off it.

### 2. How a piece of knowledge actually flows in

End-to-end, the canonical happy path for a new piece of structured knowledge:

```
text source (paste / file path)
  → rag_studio.add_project_source
  → rag_studio.run_pipeline_worker (background thread)
      ├─ chunk_text (re.sub whitespace → sliding window, configurable)
      ├─ provider_router.get_embedding_provider().embed()  ⟵ embedder seam
      │     persisted to bundle/embeddings/{run_id}.vectors.json
      ├─ llm_extract(chunks, schema, provider_id)          ⟵ LLM extraction
      │     ↳ falls back to heuristic_extract on miss
      ├─ patches_from_extraction → list of {op, type, payload}
      └─ kg_intelligence.create_proposal(patches=…)
        ↳ writes ai_proposals row + collaboration_events / audit
  → user reviews on `Review` task in frontend
  → /api/ai/proposals/{id}/approve → applied to graph (database.py)
```

The pipeline run is **idempotent only at the source level**, not at the chunk
level — re-running re-embeds everything for a run, but `rag_embeddings` uses
`(entity_kind, entity_id)` keyed by `provider_id:model_id:entity_id`, so per-node
embeddings *are* cached and content-hashed across runs.

### 3. How retrieval flows out (the read path)

The retrieval surface is `POST /api/rag/query` → `kg_intelligence.rag_query()`.
This path is *different* from the pipeline write path and worth naming explicitly:

```
query string
  → provider_router.get_embedding_provider(requested)
  → provider.embed_one(query, purpose="query")
  → for each node in DB:
        node_text = node_rag_text(node)
        node_vector = get_or_create_embedding(provider, "node", node.id, node_text)
        semantic = cosine_similarity(qv, node_vector)
        lexical  = lexical_score(query, node_text)
        score    = semantic * 8.0 + lexical
  → top-K candidates
  → 1-hop neighbor expansion using edge weight + edge text lexical score
  → returned with citations + neighborhood context
```

This is **classic hybrid retrieval (semantic + lexical) with single-hop graph
expansion**. It is not yet Graph-RAG in the strict sense — there's no
multi-hop reasoning, no community summaries, no PageRank/gravity-well retrieval,
no rerank. That's the upgrade you've already planned for.

### 4. The collaboration overlay (and where SAG sits)

`backend/collaboration.py` adds a real-time, multi-party state machine on top:

- `collaboration_context` — what the user is looking at right now (active node,
  selection, viewport, active database, active profile, session_id).
- `collaboration_messages` — chat between user and agent(s).
- `collaboration_commands` — proposed graph mutations awaiting user approval.
- `/ws/collaboration` — broadcast channel for envelope events.

In the main branch, this is the "Claude-scripts can read your context and chat"
layer. In the SAG worktree (`kg-factory-sag/`), this has been upgraded into a
proper multi-agent surface: envelopes, agent registry, profile-gated context
visibility, tiered UI directives, audit, persistent runtime config. SAG is best
understood as **the collaboration overlay growing safety rails around the
`/api/command` boundary** — same backbone, much tighter trust model.

The "intelligence-neutral" property SAG validated matters for the bigger picture:
because the trust/safety surface is *outside* the LLM, the same surface can be
driven by a bash script, an MCP server, or a future AI automation. The graph
doesn't care what's on the other end of the agent key.

### 5. The multi-database wrinkle

`backend/kg_databases.json` registers several KG databases **with different
schemas**. Most use `nodes/edges` with `source_id/target_id`, but `gemini_cli`
uses `from_node/to_node`, and `handbooks` renames the tables entirely to
`sections/relationships`. Code that joins edges has to consult the active
database's `schema_type` map, not hard-code column names. This is documented in
the project CLAUDE.md and is a real source of subtle bugs if forgotten.

This matters for Graph-RAG planning: any retrieval algorithm has to be
schema-aware or run only against the canonical schema. The current `rag_query`
uses `from_node/to_node` (line 481-482 of `kg_intelligence.py`), so it's
implicitly assuming one of the schemas — worth double-checking before the
upgrade ships.

### 6. The four `.env` files (footnote, but important)

`backend/main.py` and `backend/database.py` call `load_dotenv(override=True)`
**four times** in this order:

1. `backend/.env`
2. `frontend/knowledge-graph-factory/.env.local`
3. root `.env.local`
4. `backend/.env.local`

**Last one wins.** This is the kind of detail that bites silently if not
remembered. The CLAUDE.md preserves it; new docs should too.

---

## B. The doc format — what it's optimized for

Every doc opens with a YAML `ai_card` block. The format is deliberate, and after
reading all 14 docs I can confidently describe what it's doing.

### 1. The `ai_card` is the chunk seed

Each card has these load-bearing fields:

```yaml
ai_card:
  id: backend.embedders            # stable identifier (graph entity ID)
  kind: architecture_doc           # node-type classifier
  audience: [human, ai_agent, graph_rag]   # who this is written for
  status: implemented              # vs planning_ready, planned
  owner_area: backend              # subsystem grouping
  main_files: [...]                # code anchors (graph edges)
  public_interfaces: [...]         # contract anchors (graph edges)
  provides: [...]                  # capabilities (queryable facets)
  depends_on: [...]                # dependency anchors (graph edges)
  safe_edit_points: [...]          # actionable affordances
  risk_areas: [...]                # actionable warnings
  graph_rag_entities: [...]        # taxonomy hints for ingestion
  last_verified: 2026-06-04        # freshness signal
```

The intention is unambiguous: **the card is the RAG-ingestion handle**. The
prose below is the expanded context that gets chunked by `##` sections.
`graph-rag-readiness.md` makes this explicit:

> 1. Parse `ai_card`.
> 2. Store doc-level metadata.
> 3. Chunk by `##` sections.
> 4. Link chunks to files, endpoints, and DTOs mentioned in the card/prose.

### 2. What the format is optimized for (and gets right)

- **Token efficiency for AI agents.** Reading the cards before the prose is the
  documented "token strategy." For most tasks you can answer "where do I edit
  this?" from cards alone without loading the full doc.
- **Stable entity IDs.** `ai_card.id` is treated as the primary key — the
  graph-rag-readiness doc explicitly says "treat `ai_card.id` as stable, prefer
  appending new cards over renaming."
- **Risk/safety surface.** `safe_edit_points` and `risk_areas` are unusual
  fields in arch docs. They turn the docs into a **decision support system**
  rather than just description. This is the same instinct that drove SAG's
  tier-policy system — surface the policy where the decision is made.
- **Provenance.** `main_files` + `public_interfaces` + `depends_on` form a
  citation backbone. Every claim in the prose can be traced to a file or
  endpoint named in the card.
- **Status discipline.** `status: implemented` vs `planning_ready` is enforced
  ("Mark future behavior explicitly as future. Do not present roadmap items as
  implemented facts."). This is the right rule and is mostly respected today.

### 3. What the format is set up for but doesn't yet have

- **No embeddings of the docs themselves yet.** The `rag_embeddings` table
  stores embeddings for graph nodes and `fetch_rag_sources()` output, but
  there's no path that ingests `docs/architecture/*.md` into the graph. The
  `graph_rag_entities` taxonomy in each card describes what *would* be
  extracted — it's a contract waiting for an importer.
- **No `code-docs` project bound to this directory.** `rag_studio.py` has a
  `code-docs` template, but no auto-discovery of `docs/architecture/` as a
  source set.
- **Cards aren't currently parsed at runtime.** Nothing in the backend reads
  `ai_card.id` or `main_files` programmatically yet. They're a *promise* of
  ingestability, not an active index.
- **`last_verified` is manual.** No script checks doc-vs-code drift.
  `last_verified: 2026-06-04` is honest but optimistic — there's been
  meaningful SAG-shaped change since then, none of which has flowed back into
  these docs.

### 4. Small gaps worth naming

- The endpoint inventory in `backend/api-endpoints.md` is **two cycles behind
  current code** if you count SAG. None of the new SAG endpoints
  (`/api/messages/unread`, `/api/agent/ui`, `/api/snapshot`, etc.) are
  documented. That's expected — SAG is in a worktree — but worth flagging.
- `collaboration.md` still describes `collaboration_commands` as auto-execute;
  the SAG version is propose-then-approve.
- `database.md` lists 11 tables; SAG adds at least 4 more (`collaboration_events`,
  `agent_registry`, `audit_log`, `sag_runtime_config`).
- The `architecture.mmd` mermaid diagrams referenced from both READMEs don't
  exist yet (`ls docs/architecture/*/architecture.mmd` returns nothing).

---

## C. Embedder + pipeline — honest read

You said the embedders and pipeline "need work, obviously." I agree. Here's what
I see, in priority order:

### 1. Two parallel embedding paths

`rag_studio.run_pipeline_worker` embeds chunks → writes to a per-run JSON file
in `bundle/embeddings/{run_id}.vectors.json`. **Those vectors are never written
to the `rag_embeddings` table.** Meanwhile `kg_intelligence.rag_query` embeds
nodes via `get_or_create_embedding` against `rag_embeddings`.

The result: the pipeline produces vectors that retrieval never sees. Retrieval
re-embeds nodes from `nodes.rag_text` on first query and caches in
`rag_embeddings`. Chunks live in JSON-on-disk. This is a known split — the doc
card on `rag-pipeline.md` describes the bundle directory layout — but it means
**chunk-level retrieval is impossible today**. Retrieval only sees node-level
embeddings + lexical score on nodes/edges/sources.

This is the single biggest leverage point for the Graph-RAG upgrade. Either:
(a) write chunk vectors into a real vector store (sqlite-vec or pgvector), or
(b) hoist chunks to be first-class graph nodes that participate in `rag_query`.

### 2. Embedding-provider fallback is silent

`rag_query` has a try/except chain: requested provider → `onnx_minilm` → `local_hash`.
The user is never told which provider actually answered the query. The doc card
for `embedders.md` lists `provider status metadata` as a *capability*, so the
hook exists — it just isn't surfaced in retrieval responses. For a graph-RAG
upgrade you want every retrieved chunk tagged with the embedder that produced
it, so cross-provider mixing is debuggable.

### 3. Score formula is hand-tuned, undocumented

`score = semantic * 8.0 + lexical` (line 431 of `kg_intelligence.py`). The 8.0
is a magic number. The expansion score for neighbors is
`anchor_score * 0.35 + edge_weight + lexical * 0.5`. None of this is exposed
to the API or to docs. Any Graph-RAG rerank story has to either replace this
formula or wrap it.

### 4. Chunking is byte-window, not semantic

`chunk_text` does whitespace-normalize + sliding window with overlap. No
sentence boundary, no markdown heading awareness, no code-block awareness. For
a `code-docs` template this matters a lot — chunking through the middle of a
function signature destroys the very anchor the AI uses to find the function
later. The ai_card format itself hints at the right unit (one card = one
chunk + section chunks); the chunker should honor it for `.md` sources.

### 5. Extraction provider list is hardcoded

`generation_provider_status()` hardcodes gemini/openai/anthropic/heuristic. New
providers require code change. The embedder side has
`build_embedding_providers()` which is plugin-shaped; the extraction side
should mirror that pattern.

### 6. The heuristic extractor is a co-occurrence counter

`heuristic_extract` (rag_studio.py:771) builds entities from frequent terms
and infers relations from co-occurrence in chunks. It works as a fallback but
the relations it produces are low-signal and never confidence-thresholded
against a real schema. The `code-docs` template schema is unused here.

### 7. No re-ranker, no diversity, no MMR

Top-K is pure score sort. Two near-duplicate nodes will both make the cut.
Maximum Marginal Relevance or simple deduplication on `content_hash` would be
cheap wins.

---

## D. My read on where this is heading

You've described the next move as a Graph-RAG upgrade. From inside the code I
can see the *slots* that upgrade is supposed to fill:

- The `graph_rag_entities` taxonomy in every doc card is waiting to become real
  ingestion.
- The `Graph Ready` card in RAG Studio (front-end) and the `code-docs` template
  (back-end) are placeholders for code-aware ingestion.
- The `rag_embeddings` table already supports `entity_kind` so adding
  `chunk` / `doc` / `endpoint` kinds is non-invasive.
- The mutation-boundary discipline already has a proposal queue, so Graph-RAG
  output can flow through the same `create_proposal` → `approve` path the LLM
  extraction uses.
- SAG gives you an audited, profile-gated agent surface, so the **ingester
  itself can be an agent** with its own tier policy.

The biggest open question is whether the upgrade keeps SQLite + JSON or moves
to a real vector store. Today's JSON-on-disk vectors are fine for a few thousand
chunks; they aren't fine for the codebase + docs + handbooks at once. The
session-handoff file mentions postgres-pgvector and graph upgrade in the
filename — that's the right direction and the doc format is already
graph-rag-ready enough to ride along.

---

## E. What I'd want to confirm with you before going further

1. Is `docs/architecture/` the **only** target corpus for the Graph-RAG
   codebase docs flow, or does it also include `claude_integration/`, the
   `backend/*.py` docstrings, and the SAG handoff docs?
2. Does the upgrade keep SQLite as the vector store (with sqlite-vec) or move
   to pgvector? The `session-postgres-pgvector-g6-graph-upgrade-handoff.md`
   filename suggests the latter is already chosen.
3. Are the `ai_card` cards canonical going forward, or is there a richer
   metadata schema you want to evolve toward (e.g. semver, owner, slo)?
4. Should the chunker be made markdown-aware specifically for ingesting this
   `docs/architecture/` directory, or is that a generic upgrade?

Ready for the next instruction.
