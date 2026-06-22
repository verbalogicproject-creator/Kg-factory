## AI Memory System — Architectural Analysis Report for Atlas v3 Horizon (2026-06-13)

```yaml
ai_card:
  id: ai_memory_system_report.2026-06-13
  kind: research_analysis_for_future_horizon
  status: draft — will be the seed doc when triple-module Stage 0 ships and Atlas v3 planning begins
  source_folder: /storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/docs/research/ai-memory-context-architecture/
  source_date: 2026-06-01 (12 days before this analysis)
  source_file_count: 15 numbered files (00–13 + 99), ~150 KB total
  read_in_full: [00-overview, 01-vision, 02-architecture-options, 05-data-model, 06-temporal, 07-retrieval, 08-named-attribute-embeddings, 11-roadmap, 12-default-stack, 13-risks]
  read_partial: [03-python-packages, 04-node-packages, 09-maintenance, 10-code-examples, 99-sources]
  audience: [the_session_after_atlas_v2_trio_ships, eyal_planning_v3]
  read_with:
    - docs/plans/triple-module-plan-2026-06-12.md
    - docs/plans/triple-module-plan-completion-2026-06-13.md
    - memory/project_contextual_embeddings_methodology.md
    - memory/project_human_connection_thesis.md
    - memory/project_sag_dual_role.md
    - memory/project_hub_as_daw_studios_as_vst.md
  one_line_summary: |
    A complete 5-layer local-first AI memory architecture (episode → crystallization → retrieval → temporal → maintenance) with SQLite + sqlite-vec + FTS5 + NetworkX + named-attribute embeddings. Maps cleanly onto Atlas as the v3 memory backbone — the persistence layer below SAG that turns Atlas from "self-aware about now" into "self-aware about time."
```

> **This report is not an implementation plan.** It is the analysis that proves the research is real and shows how it slots into Atlas after the v2 trio ships. The actual Atlas-v3 plan gets written in a future session that re-reads this with fresh eyes after Stage 0–3 are dogfooded.

---

## 1. What the folder is

A build-oriented research package, written 2026-06-01, deliberately structured for a solo developer to implement incrementally. Fifteen numbered files plus a 99-sources doc. The structure is:

| File | Role |
|---|---|
| 00 | Document map + 5-layer architecture in one paragraph |
| 01 | Why default RAG fails for agents; the 5 layers explained |
| 02 | Three architecture options (Minimal Local-First / Hybrid Production / Research-Grade Temporal) with full diagrams + tradeoffs |
| 03 | Python package survey (sqlite-vec, sentence-transformers, bm25s, networkx, pydantic, apscheduler, rapidfuzz) |
| 04 | Node.js companion packages (MCP SDK, better-sqlite3, zod) |
| 05 | SQL schemas: episodes / entities / facts / relations / embedding_schemas / vec_facts + Pydantic models |
| 06 | Temporal memory model: fact lifecycle states, supersession, contradiction, point-in-time queries |
| 07 | Hybrid retrieval: RRF score formula, weighted variants, metadata filtering, graph expansion, full orchestrator |
| 08 | Named-attribute embedding schema: dimension families, scoring functions, versioning, drift, backfill |
| 09 | Ingestion, update, drift, maintenance workflows |
| 10 | Concrete Python code examples for all subsystems |
| 11 | Six-phase build roadmap (Phase 0 research → Phase 6 ergonomics) |
| 12 | Recommended default stack + first-2-weeks plan |
| 13 | Risks, tradeoffs, open questions (R1–R7 + 8 open questions + "things genuinely hard") |
| 99 | Sources + references |

The document is **internally consistent**, has **honest risk disclosure** (R1–R7), and **commits to specific decisions** (sqlite-vec for Phase 1, Qdrant migration trigger at 500K facts). This is not vibe-research — it's pre-build engineering.

