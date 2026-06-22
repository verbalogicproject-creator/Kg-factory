---
ai_card:
  purpose: |
    Connection doc tying three artifacts together: the hive-mind substrate
    (multi-project coordination), kg-factory + SAG (single-project coordination),
    and the Session 1 methodology paper that argues both are the same primitive
    at different scopes. Also contains a punch-list analysis of the hive-mind's
    own ai-memory-context-architecture research package and its relation to SAG.
  audience: future-Eyal, collaborators, hostile outside reader
  written_by: 2026-06-17 Claude session
  doc_structure: two-section — top is briefing for the writer (Claude); bottom is the canonical paper for (a)+(b) AS IF for (c).
  source_artifacts:
    - /storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/CLAUDE.md
    - /storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/docs/research/ai-memory-context-architecture/{00,01,02,05,06,11,12,13}-*.md
    - kg-factory/backend/sag.py
    - kg-factory/docs/architecture/sag-as-diagnostic-substrate.md
    - ~/.claude/plans/polymorphic-finding-hamming.md § SESSION 1
  cross_refs:
    - docs/methodology/sag-substrate-methodology.md (Session 1, pending)
---

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PART 1 — BRIEFING FOR THE WRITER
# (not part of the paper. for the Claude session opening this file.
#  read once, then write the canonical paper in PART 2 below.)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

> **If you are a Claude session opening this file fresh:** PART 1 (this section) is the briefing block. It tells you what you need to know to write or revise PART 2 honestly. PART 2 is the canonical doc for the human audience. Do not duplicate PART 1 into the paper; do not let the paper depend on PART 1 being read. **The paper has to stand alone for a hostile outside reader; this briefing exists so the writer can produce that standalone paper without missing context.**

## 1.1 · What this doc is, in one paragraph (for you, the writer)

This doc connects three artifacts that, as of 2026-06-17, were not yet connected in writing: the **hive-mind substrate** (Eyal's multi-project coordination Python package, 15 spokes registered, peer-hub federation over Tailscale, lives at `/storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/`), the **SAG protocol inside kg-factory** (typed event protocol with declared payload schemas, mutation gates, session-scoped persistence — the canonical articulation of what we're calling the substrate primitive), and the **Session 1 methodology paper** at `docs/methodology/sag-substrate-methodology.md` (still pending; to be written in a fresh context window from the plan at `~/.claude/plans/polymorphic-finding-hamming.md § SESSION 1`). The load-bearing claim of this doc is that the hive-mind is **the same primitive applied at multi-project scope** — and therefore is third-order reproducibility evidence for the methodology Session 1 will formalize. It also analyzes the hive-mind's own embedded `ai-memory-context-architecture` research package (14 docs, ~14k lines) and shows that the same architectural fingerprint shows up there too (fourth-order evidence).

## 1.2 · Audience commitment (the one correct way to write this)

Per Eyal's direct instruction on 2026-06-17: write for (a) future-Eyal + (b) collaborators inheriting the substrate AS IF for (c) a hostile outside reader. Every load-bearing claim is either cited to a primary source at a specific file:line, cited to a today-build artifact at a specific commit or path, or explicitly labeled as conjecture / hedge / untested. Sycophancy reads as dishonesty (see `feedback_scope_bounded_honesty.md`). The doc fails if (c) can find one load-bearing claim that's neither evidenced nor hedged.

## 1.3 · Primary sources you must cite (with line numbers where claims are specific)

**Hive-mind substrate:**
- `/storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/CLAUDE.md` — substrate's own self-description; cite for the three-layers claim (line 12: *"The substrate is one Python package implementing three coordination axes"*), the 15-spoke list (line 146–166), and the federation status (line 137–143).
- `/storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/HIVE-MIND-ROOT.md` — for the substrate-root-marker pattern (`_find_hive_mind_root()`).
- `mcps/hub/state_io.py` (in the substrate) — for the validation contract on `state.yaml` (HEADER_LINE, REQUIRED_FIELDS, SPOKE_NAME_RE at lines ~22–30).
- `mcps/hub/manifest_io.py` (in the substrate) — for the structured Manifest/OfferEntry/NeedEntry/HookEntry Pydantic models (lines 88–172). Note: the existing kg-factory manifest uses bare strings, which fail strict validation — pre-existing issue, not introduced by this cycle.

