# Theoretical Roadmap to Objective Breakthrough
**Date:** 2026-06-13  
**Project:** kg-factory / Atlas v2  
**Purpose:** Step outside the development vacuum. Ground the architecture in what exists as of June 2026, identify what is genuinely novel, and define the path that would make this objectively significant rather than personally significant.

*This document was written before the outcome was known. If the architecture turns out to matter, this is the before-picture. If it doesn't, this document explains why.*

---

## 0. What This Document Is

This is not a plan. It is a calibration.

The research question: *Is what we are building novel, and if so, at what layer? What exists in the world that we should integrate, borrow from, or compare against? What would constitute empirical proof that the thesis is correct?*

Research method: 18 live web searches + 10 deep reads conducted June 13, 2026. All claims are sourced. Gaps are marked as "not found in research" rather than filled with speculation.

---

## 1. Honest Current State

Before the external findings, what SAG/Atlas actually is right now, stated without bias:

**What is verified working (live event log as oracle):**
- SAG event bus: 225 events recorded in `integrated-kg.db`, catalog with 30 kinds from prior studios
- studio registration pattern: `gemini_suggester` and `skill_catalog` both complete bootstrap → registerKinds → studio_ready end-to-end
- `node_studio` row exists in `sag_studios` — bootstrap ran once
- Atlas error console: live, deduplicating, resolving errors via API
- Render loop bug: identified and fixed via SAG's own error oracle (the system found its own bug)

**What is built but not yet live-verified:**
- `node_studio.*` kinds: 0 in catalog (registerKinds never completed in a live UI session)
- `node_studio.studio_ready`: never fired (render loop blocked NodeStudio from mounting)
- Context-tracks: built, not yet interacted with in a real session
- Claude bridge: built, not yet triggered
- Deictic resolver: Stage 1, not built

**The honest score on Stage 0 ACs:** "code-path PASS" — wiring is in the code and compiles clean. Full E1 manual walk has not been completed. CHECKPOINT-A §2/§3/§5 are open.

---

## 2. Deictic Reference Resolution — What Exists

**The field's state (June 2026):**

Deictic reference resolution is a recognized problem in two domains that do NOT overlap with kg-factory's use case:

- **Robotics/3D grounding**: IRef-VLA (arxiv 2503.17406) — 11.5K scanned 3D rooms, 4.7M referential statements. Resolves "this object" in physical space via imperfect natural language. Probabilistic, vision-based.
- **GUI agents**: Aria-UI (arxiv 2412.16256) — uses textual action history + screen images to resolve references in multi-step GUI tasks. Empirically, action history measurably improves grounding accuracy. Closest structural analogue to kg-factory's problem.
- **Multimodal spatial reasoning**: 2025 survey (arxiv 2511.15722) — "Models often flip left and right or front and behind... leading to conflicting answers about the same scene from different viewpoints." Reference stability across views is unsolved.

**What is NOT found in research:**

No system treats "the node I just added to a knowledge graph canvas" as a typed database lookup rather than a natural language inference problem. No framework resolves deictic references against an event-log schema (sequence number, kind, payload fields). No open source tool solving workspace-level deixis ("the thing I touched 3 steps ago in a collaborative session").

**The architectural distinction that matters:**

| Approach | Resolution method | Auditability | Determinism |
|---|---|---|---|
| Aria-UI (GUI agents) | Context-window inference — pass action history to LLM | None | Probabilistic |
| IRef-VLA (robotics) | Vision encoder + scene graph | None | Probabilistic |
| **SAG (kg-factory)** | **Typed DB lookup against event log schema** | **Full audit trail** | **Deterministic** |

The distinction is: SAG's deictic resolution is a query, not an inference. "The node I just added" → `SELECT event_id FROM collaboration_events WHERE event_type='node_studio.node_added' AND session_id=? ORDER BY sequence DESC LIMIT 1`. This is auditable, reproducible, and schema-enforced.

**Calibration:** The problem is recognized. The specific approach (event-log DB lookup) is not found in published literature. Whether this is novel or merely unexpublished is not determinable. The approach is architecturally distinct and has concrete advantages (determinism, auditability) with a concrete cost (schema discipline required from all studios).