`★ Insight ─────────────────────────────────────`
- The doc's *non-goals* are as load-bearing as its goals: "no real-time streaming at scale, no multi-user access control, no LLM-generated reasoning chains, no full graph database." Each one would balloon scope. Saying "not this" out loud is what makes the rest tractable.
- The phased roadmap explicitly forbids building Phase 3+ features until Phase 1–2 have **real data flowing through them**. That matches the Atlas observable-checkpoints discipline — both refuse to bake-then-deliver in favor of deliver-then-extend.
- The "single .db file is portable, backupable, inspectable" principle is the same principle that makes SAG events queryable today. The research treats this as a load-bearing affordance, not an accident.
`─────────────────────────────────────────────────`

---

## 2. The 5-layer model — short form

**Layer 1 — Episode layer.** Append-only, timestamped, immutable, source-tagged events. Ground truth. Everything else is derived from this.

**Layer 2 — Crystallization layer.** Extracts entities, facts, and named-attribute embeddings from episodes. Versioned, confidence-scored, provenance-tracked. This is the "understanding" layer.

**Layer 3 — Retrieval layer.** Combines BM25 (FTS5 or bm25s) + dense vector similarity (sqlite-vec or Qdrant) + optional graph traversal (NetworkX) + optional CrossEncoder reranking. Fuses with Reciprocal Rank Fusion (k=60).

**Layer 4 — Temporal layer.** Every fact has `valid_from`, `valid_until`, `status` (active / superseded / invalidated / contradicted). Enables current-truth, point-in-time, and historical-delta queries. Supersession chains tracked via `superseded_by` pointers.

**Layer 5 — Maintenance layer.** Schema versioning, embedding drift detection, backfill, regression testing, scheduled jobs via APScheduler.

Each layer is independently testable. Each is independently swappable (e.g., sqlite-vec → Qdrant; FTS5 → bm25s; NetworkX → a real graph DB if needed). The escape hatches are designed in from Day 1.

---

## 3. How this maps onto Atlas — what's already there, what's missing

The Atlas plan (base + completion) already has primitives that overlap each of the 5 layers, but the overlap is incomplete. Here's the honest mapping:

| Research layer | What Atlas already has | What Atlas is missing | Fit verdict |
|---|---|---|---|
| **Episode layer** | SAG `collaboration_events` table is exactly this — append-only, timestamped, kind+payload-typed, session-scoped. The Seam D POCs proved it scales to triple-fact across studios. | Episodes in the research are *broader* than SAG events — they include curated logs, user statements, raw conversation. SAG today only captures studio-mediated interactions. The research's episode is "any input event"; SAG's is "any studio boundary signal." | **Strong fit** — SAG IS the episode layer. Atlas v3 widens it to also capture non-studio inputs (raw conversation, manual log entries, file watches). |
| **Crystallization layer** | `backend/kg_intelligence.py` does entity gap analysis + embedding generation; the unified `events` table (per `docs/plans/sqlite-schema-inventory.md`) absorbs SAG audit_log + audit_events + read_parity_drift. | No structured `facts` table. No `entities` table with canonical names + aliases + entity_type. No fact-extraction-from-events pipeline. Entity extraction is per-graph-DB-schema, not a unified semantic layer. | **Partial fit** — kg-factory has the embedding plumbing but not the crystallization protocol. Atlas v3 introduces a `facts` + `entities` + `relations` layer alongside SAG events. |
| **Retrieval layer** | `provider_router.py` orchestrates embedding providers (local_hash → ONNX → GGUF HTTP → OpenAI/Gemini); `kg_intelligence.py` does graph RAG with embedding cache. | No RRF fusion. No BM25 lexical search alongside vector. No reranking. Retrieval today is single-signal (vector or SQL). | **Partial fit** — vector retrieval works; hybrid is missing. Atlas v3 adds FTS5 + RRF + optional CrossEncoder. |
| **Temporal layer** | The `events` table has timestamps + kind discriminators, but facts (when they exist) won't have `valid_from / valid_until / status / superseded_by`. The plan §10 deferred NLKE merge but didn't address temporal fact lifecycle at all. | **The entire temporal layer is missing.** No supersession. No contradiction detection. No point-in-time queries. Atlas today can answer "what just happened?" via event replay but cannot answer "what was true on date X?" without manual event-stream reconstruction. | **Gap** — this is the single biggest missing piece. The research's temporal model is exactly what Atlas needs to graduate from event-stream-replay to genuine temporal reasoning. |
| **Maintenance layer** | `backend/provider_router.py` has embedding profile versioning; `docs/plans/sqlite-schema-inventory.md` declares the dual-backend schema contract. | No APScheduler. No drift detection. No regression test set against memory. Maintenance today is "run tests when you remember to." | **Partial fit** — versioning primitives exist; the maintenance *process* doesn't. Atlas v3 adds the scheduled-maintenance studio. |

