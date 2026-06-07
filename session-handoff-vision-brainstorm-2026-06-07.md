# Session Handoff — Vision Brainstorm
**Date:** 2026-06-07
**Author:** Claude Opus 4.7 (1M context), session with Eyal
**Purpose:** Capture the user's vision for the next phase of kg-factory so a fresh-context Claude can pick this up and run with it. Pair-read with:
- `SAG-CYCLE-COMPLETION.md` (cycle 2026-06-06, what SAG already shipped)
- `docs/plans/termux-stability.md` (cycle 2026-06-07 stabilization)
- `docs/plans/frontend-touchup.md` (cycle 2026-06-07 UI work)
- `docs/plans/kuzu-spike.md` (next-cycle persistence candidate)
- `/storage/emulated/0/Download/claude-projects/ctx-system-formalization/ctx-contextual-embeddings-crystalization.md` (the named-attribute embeddings methodology)
- `~/voice-graph-rag/` (yesterday's voice-RAG prototype, separate repo)

This file is intentionally a vision-and-plan, not an implementation. The implementation belongs in a separate cycle plan once the user has read this and corrected my synthesis.

---

## 1. The vision in one sentence

> A **knowledge-graph workstation** where automated pipelines (extraction, embedding, RAG) do the heavy lifting they're good at, and a **human + SAG + Claude pair-session** does the contextual connection work that automation cannot — producing graphs whose value is the *fusion* of machine-inferred structure and human-anchored meaning.

Every clause is load-bearing. The rest of this document expands each one.

---

## 2. Why this session is the right moment to crystallize the vision

This session demonstrated, by accident, the actual user-facing thesis of the system:

1. User selected 3 random nodes on the canvas (`workflow_document_analysis`, `tool_core_file_operation_tools`, `pattern_automated_fixing`)
2. User asked a question in the inbox: "What is the connection between the 3 nodes I chose?"
3. I (the external reasoner) read SAG's `/api/snapshot` with the bootstrap key, found the selection event trail, materialized the user's selection at the message timestamp
4. I queried the graph data directly (sqlite + `edges` table) to trace direct edges + 1-hop and 2-hop bridges
5. The answer was "no connection by the graph data, AND `tool_core_file_operation_tools` is an orphan umbrella node" — a real data-quality finding the user would not have surfaced without asking
6. User revealed *afterward* that the nodes were random — the demo proved the workflow works **with no pre-seeded scenario**

The user explicitly said: *"thats why i originally came up with it"* — referring to this exact reasoning loop.

**What this means for the handoff:** the SAG + selection + agent-reads-context + graph-query-grounded-answer chain is the load-bearing primitive of the workstation. Everything else (multiple KG types, personas, voice, manual studio, embedder pipeline) is application-layer composition on top of that primitive.

---

## 3. The "human connection" thesis (in the user's words, expanded)

User text (lightly cleaned):

> i see a workstation for knowledge-graphs, many types, agentic workflows, RAG, Personas, documentation, with embedder pipeline, vectors and a manual studio, where can start with single node, and build from there, or edit/add/remove nodes, connect edges. and i also have ~/voice-graph-rag a demo for voiced graph-rag pipeline i made yesterday — only did once but it has graph rag. should at least. — complex personas. — that way we use the systems pipeline, then i go over with you using SAG to make the manual connections AI can't, the human connection. — architectures could be planned this way, — we create a custom layer of embeddings that we decide the contextual connections.

Decomposed:

### 3.1 The pipeline does the obvious
- Ingest documents
- Extract entities, types, relationships
- Run embeddings (multiple kinds — neural via ONNX/sqlite-vec, named-attribute via ctx methodology)
- Generate proposals for edges based on semantic / embedding / co-occurrence signals
- Surface gaps (orphan nodes, missing edge types, low-confidence relationships)

### 3.2 The human + SAG closes the loop
- The user surveys the auto-generated graph in the manual studio
- For each gap or low-confidence area, the user opens a pair-session with Claude (via SAG context streaming)
- Together they:
  - Add edges the pipeline missed (intuitive human connections)
  - Refute edges the pipeline asserted but human reads as wrong
  - Score named dimensions (per ctx-contextual-embeddings methodology) where domain context matters
  - Annotate WHY the connection exists in human-legible terms
- The human's reasoning is captured as an `audit_log` event tied to the edge — so the graph remembers not just *what* connects, but *why a human said so*

### 3.3 The fusion produces a better graph than either alone
- Pipeline-only graphs are dense but contain spurious edges (correlation-not-causation)
- Human-only graphs are accurate but sparse (humans don't have time to enumerate everything)
- Fused graphs have **pipeline's coverage with human's discrimination**, plus per-edge provenance

This is qualitatively different from "AI-assisted manual graph editing." The user IS the discrimination layer; SAG carries enough context that Claude doesn't have to re-explain what they're looking at.

---

## 4. Current state inventory (post-this-session)

### 4.1 Shipped and live (the substrate)

| Component | State | File pointers |
|---|---|---|
| FastAPI backend on Termux | ✅ stable, RSS ~130MB idle | `backend/main.py` |
| SQLite persistence backend | ✅ default, `integrated-kg.db` | `backend/database.py` |
| Postgres+pgvector backend (dormant) | ✅ code-complete, paused on phone | `backend/repository_pg.py`, `backend/db_postgres.py` |
| sqlite-vec embedding repo | ✅ live, 308 vectors stored | `backend/embedding_repo_sqlite_vec.py` |
| Embedding provider chain | ✅ ONNX + GGUF + local_hash + Gemini + OpenAI | `backend/provider_router.py` |
| RAG retrieval (semantic + graph + lexical) | ✅ working via sqlite-vec fast path | `backend/kg_intelligence.py:rag_query` |
| **SAG core** — agent registry, audit log, events, profiles, runtime config | ✅ shipped cycle 2026-06-06 | `backend/collaboration.py`, `backend/main.py` SAG routes |
| **SAG context** — `selected_nodes`, `active_node`, `view_mode` captured as time-stamped events | ✅ proven this session | `/api/snapshot`, `/api/context` |
| **SAG directives** — 14 directives across 4 tiers, pause + token bucket + Claude Controls UI | ✅ shipped | `backend/main.py`, `frontend/.../ClaudeControlsPanel.tsx` |
| **AI-less worker pattern** — bash scripts can drive the UI same as Claude | ✅ proven Checkpoint C | `backend/ai-less-worker-demo.sh` |
| Frontend: React Flow + G6 renderers, theme picker (Default/Dossier), auto-layout, resizable panel | ✅ shipped today | `frontend/.../components/` |
| Multi-DB registry (graphs in different schemas) | ✅ live | `backend/kg_databases.json`, `/api/kg/databases/activate` |
| Mobile dogfood loop (Termux + browser) | ✅ working | this session validated |

### 4.2 Built but not wired through to the vision

| Component | What it lacks |
|---|---|
| `/api/messages` chat storage | **No agent loop** reads new messages and responds. Storage-only. |
| `/api/snapshot` (SAG) | Only Claude-in-CLI reads it; no in-app agent that consumes it for autonomous responses |
| `RAG retrieval` | Triggered by `/api/rag/query` from the UI, not by inbox messages |
| `Manual studio` | Doesn't exist yet as a distinct surface. Node CRUD is buried in the inspector. No "start from single node" mode. |
| `Persona system` | Voice-graph-rag has one persona (Eyal). No registry of personas. No way to switch active persona in kg-factory. |
| `Named-attribute embeddings (ctx methodology)` | Not implemented in kg-factory. The doc exists. The retrieval substrate exists. The dimension schema + scoring tool does not. |
| `Voice interface` | Separate repo (`~/voice-graph-rag`). Not integrated with kg-factory. |
| `Edge-proposal pipeline` | The cycle shipped AI proposal review (`/api/ai/proposals`) but no automated *proposer*. Proposals come from external Claude via `/api/command`. |

### 4.3 Identified data-quality issues (this session)

| Issue | Surfaced by | Fix |
|---|---|---|
| 89 orphan edges (endpoints not in `nodes`) | PG importer | Already filtered in importer |
| Orphan **nodes** (e.g., `tool_core_file_operation_tools`) — exist but have zero edges | This session's selection demo | Filter in importer + flag in UI |
| Umbrella nodes without `contains` edges to instance nodes | Same | Add `is_a` / `contains` edge type or remove umbrellas |
| `confidence` column had categorical strings (`high`/`medium`/`low`) cast to float | PG importer | `_coerce_confidence()` mapped to 0.9/0.6/0.3 |
| ChatPanel doesn't attach `selected_nodes` to outgoing messages | This session, inbox demo | 5-line fix in `ChatPanel.tsx` |

---

## 5. Component-by-component vision

This section walks each component the user named, defines what "done" looks like, and notes the gap from today.

### 5.1 Multi-type knowledge graphs

**Vision:** the workstation hosts many KGs with different schemas — code KG, clinical KG, product catalog KG, persona KG. Switching active KG retargets the entire surface (canvas, embeddings, RAG, agents).

**Today:** `kg_databases.json` registers 5 KGs with different `schema_type` values. `/api/kg/databases/activate` switches the active one. Schema variant normalization works in the importer.

**Gap:** the UI doesn't make the active KG visible enough. A user looking at the canvas can't tell at a glance which KG they're on. Status indicator could show it. The renderer's color palette could shift per KG.

### 5.2 Agentic workflows

**Vision:** agents (LLMs or AI-less workers) operate on the graph: propose edges, score dimensions, traverse paths to answer queries, run scheduled passes.

**Today:** the AI-less-worker pattern is proven. SAG accepts directives and audit-logs everything. External Claude (me, in CLI) can drive via `/api/command` and `/api/agent/ui`.

**Gap:** no agent **runtime** that lives inside or alongside the backend, polls `/api/messages` for unread user input, calls `/api/snapshot` for SAG context, dispatches the appropriate workflow (RAG query / graph traversal / proposal), and writes the response back to `/api/messages` as sender='claude' or sender='agent_<name>'.

**The simplest agent runtime** would be ~100 lines of Python:
```python
# pseudo-code
while True:
    unread = http.get('/api/messages?unread=1')
    for msg in unread:
        ctx = http.get('/api/snapshot', headers={'X-Agent-Key': KEY})
        intent = classify(msg.text, ctx)
        if intent == 'connection_query':
            result = trace_graph_connection(ctx.selected_nodes)
        elif intent == 'rag_query':
            result = http.post('/api/rag/query', json={'query': msg.text})
        # ...
        reply = render_reply(result, ctx)
        http.post('/api/messages', json={'sender': 'agent_default', 'message': reply, 'highlight_nodes': ctx.selected_nodes})
        http.post(f'/api/messages/{msg.id}/read')
    sleep(2)
```

This is the **most user-facing high-leverage missing piece**.

### 5.3 RAG

**Vision:** graph-grounded RAG over the active KG, using both neural embeddings (sqlite-vec / pgvector) and named-attribute scores (ctx). Hybrid retrieval: `α·vector + β·bm25 + γ·graph_distance + δ·named_attribute_cos`.

**Today:** semantic + lexical + graph expansion is live in `kg_intelligence.rag_query`. Neural via sqlite-vec. Lexical via hand-rolled `lexical_score`.

**Gap:** named-attribute dimension scoring not implemented. BM25 hand-rolled instead of `rank-bm25` (already installed). Hybrid weights are hard-coded.

### 5.4 Personas

**Vision:** persona = a bundle of (KG, embedding profile, system prompt, voice config, agent runtime config) addressable by name. "Talk to Eyal" loads Eyal's persona; "Talk to family-understanding-trauma" loads that one.

**Today:** voice-graph-rag has one persona baked into the config. kg-factory has no persona concept.

**Gap:** need a `personas` table (or directory of JSON/markdown) + a persona-switcher in the UI + the persona drives which KG is active, which embedder is used, which prompts get attached to agent messages.

### 5.5 Documentation

**Vision:** docs are first-class graph citizens. `docs/architecture/*.md` already has `ai_card` blocks; the cycle's "architecture-doc ingestion" (Commit 13) embeds these into the graph. A doc edit propagates to the graph, and graph queries can cite docs.

**Today:** the ingestion exists. The propagation does not — docs are ingested once on demand.

**Gap:** file-watcher that re-ingests on doc edits. Bidirectional links so a node displays its citing docs.

### 5.6 Embedder pipeline

**Vision:** swappable embedders (ONNX MiniLM, GGUF BGE, GGUF Qwen, Gemini, OpenAI, *and* named-attribute) chained or fused. Each KG can pin its own embedder. The pipeline runs as a background job (re-embed on doc change, re-score named dims on dimension schema change).

**Today:** `provider_router.py` chains 5 providers. `cli_embed_corpus.py` and `cli_embed_corpus_sqlite_vec.py` are one-shot scripts.

**Gap:** named-attribute embedding generator (Claude-driven, batch). Background re-embedding service. Per-KG provider pinning in `kg_databases.json`.

### 5.7 Vectors (multi-kind)

**Vision:** the storage layer holds multiple vector kinds per item: neural-384, named-attribute-30, maybe also TF-IDF, also future. Retrieval can fuse them.

**Today:** sqlite-vec stores 384-dim neural vectors keyed by (entity_kind, entity_id, content_hash, model_version). The `model_version` column already discriminates.

**Gap:** a different `model_version` for named-attribute embeddings (e.g., `ctx_v1_30d`). The current schema supports it; no code writes it.

### 5.8 Manual studio

**Vision:** a UI mode where the user starts from a single node, builds outward by adding nodes one at a time, connecting edges manually, scoring dimensions interactively. This is the "human connection" surface — opposed to the "browse the auto-generated graph" surface.

**Today:** the inspector panel has node CRUD via the AI Proposals flow. No "start from blank, add one node, expand outward" mode.

**Gap:** new task tab "Studio" (next to Build/Graph/Query/Review/More). New canvas mode where the default render is empty + a "+ first node" affordance. Node-add via form. Edge-add by drag between nodes. Dimension scoring inline.

### 5.9 Voice interface

**Vision:** the existing `~/voice-graph-rag` becomes the voice-front for kg-factory. Speak a query → Gemini Live transcribes → routed through `/api/rag/query` or `/api/messages` → response synthesized back as voice.

**Today:** voice-graph-rag is standalone with its own backend and embeddings. Not integrated.

**Gap:** point voice-graph-rag's `/api/rag/retrieve` at kg-factory's `/api/rag/query`. Auth via SAG agent key. The frontend doesn't need to be in kg-factory — voice can stay a separate surface.

### 5.10 Custom layer of contextual embeddings (the ctx methodology)

**Vision:** per the ctx-contextual-embeddings doc — Claude scores named dimensions during sessions, the scores ARE the embedding, low-dimensional + interpretable + auditable + cheap.

**Today:** the methodology is documented. Not implemented in kg-factory.

**Gap:** define a starter dimension schema (probably ~20-30 dims) for the integrated graph's domain. Build a scoring tool (Claude reads a node, writes scores into `vec_embeddings` with a `model_version='ctx_v1'` discriminator). Add a fusion weight to `rag_query` for cosine-over-ctx-vectors alongside cosine-over-neural-vectors.

---

## 6. The implementation plan

Three tiers, ordered by leverage. Each tier ships visible progress, each can be paused between tiers without leaving half-built infrastructure.

### Tier I — Close the agent loop (~3-5 days)

The biggest gap. Without this, the workstation is a manual tool. With this, every other component activates.

1. **ChatPanel attaches `selected_nodes` to messages on send.** 5 lines, biggest fidelity gain. `frontend/.../ChatPanel.tsx`.
2. **Inbox-responder agent daemon.** ~150 lines of Python. Polls `/api/messages?unread=1`, reads `/api/snapshot` for context, classifies intent (RAG / connection-query / propose-edge), dispatches to the right backend handler, writes reply. Lives in `backend/agents/inbox_responder.py`. Routed through `litellm` so it can use Gemini / Anthropic / local Qwen interchangeably.
3. **Marking-read endpoint.** `POST /api/messages/<id>/read` — likely exists, verify. If not, add.
4. **Frontend renders agent replies live** via WebSocket envelope. Should already work via existing `/ws/collaboration` — verify.

**Verification:** select 3 nodes, type "what connects these?" in the chat, get a real reply within ~5 seconds without me running SQL by hand.

### Tier II — Manual studio + persona (~1-2 weeks)

Once the loop closes, the user can finally do the human-connection work the system was designed for.

1. **New task tab: Studio.** A canvas mode where:
   - Default state: empty canvas + a single "+ first node" button
   - Node-add: form with name + type + optional description + optional starter dimensions
   - Edge-add: drag between two nodes; type picker; weight + confidence sliders
   - Dimension scoring: inline panel that lists the active dimension schema and lets the user score the current selection
2. **Persona registry.** Per-KG JSON file or DB table: `personas/eyal.json` etc. Switcher in header next to KG database picker. Switching persona loads its embedder profile + system prompt + voice config + agent runtime config.
3. **Named-attribute dimension schema** for the integrated KG. ~20 dims. Stored in `dimensions.json` at repo root.
4. **Claude-driven dimension scoring tool.** Background pass that scores each node against the dimension set. Persists to `vec_embeddings` with `model_version='ctx_v1_30d'`.
5. **Hybrid retrieval fusion** in `rag_query`: add a `gamma_ctx` weight to `cosine(query_ctx_vec, item_ctx_vec)`.

**Verification:** in Studio mode, create a 5-node graph from scratch with all edges drawn by hand + all dimensions scored. Then run a RAG query against it and get topology-aware results that *also* honor dimension similarity.

### Tier III — Voice + automation + replay (~2-3 weeks)

The polish phase. Each of these is independently valuable; pick the one that excites you most.

1. **Voice integration.** Point `voice-graph-rag` at kg-factory's `/api/rag/query`. Add SAG agent key auth on the call. Voice becomes a third input modality alongside text and selection.
2. **Edge-proposal pipeline.** Background pass: for each pair of nodes, score `(graph_distance, semantic_sim, ctx_sim, lexical_sim)` and submit pairs that are semantically close but graph-far as AI proposals (queues for human review in the existing proposal UI).
3. **Session replay.** Stage 11 of original SAG plan deferred this. Use the event envelope log to replay a session. Useful for onboarding, for auditing, for "show me what the user was doing yesterday."
4. **MCP server wrapper for SAG.** Was tagged as "next big project" in SAG-CYCLE-COMPLETION.md §9.2. Wraps existing SAG routes as MCP tools so any MCP-aware client (Claude Code, Cursor) can consume them.

---

## 7. Open questions for the brainstorm

These need user input before Tier I can land cleanly.

1. **Where does the agent daemon run?** As a subprocess of `main.py` (simplest, dies with backend), a `runit` service (survives backend restarts but adds ops surface), or a separate Python script the user starts (most flexible, least automatic)?
2. **Which LLM provides the inbox-responder's reasoning?** Local Qwen 3.5 9B (free, offline, slower), Gemini Flash (cheap, fast, online), Claude (best reasoning, costliest)? Or persona-driven — each persona's config picks?
3. **The dimension schema for the integrated graph — should I propose one in this session, or should the user define it?** Per ctx methodology, the dimension set is the *vocabulary of human meaning* for the domain. Worth a dedicated design session.
4. **Should personas be tied 1:1 with KGs, or N:M?** "Eyal" persona might want to access multiple KGs (kg-factory's integrated, voice-graph-rag's family-understanding). 1:1 is simpler; N:M is more flexible.
5. **What's the right edge-proposal pipeline trigger?** On node-add, on idle backend, on a button click, on a cron? Each has tradeoffs.
6. **Voice integration scope — read-only or write-capable?** "Speak a query" is trivial. "Speak an edge: X requires Y" is harder but matches the human-connection thesis better.

---

## 8. What a fresh-context session should do first

If you're a Claude session opening this file cold, do these in order:

1. **Read `SAG-CYCLE-COMPLETION.md`** end-to-end. This is the ground truth on what SAG actually is. Don't read it as historical — read it as the API definition.
2. **Skim `ctx-contextual-embeddings-crystalization.md`** sections 1-2. You don't need the full 41KB to understand the methodology — the operational definition in §1.1 plus the write-IS-the-embed pattern in §2.1 is enough.
3. **Run a real query against the running backend** to verify it's alive:
   ```sh
   curl -s http://127.0.0.1:8000/api/health     # 308 nodes, 609 edges
   curl -s -H "X-Agent-Key: 60qq5X2N0ED5imA1anzDOLMiGpY1cgogN1YPy0J4TC0" \
         http://127.0.0.1:8000/api/snapshot | python3 -m json.tool | head -50
   ```
4. **Ask the user which Tier they want to start with.** I'd default to Tier I (close the agent loop) because nothing else activates until that loop closes. But the user's energy is the real signal.
5. **Before writing code**, propose a refined plan as a Cascade task list (one task per Tier I sub-item, with a dogfood gate between Tier I and Tier II). Do not start coding without that plan being approved.

---

## 9. Things to NOT do (failure modes spotted)

Lessons baked in from prior cycles, worth pinning here:

- **Don't add a new persistence backend mid-flight.** Postgres-on-Termux ate 8 hours of stability work this session. The next backend (kuzu, neo4j, anything) needs its own cycle with its own time-box.
- **Don't expand the agent runtime past "responder" without a use-case.** Tier I builds one specific agent (inbox responder). It is tempting to generalize immediately. Don't — the second agent will tell you what's *actually* shared with the first.
- **Don't ship UI changes without a dogfood gate on the actual phone.** This session validated 3 phases with dogfood gates between them; that pattern works. Skipping gates between Tier I → II → III would re-introduce the "ship 14 commits without anyone clicking anything" bug.
- **Don't conflate the renderer toggle with the theme picker.** They're orthogonal axes. The Phase-3 work establishes engine (React Flow / G6) and theme (Default / Dossier) as separate menus. Future additions belong on one axis or the other, not a third.

---

## 10. The one-paragraph summary

The workstation already has the bones: SAG captures human context, sqlite-vec carries semantic vectors, multi-DB registry hosts different KGs, frontend renders two engines × two themes. What's missing is the **agent loop that closes user-message → SAG-context-read → graph-query → reply**, and the **manual studio where humans add the connections automation misses**. Tier I builds the loop (~3-5 days). Tier II builds the studio + named-attribute embeddings + personas (~1-2 weeks). Tier III adds voice, proposal pipeline, replay (~2-3 weeks). The thesis to defend at every step: the value isn't pipeline-or-human, it's the *fusion*, and SAG is the surface where fusion happens.

---

**End of handoff. Next session, start at §8.**