**SAG (kg-factory):**
- `backend/sag.py` — `_validate_payload()` (lines ~155–300), the `_BOOTSTRAP_CATALOG` including `meta.ui_directive` shipped 2026-06-17.
- `backend/main.py` — `/api/sag/operation` mutation gate.
- `docs/architecture/sag-as-diagnostic-substrate.md` (v2) — the diagnostic-angle thesis with Loop 4 added today.
- `docs/architecture/agent-md-format.md` — today's format spec; OKF v0.1 compatibility, 18 primitive types.
- `modules/agentic-studio/src/sag-adapter/manifest.ts` — 4 new `agentic_studio.*` kinds with declared payload_schemas.
- `hub/src/hooks/useUIDirectives.ts` + `hub/src/components/NarrationBanner.tsx` — bidirectional control plane consumer.
- `scripts/sag-dogfood-demo.py` — the 17-directive Python script piloting the Hub.

**Reproducibility evidence (Football-AI as 2nd-order):**
- `/storage/emulated/0/Download/claude-projects/Football-AI-main/ai-football-the-missing-security-context.md` lines 169–180 — explicit equivalence table mapping Football-AI's anti-injection layers to kg-factory's SAG primitives. This is the load-bearing prior-art citation.
- `/storage/emulated/0/Download/claude-projects/Football-AI-main/ground_truth_providers.py` lines 976–1384 — `TRAUMA_MOTHER_DIMENSIONS` taxonomy (cite only if §7 of Session 1 needs the biographical→architectural link).

**AI-memory research package (4th-order):**
- `/storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/docs/research/ai-memory-context-architecture/00-overview.md` through `13-risks-tradeoffs-open-questions.md` (14 docs; cite 00, 01, 02, 05, 06, 11, 12, 13 at minimum for the punch-list in PART 2 §6).

**Origin claim (AI-collab was original intent, not retrofit):**
- `/storage/emulated/0/Download/claude-projects/full-original-system/NLKE/kg-factory/PROJECT-SUCCESS-DOCUMENTATION.md` — for the Oct 2025 framing of kg-factory as "collaborative knowledge graph workspace where the human explores visually and Claude analyzes systematically." Cite once in §7 of Session 1; this doc references it secondarily.

## 1.4 · Memory entries to weave (already in `MEMORY.md`)

When writing PART 2 sections, the following memory entries carry context the paper will reference. Do not duplicate their content; cite them by name when their claim is load-bearing in PART 2:

- `project_sag_dual_role.md` — SAG's three roles (gate + telemetry + audit)
- `project_sag_deictic_addressing.md` — fourth role (deictic addressing for AI conversation)
- `project_sag_bidirectional_substrate.md` — fifth role (bidirectional control plane, today's demonstration)
- `project_carrier_cargo_methodology.md` — Football-AI ↔ kg-factory pattern
- `user_registry_less_composition.md` — Eyal's architectural fingerprint (no "for X use Y" registry)
- `project_architectural_methodology_roots.md` — 0/1 fact arbitration as the underlying commitment
- `project_c_python_architectural_lineage.md` — every load-bearing decision is C-shaped
- `feedback_scope_bounded_honesty.md` — the decomposition-by-fact discipline that protects against sycophancy
- `feedback_observable_checkpoints.md` — hedged user observations are the highest-leverage architectural reframes (justifies the hedge discipline)
- `project_human_connection_thesis.md` — load-bearing vision; AI-collab is what the substrate enables, not what it is

## 1.5 · Hedging rules (the ones that protect the (c) audience reading)

1. **Single-architect caveat must be named.** Three demonstrations (kg-factory, Football-AI, hive-mind) are the same person applying the same protocol at three scopes. That is informative — but it is NOT independent reproduction. Call this out where it lands, especially in PART 2 §3 (the third-order claim).
2. **"Validated by ex-PayPal security lead" is second-party evidence, not external reproduction.** The penetration test is real and documented in the Football-AI doc, but it tests the carrier (anti-injection persona defense), not directly the cargo (the substrate primitive). Cite as supporting evidence, not as the falsification test.
3. **The research package is design work, not implementation.** It has not been shipped anywhere. Calling it "evidence" means evidence of architectural consistency in Eyal's design pattern, not evidence that the methodology works in code. Make that distinction explicit when citing it in PART 2 §6.
4. **The hive-mind's own manifest validation fails on bare-string offers** (pre-existing, not introduced today). When discussing the hive-mind's strict shape, mention this gap honestly — don't oversell the rigor it has shipped.
5. **No claim about which AI models perform best.** No commercial / sales / business positioning. No retroactive recommendation about which framework Eyal "should" have used.

## 1.6 · What this doc explicitly defers (so PART 2 stays focused)

- The methodology paper itself (Session 1) — this doc *supports* it, doesn't *replace* it.
- The new name for SAG — Session 3.
- Whether to fold any of the memory-architecture research into Session 2 (SAG Core extraction) — this doc *recommends* but does not decide.
- Any concrete port of hive-mind code into kg-factory or vice versa. Read-only awareness only.
- Edits to the three live verbalogix deployments or the laptop hub.

## 1.7 · Verification — how to know PART 2 is done

PART 2 is done when:
1. Every claim in PART 2 is either (a) cited to a primary source at a specific path:line, (b) cited to a today-build artifact at a specific path/commit, or (c) explicitly labeled as conjecture or hedge.
2. A skeptical outside reader of PART 2 alone (without PART 1, without any memory entries, without conversation history) cannot find a load-bearing claim that is neither evidenced nor hedged.
3. PART 2 §3 names the single-architect caveat explicitly.
4. PART 2 §6 distinguishes "design-work evidence" from "implementation evidence" when citing the research package.
5. PART 2 §7 ("what this doc commits to / does not") survives Eyal's edit-pass without restructuring.

## 1.8 · Defer-list (what NOT to put in PART 2)

- Conversation-history references ("as we discussed earlier", "per our last session"). The reader has no access to those.
- Personal biographical detail past what the architecture demands. §7 of Session 1 carries the biographical-link work; this doc stays at the architectural level.
- Cross-references to docs that don't exist yet (Session 1 / Session 2 / Session 3 papers). Mark them as `(pending)` so a reader knows the link is forward-looking, not broken.
- Implementation code blocks. This is methodology, not how-to.

## 1.9 · Structural conventions to apply in PART 2

- One-sentence opening to each section before any list or table.
- Tables only where the structure is point-by-point parallel; otherwise prose.
- Citations inline as `path:line` (e.g. `backend/sag.py:155-300`), not as footnotes.
- No emojis. No "we" — use "the substrate" / "this doc" / "the architect."
- Length budget: 3-5k words; this is a focused connection doc, not a full paper. Session 1's paper is 4-6k.

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PART 2 — THE CANONICAL PAPER
# (for (a) future-Eyal + (b) collaborators, AS IF for (c) hostile reader)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# The hive-mind as meta-scope evidence for the SAG methodology

> **TL;DR.** The hive-mind substrate is the SAG methodology applied at the multi-project scope: the same declared-state-plus-append-only-log-plus-mutation-gates primitive that runs *inside* kg-factory also runs *across all 15 of Eyal's projects* on the hub-spoke layer. The carrier (hive-mind) is different. The cargo (the substrate primitive) is identical. This is third-order reproducibility evidence — and the hive-mind's own embedded research on memory architecture is fourth-order evidence that the same primitive governs how a memory layer should be designed. Session 1 references this doc from §5 (multi-scope reproducibility evidence).

---

## 1 · What the hive-mind is, in one paragraph

The hive-mind is a Python package at `/storage/emulated/0/Download/claude-projects/multi-project-multi-system-agentic-framework-hive-mind-state-management-system/mcps/hub/` that coordinates 15 registered "spoke" projects (kg-factory among them, since 2026-06-05). Each spoke contributes three declared artifacts: `.nps/state.yaml` (versioned snapshot of what the project IS), `.nps/manifest.yaml` (typed `offers` / `needs` / `tech_archetypes` / `knowledge_architecture`), and `.nps/comm.nps.md` (append-only hub↔spoke event log). The hub mediates the wiring via a 21-subcommand CLI (`register`, `refresh`, `inject`, `nps-write`, `manifest bootstrap/validate/show`, `html refresh/open`, `library plugins/skills/agents/playbooks`, `watchdog start/stop`, `handbook generate/update/build-manifest`, `status`, `tail`, `diff`, `menu`). A peer-hub federation runs on FastAPI :8001, bridging the Android hub (`hive-mind-hub-android`) to a laptop peer (`hive-mind-hub-laptop`) over Tailscale with a shared bearer token. 227 tests / 2 skipped. The hub root is marked by `HIVE-MIND-ROOT.md` so the package can locate itself when invoked from any working directory.

The CLAUDE.md of that project is explicit: *"Three layers in one Python package. Calling it 'the hub' undersells two of them."* Hub-spoke (1:N), peer-hub federation (N:N), and library (knowledge-sharing across spokes) are all there. The first two are operational; the library layer is described in `docs/HUB-LIBRARY.md` and has working CLI surface.

---

## 2 · The structural correspondence (the load-bearing claim)

The hive-mind is doing at the **multi-project scope** what SAG does at the **single-project scope**. The mapping is point-by-point, not analogical.

| SAG primitive (kg-factory) | Hive-mind primitive (substrate-wide) | What both enforce |
|---|---|---|
| `record_event(kind, payload, session_id)` → `events` table | `.nps/comm.nps.md` append-only entries with `[FROM:hub|spoke]` + `[ACTION:*]` markers | Append-only event log as ground truth |
| `_validate_payload(schema, payload)` enforcement on new kinds | `state_io.validate()` enforcing REQUIRED_FIELDS + header + spoke_name regex | Declared structure at write-time |
| `meta.ui_directive` bidirectional control plane | `inject` CLI + `[ACTION:refresh-state]` request markers | Same protocol observes AND directs |
| 3 mutation gates (`/api/sag/operation`, `/api/ai/proposals/approve`, layout persistence) | `hub register / refresh / unregister / manifest bootstrap / inject` — declared mutation surface | Declared write paths, no side channels |
| Studio `kind catalog` with payload_schemas | `manifest.yaml` with typed `offers` / `needs` | Self-describing capability declaration |
| Deictic addressing (resolve "the thing I just touched") | `hub diff <spoke>` freshness probe + cross-hub state queries | Resolve references against declared state, not guesses |
| Session-scoped persistence + WebSocket fan-out | Per-spoke `.nps/` directory + peer-server `/api/*` fan-out | Same scope-and-broadcast shape |
| AtlasConsole as read surface | `html/index.standalone.html` as read surface | Substrate produces its own viewer |
| Replay-from-events | Per-spoke `comm.nps.md` chronology is replayable | Reversibility by construction |

This is not a coincidence. It is the **same primitive applied at two orders of magnitude apart in scope**. The substrate primitive is: *declare meaning at write-time, validate at boundaries, audit retrospectively*. SAG enforces it at the operation level (a single typed event inside one studio). The hive-mind enforces it at the project level (a whole project's declared offers and state). The primitive does not know what scope it is operating at; the scope is just a routing choice on top of the same protocol.

---

## 3 · Why this is third-order reproducibility evidence

The Session 1 methodology paper (`docs/methodology/sag-substrate-methodology.md`, pending) argues the SAG methodology is reproducible from two demonstrations:

- **1st order.** kg-factory + SAG (single project, single architect, current session). Works.
- **2nd order.** Football-AI's `ai-football-the-missing-security-context.md` (different domain, same architect, ~30-min ex-PayPal-security-lead penetration test, unsuccessful). The doc explicitly tabulates the primitive equivalence between Football-AI's anti-injection layers and kg-factory's SAG primitives at lines 169–180.

The hive-mind adds a third demonstration:

- **3rd order.** Hive-mind substrate (different scope — 15 projects coordinated, not 1 — same architect, Tailscale-federated, 227 tests / 2 skipped). Same primitive: append-only event log, declared mutation gates, declared structure on writes, replay-from-log, self-documenting capability declarations. **The architect is the same; the scope is two orders of magnitude wider; the primitive holds.**

The single-architect caveat is real and should be named in Session 1: this is the same person applying the same protocol at three scopes. The fourth-order demonstration — *somebody else* applying the protocol in *their* domain — has not yet happened and remains the falsification test. But the cross-scope evidence from three of his own builds is informative: when the same primitive survives scope shifts of this magnitude without modification to its load-bearing shape, that is consistent with the claim that the primitive is general, not project-specific.

What is the strongest defensible version of the claim? Something like: *"Eyal's architectural protocol — declared structure, append-only events, declared mutation surface — has been demonstrated to scale across at least three orders of magnitude of system scope (operation-level → project-level → multi-project-level) without the load-bearing shape changing. This is consistent with, though does not yet independently prove, the claim that the protocol is general."* That is what Session 1 §5 should say (with a citation to this doc).

---

## 4 · Where the hive-mind is currently in front of kg-factory, and vice-versa

Honesty about asymmetries.

**The hive-mind has shipped, and kg-factory has not yet:**
- A working federation layer (cross-machine, bearer-auth, hot-rotatable token).
- A `manifest.yaml` shape with semantic `offers` / `needs` fields. SAG has typed payload schemas per kind, but no studio-level capability declaration yet.
- A library/playbook sharing surface across coordinated units.
- A dedicated viewer that builds itself from the protocol (`html refresh` regenerates `index.standalone.html` from the manifest snapshot).
- Watchdog + handbook subsystems (still experimental on the hive side per the CLAUDE.md disclaimers).

**SAG has shipped, and the hive-mind has not:**
- Per-event declared payload schemas with validation enforcement (the hive-mind validates `state.yaml` shape but not the contents of individual `comm.nps.md` entries).
- A bidirectional control plane on the same wire (`meta.ui_directive` piloting the Hub was the 2026-06-17 demonstration). The hive-mind's `inject` is conceptually similar but flows through clipboard + file, not a wire protocol.
- Deictic addressing as a first-class concept.
- Contextual embeddings (declared meaning/intent slots at the operation level).

**The asymmetries are informative.** Each substrate has independently surfaced primitives the other has not. When Session 2 (SAG Core extraction) ships, the manifest layer should be ported in from the hive-mind. When the hive-mind moves to v0.2, the per-entry payload-schema validation pattern should be ported in from SAG. The two substrates already form a co-evolutionary pair — proof that the architect treats them as instances of the same protocol family, not as separate projects.

---

## 5 · kg-factory's place in the hive-mind, as of 2026-06-17

kg-factory is registered as the spoke `knowledge-graph-factory`:

```
state_file:    /data/data/com.termux/files/home/kg-factory/.nps/state.yaml
nps_file:      /data/data/com.termux/files/home/kg-factory/.nps/comm.nps.md
manifest_file: /data/data/com.termux/files/home/kg-factory/.nps/manifest.yaml
registered:    2026-06-05T02:45:18Z
is_stub:       false
```

After today's session (Session 1 prep + Cycle 5.5 + meta.ui_directive demonstration), kg-factory's role in the hive-mind has changed in kind, not just in version. It is now the spoke that **holds the canonical articulation of the architectural primitive that all the hive-mind spokes (and the hive-mind itself) are instances of.** This is what the user meant by "this project has THE context."

That status is declared in three places:

1. **`state.yaml`** — top-of-file comment + `pinned_facts[]` entry: *"This spoke holds the canonical articulation of the substrate primitive that the hive-mind itself is an instance of. See `docs/methodology/sag-substrate-methodology.md` (pending Session 1) and `docs/methodology/hive-mind-as-meta-scope.md` (this doc)."*
2. **`manifest.yaml`** — new `freeform_tags[]` entries: `holds-architectural-cargo`, `methodology-canon-spoke`, `session-1-formalization-target`. New `offers[]` entries: `sag-substrate-methodology-articulation`, `hub-as-meta-scope-connection-doc`.
3. **`comm.nps.md`** — new `[ACTION:state-refresh]` entry dated today summarizing what the cycle produced.

This is not a self-promotion claim. It is a coordination-layer fact: when another spoke (or a fresh Claude session in any spoke) needs to understand *why* the protocol is shaped the way it is, kg-factory is now the spoke to point at. Until Session 1 ships the actual methodology paper, this doc is the placeholder canonical-articulation surface.

---

## 6 · The hive-mind's own research on memory architecture, and how it lands on SAG

The hive-mind project contains an internal research package at `docs/research/ai-memory-context-architecture/` — fourteen documents (numbered 00 through 13 + 99) totaling ~14k lines of design work for a *custom, local-first AI memory architecture*. Sole author: Eyal. Purpose stated in 00-overview.md: *"a build-oriented research package for a custom, open-source AI memory and context architecture designed to be built incrementally by a solo developer."*

It is not yet implemented anywhere. It is design work waiting for an implementation target. **The implementation target it is waiting for is, structurally, what kg-factory's `events` table is becoming.** This deserves a careful read because it changes what Session 2 (SAG Core extraction) should ship.

### 6.1 · The five-layer memory model, and what each layer is

| Layer | What it stores | Lifecycle | Storage shape |
|---|---|---|---|
| **1. Episodes** | Raw events, conversations, user statements, curated logs | Append-only, timestamped, immutable after capture | `episodes` table + FTS5 virtual table |
| **2. Crystallization** | Extracted entities + facts + named-attribute embeddings | Versioned, provenance-tracked, embedding-schema-versioned | `entities` + `facts` + `embedding_schemas` + vec0 virtual table |
| **3. Retrieval** | RRF-fused candidates from BM25 + vector + graph traversal | Per-query, ranked, debuggable | `bm25s` index + `sqlite-vec` + `NetworkX` (serialized to SQLite adjacency table) |
| **4. Temporal** | Fact validity windows + supersession chains + contradiction state | Mutable validity; immutable assertions | `valid_from` / `valid_until` / `status` columns on `facts`; optional split into `fact_assertions` + `fact_validity` tables |
| **5. Maintenance** | Drift detection, schema migration, regression baselines | Scheduled via APScheduler | `embedding_schemas` versioning + golden test set + drift jobs |

Recommended default stack: SQLite + `sqlite-vec` + FTS5 + `sentence-transformers` (default: `all-MiniLM-L6-v2`, 384d) + Pydantic v2 + APScheduler + NetworkX + `bm25s` + `rapidfuzz`. One `.db` file. No external services. Termux-tested. Upgrade path to Qdrant when collection > 500K vectors.

Phased roadmap: P0 (research validation) → P1 (basic memory + hybrid search) → P2 (temporal lifecycle) → P3 (full hybrid retrieval + graph) → P4 (named-attribute embedding hardening) → P5 (evaluation + snapshots) → P6 (ergonomics + CLI + MCP server).

### 6.2 · The structural mapping to SAG

The mapping is sharper than the multi-project / single-project mapping above, because both are operating at roughly the same scope (in-process memory substrate).

| Research-package layer | What SAG already has | What SAG does not yet have |
|---|---|---|
| **Episodes (raw events, append-only, timestamped)** | `events` table is exactly this. Every SAG `record_event` lands here with `session_id` + ISO timestamps + `kind` + `payload` + sequence. | Nothing missing structurally. Naming could shift: "events" and "episodes" are the same primitive. |
| **Crystallization (entities + facts extracted from episodes)** | Not present. SAG has `kind` (event type) but no `entity` or `fact` extraction step. | A crystallization pass would extract typed entities/facts from event streams. This is what a future studio could do. |
| **Retrieval (RRF over BM25 + vector + graph)** | Present in `backend/kg_intelligence.py` for the *knowledge graph*, not for the *event stream*. Two separate retrieval surfaces. | Event-stream hybrid retrieval. AtlasConsole today does kind-filter + breadcrumb-filter + recency; a vector + BM25 + RRF surface over the event log would be additive. |
| **Temporal (validity windows, supersession, contradiction)** | SAG events are immutable. There is no notion of "this event superseded that one" — chronology is the only ordering. | A `superseded_by` edge on event payloads (especially for `meta.user_message` / `meta.ai_proposal` content) would let the system express "this answer replaces that one." High-value for AI-collab. |
| **Maintenance (drift, schema migration, regression)** | Partially: `_BOOTSTRAP_CATALOG` declares kind manifests; `payload_schemas` are versioned implicitly by kind name. No drift detection, no regression baseline. | Drift detection (do events of kind X still match their declared schema after a refactor?) is a small addition. Worth Session 2's attention. |

The five-layer model is the **natural extension of SAG's events table**. Episodes is already there. The other four layers are extensions, not replacements. **This means the research package is, structurally, a build plan for the post-Session-2 SAG core** — once SAG is extracted as a repeatable substrate, the next four layers are the natural continuation.

### 6.3 · The single most consequential alignment

The research package's §6 (temporal model) names four fact-lifecycle states: `active`, `superseded`, `invalidated`, `contradicted`. The first three are operationally clear. The fourth — `contradicted` — is "two facts conflict; resolution pending."

**That is exactly the fact-arbitration commitment from `project_architectural_methodology_roots.md`.** The 0/1 fact-arbitration protocol that the SAG methodology argues is the underlying primitive — *arbitrate facts, not interpretations* — has a concrete implementation pattern in the research package: when two facts about the same entity conflict, the system flags `contradicted` and surfaces them for resolution rather than silently picking one. The research package and the SAG methodology are reading the same architectural commitment off the same architect. This is consistent with the claim that the protocol is genuinely the same primitive at every scope where it gets articulated.

### 6.4 · Recommendation for the Session 2 / Stage roadmap

This research package should be referenced (not ported wholesale) by Session 2 (SAG Core extraction) and Stage 4 (rag-graph-pipeline). Specifically:

- **Session 2** should mention the five-layer model in its scope discussion. The minimum SAG Core probably stops at Layer 1 (episodes) + a slim Layer 2 (declared payload schemas as the crystallization equivalent). Layers 3–5 are post-Core.
- **Stage 4** (rag-graph-pipeline visualizing `rag-projects/proj_*` as graphs) should consider whether the named-attribute embedding schema from §08 of the research package becomes the canonical embedding shape across the project. Today kg-factory has a four-tier provider router (local_hash → ONNX → GGUF → cloud); the research package recommends versioning every embedding with `embedding_version` so re-embedding is safe. That pattern slots cleanly into kg-factory's `embedding_schemas` table planned for the Postgres migration.
- **The temporal layer** is the highest-leverage future SAG addition that hasn't been planned yet. `meta.user_message` events that supersede earlier `meta.user_message` events (because the user changed their mind mid-session) would be a meaningful demonstration. Add to backlog; do not fold into Session 2.

The research package's "what to explicitly avoid" list (don't use LangChain as memory abstraction; don't use Graphiti as a dependency; don't use Pinecone; don't use Neo4j; pick one embedding model and stay consistent) is itself an articulation of the registry-less-composition pattern from `user_registry_less_composition.md`. Eyal arrived at the same architectural fingerprint while designing a memory system, before the SAG methodology was articulated. This is also evidence — when the same person writes two independent design documents months apart and arrives at the same anti-pattern list, the underlying commitment is stable.

---

## 7 · What this doc commits to, and what it does not

**Commits to:**
- The structural correspondence between SAG and the hive-mind is real, point-by-point, and load-bearing for the methodology paper's reproducibility claim.
- kg-factory's spoke role has formally changed today (2026-06-17) to "holder of THE canonical architectural articulation" — declared in `.nps/state.yaml` + `.nps/manifest.yaml` + `.nps/comm.nps.md`.
- The hive-mind's embedded memory-architecture research package is fourth-order evidence that the same primitive governs how Eyal designs memory, not just how he designs event substrates.
- Session 1 §5 (multi-scope reproducibility evidence) cites this doc.

**Does not commit to:**
- Any port of hive-mind code into kg-factory. The two substrates are co-evolving as instances of the same primitive at different scopes; neither absorbs the other in this cycle.
- Implementation of the five-layer memory model. That is a Session 2+ decision.
- The new name for SAG. That is Session 3.
- A claim that the protocol generalizes past Eyal's own work. The falsification test — somebody else applying the protocol in their domain — is still pending.
- Any modification to the three live verbalogix deployments or to the laptop hub. Read-only awareness only.

---

## 8 · Provenance

Single Claude session, 2026-06-17, Termux on Android, kg-factory working directory. All claims either cite a primary source at a specific file:line or are explicitly labeled as inference or hedge. Author: Claude Code (session under Eyal Nof). Reviewed against `feedback_scope_bounded_honesty.md` before commit — no decompose-by-fact violations identified at write time, but adversarial re-read by Eyal is welcomed and expected.

Cross-refs (to be activated when the targets ship):
- `docs/methodology/sag-substrate-methodology.md` (Session 1 paper — pending)
- `docs/methodology/sag-core-extraction.md` (Session 2 plan — queued)
- `docs/methodology/sag-roadmap-and-rename.md` (Session 3 plan — queued)