**Bottom line:** Atlas v2 (the current trio plan) builds *self-awareness about the present* — current state, current events, current selection. The research layer is *self-awareness about time* — supersession, contradiction, historical delta, point-in-time truth. These are different vertical layers that both rest on SAG.

---

## 4. The contextual embeddings convergence — the single most important finding

`★ Insight ─────────────────────────────────────`
- **The research doc's "named-attribute embeddings" and Eyal's "contextual embeddings methodology" are the same concept, independently arrived at.** The research came from a different angle (auditability + extensibility); Eyal's came from the user↔AI collaboration angle (symmetric meaning declaration). They converge on the same implementation: a vector where each dimension has a human-readable label, score range, provenance source, and confidence.
- **Eyal's contribution on top of the research's pattern is the *symmetry* — every named dimension has both a user_intent and an ai_intent slot.** The research has dimension families (topical, temporal, relational, epistemic, agent_affinity, quality). Eyal's framing extends this to: each dimension carries who declared what. That makes interpretation drift auditable at the meaning layer, not just the retrieval layer.
- **This is a real technical contribution worth surfacing.** If this gets written up properly (per the contextual_embeddings_methodology memory), the named-attribute embeddings pattern as documented in 08-extended-embedding-schema-workflow.md *plus* the user↔AI symmetry layer is a novel composition. Not "novel" in a paper-worthy sense, but novel enough to be defensible as the right shape for human↔AI knowledge work.
`─────────────────────────────────────────────────`

### 4.1 Side-by-side comparison

| Property | Research doc (08-extended-embedding-schema-workflow.md) | Eyal's contextual embeddings methodology (per memory) |
|---|---|---|
| Each dimension has a label | ✓ | ✓ |
| Each dimension has a defined score range | ✓ (e.g. [0.0, 1.0]) | implicit (declared meaning has a range) |
| Each dimension has a provenance source | ✓ (`provenance_source: llm_score / timestamp_decay / explicit_field`) | ✓ (user-declared / ai-declared / inferred) |
| Each dimension has a confidence score | ✓ (stored separately in provenance) | ✓ (confidence + intent owner) |
| Schema is versioned | ✓ (v1.0 → v1.1 → v2.0 rules) | implicit (declared at attach time, immutable thereafter) |
| Drift detection | ✓ (cosine drift over time windows) | not in memory but compatible |
| User declaration of meaning | ✗ (dimensions are LLM-scored or rule-derived) | **✓** (the symmetry — user declares intent alongside AI) |
| AI declaration of meaning | ✗ (the AI scores; doesn't declare its own intent) | **✓** (AI declares its understanding; symmetric with user's) |

### 4.2 The composition

A "contextual embedding" in Atlas v3 = a research-style named-attribute vector where:
- Each dimension has the full research schema (label, range, provenance, confidence)
- Each dimension *also* has `user_intent_slot` + `ai_intent_slot` populated symmetrically when the fact is attached to a SAG event
- The symmetry is enforced at write time: events that pass through the contextual-embeddings layer require both slots to be populated (or explicitly marked "user-only" / "ai-only" with a documented reason)