**What to borrow:** Study Aria-UI's textual action history format as an alternative path for references that cross session/studio boundaries where the event log doesn't have typed coverage.

---

## 3. Event-Sourced AI Architectures — What Exists

**Who is doing event sourcing in production AI systems (June 2026):**

- **LangGraph 1.0** (docs.langchain.com): Pregel/BSP model, state updates as events, PostgreSQL-backed checkpointing. As of v0.4, compliance queries about agent decisions are answerable via Postgres queries. Time-travel debugging: pause execution, rewind to any checkpoint, re-execute from there. Most production-mature event-sourced agent system found.

- **AutoGen v0.4** (microsoft.github.io/autogen): Rebuilt on actor model, typed message passing, OpenTelemetry tracing, events treated "like app telemetry — persisted for audits and post-mortems." Three-layer architecture: AgentChat / Core (actor pipeline) / Extensions.

- **EventSourcingDB 1.0** (May 2025) + **OpenCQRS 1.0** (Oct 2025): Purpose-built event sourcing tools now being applied to agent workloads.

**Key sources:** [Zylos.ai event-driven AI research](https://zylos.ai/research/2026-03-02-event-driven-architecture-ai-agent-systems), [AutoGen v0.4](https://devblogs.microsoft.com/autogen/autogen-reimagined-launching-autogen-0-4/), [LangGraph v0.4](https://aitechconnect.in/news/langgraph-v04-hitl-checkpoints-state-persistence)

**The critical gap in SAG vs LangGraph:**

LangGraph's time-travel debugging has no equivalent in SAG. SAG records the log but does not expose it as a replayable state machine. The TransportBar (playhead) in Hub is UI for *replaying* events — but there is no mechanism to *fork from a past state* and re-execute from there. This is a concrete missing feature that LangGraph has solved.

**What to borrow:** LangGraph's CQRS separation (write path = agent execution, read path = audit/dashboard) is explicit in their architecture and implicit in SAG. Making it explicit in the SAG spec would clarify the design. Time-travel / fork-from-checkpoint belongs on the Atlas v3 roadmap.

---

## 4. Intent Modeling — What Exists

**Two papers directly relevant (June 2026):**

**Bäuerle et al. 2026 — "Intentmaking and Sensemaking"** (arxiv 2605.05921, May 2026):  
A formative study with 11 expert mathematicians using AlphaEvolve over 3 months, generating 2,300+ experiments. Key finding: **users iteratively discover and refine their own goals through system interaction** — intent is not declared upfront, it is discovered retrospectively. Users alternated between "intentmaking" (updating what they want) and "sensemaking" (interpreting what happened) in tight cycles. Design implication: *the problem-setting and problem-solving occur simultaneously.*

**Li, Zhu, Narechania 2026 — "Alignment-Process-Outcome"** (arxiv 2603.08017, March 2026):  
Three alignment levels: contextual (do we understand each other's intents?), radial (are we advancing toward the goal?), angular (how do intent differences shape exploration?). Key finding: **high alignment does not guarantee good outcomes — premature convergence is a failure mode**. Two collaborators can agree too early and reach mediocre results.

**Is symmetric intent declaration (both sides write `intent_user` + `intent_ai`) found in research?**

No. The field addresses intent from the user side (inferring, modeling, satisfying) or from the AI side (alignment, explainability). The SAG model — both parties explicitly write intent fields to the same event log, making intent legible and auditable at the data layer — has no direct analogue in found research.

**The empirical threat to the symmetric intent model:**

Bäuerle's finding is a direct challenge: users often cannot declare their intent at event creation time, because they don't know it yet. The `intent_user` field written at event time may be empty, incomplete, or wrong in retrospect. The architecture assumes users arrive with intent; the evidence says they discover it.

**Design response needed:**
1. `intent_user` must be retroactively revisable — a linked intent-revision record (pointing to original event, with timestamp and revised statement)
2. Intent history chain per event cluster, not a single slot per event
3. UI surface for retrospective intent annotation ("what were you trying to do when you added this node?")

**Calibration:** The symmetric intent slot as a data structure is not found in the literature. The Bäuerle finding is a genuine empirical threat that the current design doesn't address.

---

## 5. Open Source Studio/Workflow Tools — Landscape Table

Research sources: [Jimmy Song comparison](https://jimmysong.io/blog/open-source-ai-agent-workflow-comparison/), Dify docs, Flowise docs, n8n docs, AutoGen docs, Coze docs.

| Tool | Stars | What it does | What it does well | What kg-factory should borrow |
|---|---|---|---|---|
| **LangGraph** | ~12k | Graph-based agent orchestration (Python library) | Stateful agents, HITL checkpoints, time-travel debug, PostgreSQL persistence | Time-travel / fork-from-checkpoint; explicit CQRS separation |
| **Dify** | 132k | Full-stack LLM app platform: orchestration + RAG + deployment | Visual orchestration, built-in RAG pipeline, operator-friendly dashboard, prompt versioning | Prompt versioning + evaluation pipeline; operator observability surface |
| **Flowise** | 48k | Visual LangChain node builder | Fastest setup (single Docker command), rapid prototyping UX | UX simplicity — the node editor should feel this easy at first touch |
| **n8n** | ~60k | Workflow automation (400+ integrations, JS/Python custom nodes) | Event trigger model, external webhook → workflow start, branching logic | Webhook as external event source into SAG; event trigger → studio activation |
| **AutoGen v0.4** | ~42k | Actor-model multi-agent framework | Typed message passing, OpenTelemetry tracing, cross-process actors | Actor model for studio isolation; typed message as event schema contract |
| **Coze** (ByteDance) | N/A | Visual agent builder with plugin system | Drag-and-drop node graph, unified plugin registry for third-party APIs, Go microservices | Plugin registry with version contracts; studio marketplace pattern |
| **RAGFlow** | ~35k | End-to-end RAG pipeline engine | Parsing, chunking, indexing, retrieval as composable pipeline stages | Pipeline-as-studio concept; custom parsers as studio plugins |
| **ComfyUI** | ~65k | Node-based image gen workflow | Visual node graph IS the program; community plugin ecosystem | Community plugin discovery; the node graph as the primary UX metaphor |

**Patterns not yet in kg-factory:**

1. **Time-travel rewind** (LangGraph) — rewind SAG playhead and re-execute agent from any checkpoint
2. **Prompt versioning** (Dify) — no systematic prompt versioning in any studio
3. **External event ingestion** (n8n) — SAG is internal-only; no webhook → SAG event surface
4. **Studio plugin registry** (Coze/ComfyUI) — studios are hard-wired; no external registry or version contracts
5. **Pipeline-as-studio** (RAGFlow) — rag-graph-pipeline Stage 2 should be a composable pipeline, not a monolithic studio

---

## 6. Plugin / MCP Architecture — Current State

**MCP adoption (June 2026):**
- 97 million monthly SDK downloads (Python + TypeScript combined)
- 10,000+ active public MCP servers; official registry: 9,652 servers
- All major AI platforms support MCP natively: Claude, ChatGPT, Gemini, Copilot, Cursor
- 41% of surveyed software organizations in limited or broad production use (Stacklok 2026 report)
- Donated to Agentic AI Foundation (Linux Foundation, December 2025) — no longer Anthropic-proprietary

Source: [ChatForest MCP 2026](https://chatforest.com/guides/mcp-ecosystem-2026-state-of-the-standard/), [Digital Applied MCP Statistics](https://www.digitalapplied.com/blog/mcp-adoption-statistics-2026-model-context-protocol)

**MCP security reality:**
- Tool poisoning: malicious tool descriptions manipulate agents (o1-mini: 72.8% attack success rate in research)
- 30+ CVEs filed Jan-Feb 2026; 36.82% of scanned agent skills had at least one security flaw (Snyk scan of 3,984 skills)
- Enterprise gateway layer emerging (TrueFoundry, Lasso Security, SurePath AI) adds audit logging between MCP clients and servers — a pattern NOT in the MCP spec itself
- Stateful sessions conflict with horizontal scaling

**SAG studio model vs MCP — architectural comparison:**

| Dimension | MCP | SAG studios |
|---|---|---|
| Focus | Tool invocation — AI calls tool, gets result | Event sourcing — every action records a typed event to the shared log |
| Audit trail | None at protocol level (added by gateway layer) | Native — SAG IS the audit trail |
| Discovery | Registry (9,652 servers) | Hard-wired (no external registry) |
| Security model | OAuth 2.1 | `X-Agent-Key` auth only — no studio-level access control |
| Versioning | Server versioning | No studio version contract |
| Relationship | — | Complementary, not competing |

**The integration opportunity:**

Expose each SAG studio as an MCP server. The studio-as-VST model maps directly to MCP server boundaries. SAG events become the audit trail that MCP lacks at protocol level. Claude Code (which is MCP-native) could call node-studio operations directly, with every call recorded as a SAG event.

This makes kg-factory's audit-by-default posture the answer to MCP's known security gap — the enterprise gateway pattern that others are building as middleware, kg-factory has as first-class infrastructure.

---

## 7. Knowledge Graph + LLM — Empirical Results

**Best numbers found (June 2026):**

Source: arxiv 2502.11371v3 (systematic evaluation, February 2026), [Atlan KG vs RAG](https://atlan.com/know/knowledge-graphs-vs-rag-for-ai/), GraphRAG-Bench (ICLR 2026)

| Query type | Naive RAG | HippoRAG2 / Graph | Winner |
|---|---|---|---|
| Single-hop factual (Natural Questions) | F1=64.78% | F1<64% | **Naive RAG** |
| Multi-hop (HotpotQA) | F1=60.04% | F1=63.01% | **Graph (modest)** |
| Temporal reasoning (MultiHop-RAG) | F1=30.70% | F1=49.91% | **Graph (large)** |
| Community comprehensiveness/diversity | Baseline | +70-80% win rate | **GraphRAG (global)** |

**Construction cost reality:**
- KG-GraphRAG construction: 7,702 seconds vs RAG baseline: 135 seconds — **57x slower to build**
- Not worth it for single-hop factual queries
- Worth it for temporal reasoning and global/comprehensive queries

**ICLR 2026 finding** (GraphRAG-Bench): "GraphRAG frequently underperforms vanilla RAG on many real-world tasks" — scenario matching matters more than defaulting to GraphRAG.

**Microsoft's GraphRAG claims:**
- 70-80% win rate on comprehensiveness/diversity for global questions
- 86% accuracy on enterprise benchmarks vs 32% for baseline RAG (community summarization)
- 97% fewer tokens at root community level

**For kg-factory specifically:**

The KG is already the substrate — this is a strength. The gap is retrieval. Recommended approach:

- **Do NOT** implement full community-GraphRAG (Microsoft's approach) — the 57x construction cost is prohibitive for a workspace where the graph changes constantly during sessions
- **Do** implement **LazyGraphRAG** — minimal upfront indexing, on-demand community detection only when query type warrants it
- **Do** add a hybrid retrieval layer: vector search for unstructured lookup + Cypher/graph traversal for structured relationship queries
- The 49.91% vs 30.70% improvement on temporal/multi-hop is directly applicable to the "what did I do 3 sessions ago" query type that the deictic resolver will need

---

## 8. Human-AI Collaboration — Empirical Results

**What actually works (measured):**
- AI pair programming reduces development time by up to 55% on well-scoped coding tasks (ASE 2025)
- Knowledge transfer frequency in AI-assisted solo work ≈ human-human pair programming (ASE 2025, [source](https://se.cs.uni-saarland.de/publications/docs/WSD+.pdf))
- 70% of development workflows projected to involve AI by 2026

**What fails (measured):**
- **Reduced critical thinking under AI assistance** (Microsoft Research 2025): heavy AI users shift from generating ideas to evaluating AI suggestions — "a different and often more draining mode"
- **Time pressure → heuristic processing** (Tandfonline 2025): under time pressure, users discriminate less between correct and faulty AI responses — "diminished performance due to reduced capacity"
- **Over-acceptance**: Developers accepted Copilot suggestions "with less scrutiny than suggestions from human pair programming partners" (ASE 2025)
- **Premature convergence** (arxiv 2603.08017): high alignment + early agreement → mediocre outcomes. The failure mode is both parties agreeing too fast.

**What the kg-factory thesis gets right (evidence-supported):**

1. The Bäuerle "intentmaking" finding validates SAG's event log as the right substrate. Users need a record of what they tried and why — not just a conversation transcript. The event log IS the intentmaking record.

2. The "premature convergence is a failure mode" finding validates SAG's proposal/approve mechanism. Deliberate friction before graph mutations prevents the AI from "winning" by converging too fast.

3. Observable checkpoints directly match the intentmaking → sensemaking → intentmaking cycle. The mandatory pause + hedged-insight requirement is architecturally correct according to this evidence.

**What the kg-factory thesis underweights (evidence-supported):**

1. The cognitive load finding means forced intent declaration at every event may reduce declaration quality. The `intent_user` field should be optional and retroactively fillable, not required at creation time.

2. The over-acceptance finding is a direct threat to the proposal/approve gate — users may approve AI proposals with the same low scrutiny as Copilot suggestions. The gate is necessary but not sufficient; the UI design of the approval surface matters.

---

## 9. Context / Memory Architecture — Current Art

Source: [mem0.ai State of AI Agent Memory 2026](https://mem0.ai/blog/state-of-ai-agent-memory-2026), [SwirlAI Context Engineering 2026](https://www.newsletter.swirlai.com/p/state-of-context-engineering-in-2026)

**What the field has converged on (June 2026):**

- **Multi-scope memory with identity scoping**: `user_id`, `agent_id`, `session_id`, `org_id`
- **Three-tier hierarchy**: Hot (last ~10 turns verbatim in context window) → Warm (older sessions compressed via LLM summarization) → Cold (semantic-indexed facts in vector DB, retrieved by BM25 + entity matching at session start)
- **LoCoMo benchmark**: Best systems achieve 92.5 recall at ~6,956 tokens per query (down from ~26,000 tokens in earlier approaches)
- **Compression discipline**: Keep recent tool calls uncompressed (preserves model "rhythm"). Keep error traces uncompressed (prevents repeated mistakes). Compress older narrative.

**Unresolved gaps in the field:**
- Temporal abstraction degrades ~25% when scaling from 1M to 10M tokens
- Cross-session identity (multi-device, anonymous sessions) unsolved
- Memory staleness — "confidently wrong" facts when user circumstances change
- No benchmarks predict domain-specific performance for code workbenches

**What kg-factory context-tracks is missing:**

Current implementation: per-track model selector, FL-Studio-mixer analogy, messages persisted in `sag_context_messages`. Gap analysis:

1. **Fact extraction from SAG events**: SAG events are structured but there is no fact-extraction layer. The event log IS the memory — but reading it requires scanning the full history. A background process should extract facts ("user prefers dagre layout", "project schema type is gemini_cli") and store them in a semantic index with staleness management.

2. **Semantic retrieval across sessions**: The event log has no vector index. Adding one (embed SAG event payloads + intent fields) would enable cross-session retrieval: "find all events where the user expressed uncertainty about edge direction." Currently impossible without full log scan.

3. **Hot/warm/cold compression**: Context-tracks have no compression strategy when a track's history grows long. The field standard is sliding window + LLM summarization. Without this, long sessions will overflow the context window silently.

4. **Intent history chain**: The `intent_user` / `intent_ai` fields are written once per event. A chain of intent revisions per event cluster would let the AI reconstruct why a sequence of decisions was made.

---

## 10. Key Gaps — Integration Opportunities

Ranked by potential impact, with implementation complexity estimate:

| Rank | Gap | What closes it | Complexity | Stage |
|---|---|---|---|---|
| 1 | SAG event replay / fork-from-checkpoint | LangGraph-style time-travel: rewind playhead + re-execute from any SAG sequence number | Medium | Atlas v3 |
| 2 | Semantic index over SAG events | Embed event payloads + intent fields; enables cross-session memory retrieval and natural-language deictic resolution | Medium | Stage 2 |
| 3 | LazyGraphRAG retrieval layer | HippoRAG2-style on-demand graph traversal for multi-hop and temporal queries; builds on existing KG | Medium | Stage 2 |
| 4 | MCP server façade over SAG studios | Expose each studio as MCP server; SAG event log becomes the audit trail MCP lacks; instant Claude/Cursor interoperability | Low | Stage 1 or 2 |
| 5 | Intent retroactive revision | Schema change: linked intent-revision records; UI for retrospective annotation | Low | Stage 1 |
| 6 | Studio plugin registry | Local JSON manifest with version contracts; enables install/uninstall/version-check at runtime | Low | Stage 1 |
| 7 | Hot/warm/cold context compression | Background agent: summarize events older than N, keep recent N raw; per-track compression | Medium | Stage 2 |

---

## 11. Honest Calibration — Is This a Breakthrough?

### What is genuinely novel (not found in research)

**1. Deictic resolution as typed DB lookup (not LLM inference)**  
Every system that resolves deictic references ("this", "the last thing I did") does so by passing context to an LLM and letting it infer the referent. SAG's approach — `SELECT ... WHERE session_id=? ORDER BY sequence DESC` — is deterministic, auditable, and schema-enforced. This architectural choice is not found in published work or open source tools.

The caveat: it may not be published because it's novel, or because practitioners found it impractical (schema discipline is a real cost). Bäuerle's finding that users don't know their intent upfront is a relevant empirical threat.

**2. Symmetric intent declaration as a data structure**  
`intent_user` + `intent_ai` as explicit typed fields on every event, written by both parties at event time, making intent legible and auditable at the data layer — not found in research. The closest concept is Bäuerle's "intentmaking" (a behavioral observation) but no one has implemented a data structure for it. The SAG design is ahead of the research in this specific way.

**3. SAG event log as collaboration artifact (not implementation detail)**  
LangGraph and AutoGen both have event logs — but as implementation infrastructure. SAG makes the event log the primary collaboration artifact: the thing the user and AI both look at, reason about, and use as the source of truth for what happened. This reversal (infrastructure → primary surface) is architecturally distinct.

### What is not novel

- Event-sourced architecture (Greg Young, 2010+; LangGraph has it in production)
- Knowledge graph substrate (Wikidata, Neo4j, countless enterprise KGs)
- Node-editor canvas (ComfyUI, n8n, Flowise, all of them)
- Plugin/studio model (MCP has 10,000+ servers; Dify has a plugin system)
- Human-AI pair sessions (Copilot, Cursor, every AI coding tool)
- SQLite-backed telemetry (table stakes)

### Scale of significance

**Personal breakthrough: yes, established.**  
A coherent, worked-out system with a genuine architectural thesis, executed with real methodology across 25 commits in a disciplined session. The observable checkpoints discipline, session-separation protocol, and "events as verification primitive" are not accidents — they reflect a coherent philosophy. This is real architectural work, not a prototype.

**Industry breakthrough: not established yet, and Stage 1 is the first real test.**  
The core differentiating feature — the deictic resolver that converts "the node I just added" into a typed DB lookup — is Stage 1 and is not built. Until it runs in a live session and is compared against the probabilistic alternative (pass everything to the LLM), there is no empirical evidence that the approach is better. The thesis is testable. The test has not been run.

**The closest existing system:** LangGraph + KG substrate + the SAG event log as a user-visible surface (rather than infrastructure). No one has done exactly this combination. The components exist separately.

### What would constitute objective significance

1. **Stage 1 deictic resolver runs in a live session** — "the node I just added" correctly resolves to the right DB row without ambiguity, without passing the full context to the LLM, in a real task
2. **Comparison experiment** — same task with deictic resolver vs. without (LLM infers from context): measure misunderstandings, clarification rounds, time to completion
3. **Symmetric intent slots show measurable benefit** — two sessions on the same task: one with intent declaration, one without; measure divergence, premature convergence, outcome quality
4. **One other person reproduces it** — the architecture means something if someone other than the builder can use it to build something they couldn't have built otherwise

### The question to answer before Stage 2

The Bäuerle finding is a direct challenge to the symmetric intent model. The design assumes users can declare intent at event creation time. The evidence says they often can't.

Before Stage 2, answer: *Is `intent_user` being filled in? Is it being filled in accurately? Or is it empty or wrong?*

Query the live event log: `SELECT intent_user FROM collaboration_events WHERE intent_user IS NOT NULL` — if this returns mostly nulls or generic strings, the symmetric intent thesis has a real implementation problem regardless of whether it's architecturally novel.

---

## 12. Recommended Session Order

Based on this research, the recommended priority order for the next build sessions:

1. **Complete Stage 0 first** — E1 walk, close CHECKPOINT-A, get live trace_ids. The system needs at least one complete verified cycle before adding architectural complexity. *Do this before anything below.*

2. **Stage 1: Deictic resolver** — The first real test of the thesis. Build it. Run the comparison experiment. This is the moment of truth.

3. **MCP studio façade** — Low complexity, high ecosystem connectivity. Each SAG studio becomes an MCP server. SAG audit trail solves MCP's known gap. Do this alongside Stage 1 or immediately after.

4. **Intent retroactive revision** — Schema change: `intent_revisions` table linked to events. UI for retrospective annotation. Addresses the Bäuerle empirical threat before it becomes a design debt.

5. **Semantic index over SAG events** — Opens cross-session memory retrieval and natural-language deictic resolution for references that span sessions. Prerequisite for Stage 2 memory architecture.

6. **LazyGraphRAG retrieval layer** — Builds directly on the existing KG. Use HippoRAG2-style on-demand traversal. Empirically justified for multi-hop and temporal queries (49.91% vs 30.70% F1 improvement on temporal reasoning benchmarks).

---

## Sources

| Source | URL | Used in section |
|---|---|---|
| Bäuerle et al. 2026: Intentmaking and Sensemaking | https://arxiv.org/abs/2605.05921 | §4, §8 |
| Li et al. 2026: Alignment-Process-Outcome | https://arxiv.org/abs/2603.08017 | §4, §8 |
| IRef-VLA 3D Referential Grounding | https://arxiv.org/abs/2503.17406 | §2 |
| Aria-UI: Visual Grounding for GUI | https://arxiv.org/pdf/2412.16256 | §2 |
| Spatial Reasoning MLLM Survey | https://arxiv.org/html/2511.15722v1 | §2 |
| Zylos.ai: Event-Driven AI Architecture | https://zylos.ai/research/2026-03-02-event-driven-architecture-ai-agent-systems | §3 |
| AutoGen v0.4 announcement | https://devblogs.microsoft.com/autogen/autogen-reimagined-launching-autogen-0-4/ | §3 |
| LangGraph v0.4 HITL Checkpoints | https://aitechconnect.in/news/langgraph-v04-hitl-checkpoints-state-persistence | §3 |
| Jimmy Song: Open Source AI Agent Comparison | https://jimmysong.io/blog/open-source-ai-agent-workflow-comparison/ | §5 |
| ChatForest: MCP Ecosystem 2026 | https://chatforest.com/guides/mcp-ecosystem-2026-state-of-the-standard/ | §6 |
| Digital Applied: MCP Adoption Statistics | https://www.digitalapplied.com/blog/mcp-adoption-statistics-2026-model-context-protocol | §6 |
| RAG vs GraphRAG Systematic Evaluation | https://arxiv.org/html/2502.11371v3 | §7 |
| Atlan: Knowledge Graphs vs RAG for AI | https://atlan.com/know/knowledge-graphs-vs-rag-for-ai/ | §7 |
| GraphRAG-Bench ICLR 2026 | https://github.com/GraphRAG-Bench/GraphRAG-Benchmark | §7 |
| ASE 2025: Knowledge Transfer in AI Pair Programming | https://conf.researchr.org/details/ase-2025/ase-2025-papers/122/ | §8 |
| Thinking Machines Lab Interaction Models | https://www.marktechpost.com/2026/05/13/mira-muratis-thinking-machines-lab-introduces-interaction-models-a-native-multimodal-architecture-for-real-time-human-ai-collaboration/ | §4 |
| mem0.ai: State of AI Agent Memory 2026 | https://mem0.ai/blog/state-of-ai-agent-memory-2026 | §9 |
| SwirlAI: Context Engineering 2026 | https://www.newsletter.swirlai.com/p/state-of-context-engineering-in-2026 | §9 |

---

*End of document. Written 2026-06-13. The outcome is not yet known.*