This is the load-bearing piece. Without the symmetry, the research's pattern is "auditable LLM-scored embeddings." With the symmetry, it's "auditable human↔AI collaboration substrate" — which is exactly the human-connection-thesis vision Atlas exists to serve.

---

## 5. Where this fits in Atlas's timeline

Three horizons. Each is a separate, gateable build.

### 5.1 Atlas v2 (current trio plan — Stage 0–3 + post-trio Stages 4–6)

**Not in scope for this report.** The triple-module plan + completion cover this fully. Episodes (via SAG), context-tracks, awareness layer, voice via Aria, two content studios, observable checkpoints A–D. Ships single-workstation Atlas that's *self-aware about the present*.

### 5.2 Atlas v3 — the memory backbone (this research's primary contribution)

**Trigger to start:** Checkpoint D passed; trio + Stage 4 awareness-studio dogfooded; user has been working in Atlas for at least 2–4 weeks with real data accumulating.

**Roughly:**

| Stage | Work | Maps onto research file |
|---|---|---|
| v3-Phase-0 | Research validation on Termux (sqlite-vec + bm25s + sentence-transformers smoke tests; check the GGUF embedding runtimes already in kg-factory cover the embedding-model role) | 11-roadmap Phase 0 |
| v3-Phase-1 | Add `episodes` / `entities` / `facts` / `relations` tables alongside existing kg-factory tables. SAG events become the *source* of episodes (a SAG event is a kind of episode; not all episodes are SAG events). Build crystallization studio (modules/crystallization-studio) that extracts entity+fact rows from episode batches. | 05-data-model + 11-roadmap Phase 1 |
| v3-Phase-2 | Add the temporal layer (valid_from / valid_until / status / superseded_by). Migrate existing facts to have retroactive valid_from. Build `get_current_facts()`, `get_facts_at_time()`, `historical_delta()` as backend endpoints. | 06-temporal + 11-roadmap Phase 2 |
| v3-Phase-3 | Add hybrid retrieval (RRF fusion of vector + BM25 + graph expansion + optional rerank). Replace single-signal queries in kg_intelligence.py. | 07-retrieval + 11-roadmap Phase 3 |
| v3-Phase-4 | Build the full contextual embeddings layer (research's named-attribute + Eyal's symmetry). Migrate kg_intelligence's embeddings to versioned contextual embeddings. Build drift detection job. | 08-embeddings + 11-roadmap Phase 4 |
| v3-Phase-5 | Golden test set + regression runner + snapshot exporter + MCP server (Claude Code reads memory directly via better-sqlite3). | 11-roadmap Phase 5 + 6 |

**Effort estimate:** ~6–10 weeks of focused work, following the same observable-checkpoints discipline. Each v3 phase ends with a checkpoint that gates the next.

**Naming convention:** I'd call this "Atlas Memory" or "Atlas Backbone" — a named subsystem inside the Atlas architecture, just like SAG is a named subsystem. The .db file would live at `backend/atlas-memory.db` alongside `master-kg.db`.

### 5.3 Atlas v4 — the hive-mind horizon (the parent folder's implied vision)

**Trigger to start:** Atlas v3 has been dogfooded for 2–3 months; user has multiple Atlas use cases (kg-factory workspace + a voice-graph-rag client deployment + at least one third instance — e.g., a dedicated research workstation). Friction-log evidence shows shared memory would help.

**The parent folder name** — `multi-project-multi-system-agentic-framework-hive-mind-state-management-system` — describes v4 directly: multiple Atlas instances, each with their own SAG bus + memory backbone, federating their facts into a shared pool.

**Speculative sketch (not committed):**
- Each Atlas instance has its own `atlas-memory.db` (private, complete, local-first)
- A federation protocol (likely SAG-event-shaped, since SAG IS Atlas's event protocol) propagates *publishable* facts between instances with provenance and source-instance ID
- Contradiction detection becomes cross-instance: "Atlas-A says X is true, Atlas-B says X is false; how do we resolve?"
- The research's temporal supersession chains extend to cross-instance: "Atlas-A's fact superseded Atlas-B's fact at time T because user explicitly told Atlas-A"
- The single-tenant assumption in the research doc (line 64) is exactly what v4 breaks — and the research's open question #2 ("contradiction resolution strategy") is the load-bearing decision for the hive-mind layer

**Honest read:** v4 is a real horizon, but it's far enough out that planning it now is premature. v3 has to prove the temporal + hybrid + contextual model works for one user first. Then v4 federates it.

---

## 6. Tensions to flag honestly

Per `scope_bounded_honesty` discipline — what the research assumes vs. what Atlas needs.

### 6.1 "Single-tenant by design" (research 01 line 64)

The research explicitly says non-goal: multi-user access control. **Atlas v4's hive-mind explicitly contradicts this.** The v3→v4 transition will require revisiting access control + federation protocol design. Not a blocker for v3; surfaces at v4.

### 6.2 "LLM-generated reasoning chains is the agent's job" (research 01 line 67)

The research wants memory to be retrieval-only; reasoning lives in the agent. **In Atlas, Aria + Claude are integrated into the same surface as the memory layer.** The separation is cleaner: memory provides snapshots; Aria's contextEngine + Claude's prompts do reasoning. But the research underestimates how often the memory layer itself needs *light* reasoning (entity co-reference, contradiction detection, supersession judgment). These are reasoning tasks that benefit from being inside the memory subsystem, not delegated to the agent. Atlas v3 should expose a small "memory-reasoning" surface that's distinct from agent reasoning.

### 6.3 Memory-the-whole-system vs memory-the-subsystem

The research assumes the AI memory system IS the system. Atlas treats memory as a layer below SAG. This is a subtle reframe but it matters for naming: the research talks about "memory.db" as the whole truth; Atlas would split it into `sag.db` (events + studios + states + errors + contexts) + `atlas-memory.db` (episodes + entities + facts + relations) + `master-kg.db` (graph + nodes + edges, legacy/active KG store). Three SQLite files, each with a focused responsibility.

### 6.4 The research is 12 days older than the Atlas plan

The research was written 2026-06-01. The Atlas plan (base + completion) was written 2026-06-12 and 2026-06-13. **The Atlas plan does not reference the research.** This is fine — they were developed in parallel — but it means there's no integration thinking yet. This report is the first integration sketch.

### 6.5 sqlite-vec on Termux

The research mentions "test sqlite-vec early on Termux/Android." kg-factory already has SQLite working in Termux including custom extensions; this is likely fine but not proven. **First v3-Phase-0 task: confirm sqlite-vec installs and runs.**

### 6.6 Embedding model overlap

kg-factory already has a provider chain: local_hash → ONNX MiniLM → GGUF BGE/Qwen → OpenAI/Gemini. The research recommends `all-MiniLM-L6-v2` (which kg-factory's ONNX runtime is) or `nomic-embed-text` or `BAAI/bge-small-en-v1.5` (which kg-factory's GGUF BGE runtime is). **There is direct overlap; the existing provider chain likely satisfies the research's embedding requirement with no new tooling.** v3-Phase-0 should verify this rather than install fresh sentence-transformers.

---

## 7. Concrete integration points back into the current Atlas v2 plan

Some of the research's primitives are cheap enough to fold into v2's Stage 0 *now* without breaking the trio scope. Others should be deferred to v3.

### 7.1 Fold into v2 Stage 0 (cheap, foundational, won't grow scope significantly)

- **Episode-source tagging on SAG events.** The research's episodes have `source: 'conversation' | 'user_update' | 'curated_log' | 'event'`. SAG events today have an implicit source (they're studio events). Adding an explicit `source_class` column to `collaboration_events` (with default `'studio_event'`) costs almost nothing and makes v3-Phase-1 episode-derivation trivial. **Recommended for Stage 0.**
- **Episode checksum.** Research's episodes have a SHA256 checksum for dedup. SAG events today don't have this. Adding `content_checksum TEXT` (computed from kind + payload JSON canonical-form) costs almost nothing and pays forward for v3 dedup. **Recommended for Stage 0.**
- **Schema_version table.** Research uses a `schema_version` table for migrations. kg-factory's `init_graph_schema()` is idempotent but doesn't track migration versions explicitly. Adding this is good hygiene. **Recommended for Stage 0.**

### 7.2 Defer to v3 (real scope, can't fit in v2 trio honestly)

- The full `episodes / entities / facts / relations` table set
- Temporal columns + supersession logic
- RRF retrieval + BM25 + reranking
- Named-attribute / contextual embedding schemas
- Drift detection + APScheduler maintenance
- MCP server for Claude Code memory reads

These are real v3 work. Pulling them into v2 would explode the trio scope and miss the dogfood checkpoints.

### 7.3 Reframes worth knowing now even if not implemented

- **Atlas's existing `master-kg.db` is a special-case crystallization** — it's the graph-shaped subset of what facts+entities+relations would express. v3 doesn't replace master-kg.db; it sits *under* it as the more general substrate. Master-kg.db becomes a *materialized view* over atlas-memory.db's entity/relation data. This is the natural evolution.
- **The contextual embeddings methodology has a 12-month-old description in memory** but no implementation. v3-Phase-4 is the first time it actually ships. That's a real milestone — the methodology graduates from documented to running code.
- **NLKE (the origin idea) is structurally the same as what the research describes** — but framed at the "natural language KG editor" surface. The research is the engine; NLKE is one editor on top of it. Both are Atlas-native concepts; both ship in v3.

---

## 8. Open questions to surface (at Checkpoint D or v3-Phase-0 entry)

Per the design-lock-loop pattern. These don't need answers now — they need to be visible when the time comes.

1. **Where does the `episodes` table physically live?** New `backend/atlas-memory.db` or extended `backend/sag.db`? Splitting is cleaner; merging is fewer files.
2. **Does kg-factory's existing graph-RAG retrieval (kg_intelligence.py) get replaced by the hybrid retrieval orchestrator, or does it become one of N retrieval strategies behind a common interface?** The research's RRF fusion can absorb existing strategies; the question is whether to refactor or wrap.
3. **What's the contextual embedding schema v1's first 5–10 dimensions?** The research suggests 5–10 named dimensions starting with topical + temporal + epistemic. Eyal's symmetry layer adds user_intent + ai_intent per dimension. What are the *specific* dimensions Atlas v3 starts with? This is a Phase 4 design lock-in.
4. **Crystallization extractor — rule-based, prompted LLM (Gemini/Claude/local), or hybrid?** The research recommends starting simple (rules or tightly-prompted LLM). Atlas already has Gemini + Claude available — the LLM path is cheap. The question is whether to use a *cloud* or *local* LLM for crystallization (a privacy + cost question).
5. **MCP server for Claude Code memory reads — Phase 5 or Phase 6?** Atlas's Stage 0 already has Claude-as-peer-model via the JSONL bridge. v3-Phase-5 MCP gives Claude direct memory.db access without the JSONL roundtrip. Sequencing question.
6. **Hive-mind federation protocol — SAG-shaped events or something new?** Premature to lock now, but worth surfacing: the v4 federation protocol should probably be SAG-event-shaped (cross-instance "remote SAG"). Or it might need something different. Defer.
7. **The user_intent + ai_intent symmetry — required or optional per dimension?** Some dimensions (e.g. `temporal.recency_weight`) are mechanically derived and don't need user declaration. Others (e.g. `topical.python_relevance`) really benefit from explicit human + AI agreement. The schema should declare per-dimension whether symmetry is required, optional, or N/A.
8. **Memory pruning policy.** Research's open question #7. Hard-delete vs down-weight vs cold-storage rolling archive. Atlas v3 should pick a default; the policy is reversible.

---

## 9. The strongest defensible version of "this becomes Atlas's future"

> *Atlas v2 (current plan) ships single-workstation self-awareness about the present — events, current state, context-tracks, voice, two studios. Atlas v3 (this research's primary contribution) ships memory backbone — temporal facts, contradiction handling, hybrid retrieval, contextual embeddings — that turns Atlas into a system self-aware about time. Atlas v4 (the parent folder's implied vision) ships hive-mind — multiple Atlas instances federating their memory pools with cross-instance contradiction resolution. v2 has to ship and be dogfooded first. v3 has to ship and be dogfooded second. v4 plans itself only when v3 has produced enough real-world contradiction examples that federation rules have something concrete to resolve. The research is real engineering, internally consistent with honest risk disclosure, and converges with Eyal's contextual embeddings methodology in a way that makes the combined system genuinely novel as the substrate for human↔AI knowledge collaboration.*

That's the version that survives hostile review. The research is solid. Its place in Atlas is v3. Its hive-mind extension is v4. Its convergence with the contextual embeddings methodology is the load-bearing piece.

---

## 10. What I'd ask you (when you re-read this in the v3 planning session)

Three questions to surface in the v3 planning session — not now, then.

**A. Did the v2 trio's awareness layer + context-tracks generate enough real data that v3 has concrete facts to crystallize?** If not, more dogfood before v3 starts.

**B. Did anything in the v2 dogfood prove or falsify any of this research's assumptions (especially R1 sqlite-vec scalability or R5 temporal logic bugs)?** Each falsified assumption reshapes v3.

**C. Has the contextual embeddings methodology evolved in the 12+ months between memory-writing and v3-implementation?** The methodology is documented but not implemented; v3 is when it gets stress-tested against real use. The methodology may need refinement based on what v2 surfaces.

---

## 11. What this report is NOT

- Not a v3 implementation plan. v3 planning happens in a future session that reads this with fresh eyes after v2 ships.
- Not a v2 scope expansion. The cheap-to-fold-in items in §7.1 are recommendations; the rest stays deferred.
- Not a critique of the research. The research is engineering-quality work; this is integration analysis.
- Not a contradiction of the triple-module plan. The plan stands; this complements it for a later horizon.
- Not a hive-mind v4 commitment. v4 is named for honesty about where this is heading but isn't planned here.

---

## 12. Final summary

The folder at `/storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/docs/research/ai-memory-context-architecture/` is a complete, build-oriented architecture for a local-first AI memory system organized as five layers (episode → crystallization → retrieval → temporal → maintenance) with concrete SQLite + sqlite-vec + FTS5 + sentence-transformers + NetworkX + Pydantic + APScheduler stack and a six-phase build roadmap.

**It is the memory backbone Atlas v3 needs.** The five-layer model maps cleanly onto Atlas — episode ≈ SAG events, crystallization gets a new studio, retrieval extends provider_router, temporal is the entirely new layer, maintenance becomes a scheduled studio. The research's "named-attribute embeddings" pattern is the same primitive Eyal's "contextual embeddings methodology" memory describes; combining them with Eyal's symmetric user↔AI intent layer produces the substrate for genuine human↔AI knowledge collaboration.

**The trio (v2) must ship and be dogfooded before v3 starts.** v3 has its own six-phase build, gated by checkpoints A–D's findings. v4 (hive-mind) is named for honesty about the trajectory but planned only when v3 produces real evidence for what cross-instance federation should look like.

**This report seeds the v3 planning session.** It does not change the v2 plan beyond the three cheap Stage 0 additions in §7.1 (episode source tagging, content checksum, schema_version table). The v2 plan stands. The v3 horizon is mapped.

---

*End of report. The future of Atlas — temporal, contextual, federated — is real engineering, sequenced, and not yet committed. Ship v2 first. Then this becomes the seed of the next horizon.*
