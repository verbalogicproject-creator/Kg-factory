---
ai_card:
  id: sag-roadmap-and-rename.v1.0
  kind: methodology-paper
  status: live (Declarum locked 2026-06-18 after Sonnet sector check; standalone polish 2026-06-19)
  audience: future-architect, collaborators, hostile-outside-reader
  written_by: 2026-06-18 Claude session (Session 3 of 3)
  doc_structure: two-section — PART 1 briefing for the writer, PART 2 the canonical paper.
  final_name: "Declarum"
  rename_provenance: "Sector check returned 2026-06-18 — Declarum clean, SAGE blocked by Sage Intacct + Rubrik SAGE"
  cross_refs:
    - docs/methodology/sag-substrate-methodology.md (Session 1)
    - docs/methodology/sag-core-extraction.md (Session 2)
    - docs/methodology/hive-mind-as-meta-scope.md (cross-scope evidence)
    - docs/research/sag-pain-point-validation-2026-06-18.md
    - docs/research/how-to-address-weaknesses.md
    - docs/research/sag-strategy-monetization-ip-2026-06-18.md (Sonnet IP/monetization)
    - docs/research/sag-israel-innovation-authority-funding-2026-06-18.md (Sonnet IIA funding)
    - docs/research/sag-rename-tm-sector-check-2026-06-18.md (Sonnet name verification, delivered — Declarum CLEAR, SAGE blocked)
---

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PART 1 — BRIEFING FOR THE WRITER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

> **If you are a Claude session opening this file fresh:** PART 1 (this section) is the briefing block. PART 2 is the canonical paper for the human audience. Do not duplicate PART 1 into the paper; do not let the paper depend on PART 1 being read.

## 1.1 · What this doc is, in one paragraph

This is Session 3 of the formalization arc — the rename + roadmap doc. Session 1 articulated the methodology; Session 2 extracted the substrate as a distributable artifact at `~/declarum-substrate/`; Session 3 picks the new name, propagates the rename, and defines the post-extraction roadmap covering four strands: (1) v0.1 protocol additions (the five WITH-EXTENSION items from the pain-point survey), (2) public release path + Anthropic acqui-hire angle (Eyal's stated dream), (3) license commit + trademark filing, and (4) Israel Innovation Authority Tnufa funding application. The architect chose a "minimal touch" rename scope at draft time: only the substrate repo (`~/declarum-substrate/`) gets renamed once the name is locked; the kg-factory codebase and Sessions 1 + 2 papers stay under "SAG" as historical artifacts with naming-notes pointing to the new name going forward.

## 1.2 · Audience commitment

Same as Sessions 1 + 2: write for (a) future-Eyal + (b) collaborators inheriting the substrate AS IF for (c) a hostile outside reader. Every load-bearing claim cited at path:line, cited to a today-build artifact, or explicitly hedged.

## 1.3 · The "soft rename" commitment (named by Eyal 2026-06-18)

The rename scope was deliberately minimized for this draft. Eyal's stated preference: *"minimal until im positive about the name."* That means:

- Only the substrate repo (`~/declarum-substrate/` → `~/<new-name>-substrate/` or similar) gets renamed.
- kg-factory's `backend/sag.py`, the SAG kind catalog, all `sag.*` event kinds, and all internal references in kg-factory STAY as "SAG" — historical and operational continuity.
- Sessions 1 + 2 papers (`docs/methodology/sag-substrate-methodology.md`, `docs/methodology/sag-core-extraction.md`) STAY under their SAG names with a one-paragraph naming-note pointing to the new name going forward.
- Session 3 (this paper) introduces the new name as the substrate's identity going forward; quotes the methodological reasons for the rename; notes the migration as a deliberate scope choice, not a retroactive overwrite.

If the architect later upgrades to a "full rename" scope, the migration is one find/replace pass per file with a documented rollback path. The soft rename does not foreclose the full rename.

## 1.4 · Lessons from Sessions 1 + 2 to integrate

Session 3 integrates these explicitly:

1. **Anti-shape commitment** (Session 2 §6) applies to the new name. The name should describe the primitive (declared structure, append-only event log, validated boundaries), NOT enumerate use cases. The name evaluation in §2 of PART 2 honors this.
2. **Write paper LAST** (Session 2 ordering). For Session 3 that meant: name was decided + soft rename was executed BEFORE PART 2 was finalized. Drafted under working name "SAG" with placeholder; find/replace happened on 2026-06-18 after Sonnet's sector-check returned and Eyal locked Declarum. PART 2 below is the post-rename version.
3. **Falsification probe** (Session 2 truth-or-lie pattern). Applied to the name: ask "does this name capture the system?" → extract what the name DOESN'T cover → those hedges travel with the new name.
4. **Substrate-query verification.** Before declaring the rename complete: grep `~/declarum-substrate/` + kg-factory for every occurrence of "SAG" / "Studio Awareness Gateway" and verify each was handled per the soft-rename scope.
5. **AskUserQuestion lock-loop before writing.** Done at the start of Session 3 — name candidates + rename scope + roadmap scope locked via three structured questions.
6. **Background Sonnet for research adjacencies.** Two reports already in; a third (name sector-check) launched during Session 3 planning.
7. **Two-section structure + audience commitment + decompose-by-fact discipline** carry forward from Sessions 1 + 2.

## 1.5 · Primary sources to cite

- `docs/methodology/sag-substrate-methodology.md` — Session 1 (thesis).
- `docs/methodology/sag-core-extraction.md` — Session 2 (extraction).
- `docs/research/sag-pain-point-validation-2026-06-18.md` — pain-point survey; 5 WITH-EXTENSION items become §4 v0.1 roadmap items.
- `docs/research/how-to-address-weaknesses.md` — Hedge 3 (external reproduction) is the §5 public-release gate.
- `docs/research/sag-strategy-monetization-ip-2026-06-18.md` — Sonnet IP/monetization (FSL-2.0, ILPO trademark, Humanloop precedent).
- `docs/research/sag-israel-innovation-authority-funding-2026-06-18.md` — Sonnet IIA funding (Tnufa is fileable today, NIS 200K @ 80%, 26% approval).
- `docs/research/sag-rename-tm-sector-check-2026-06-18.md` — Sonnet name verification (pending at draft time).
- `~/declarum-substrate/` — the artifact whose name is being decided.

## 1.6 · Hedging rules

1. **Name was resolved 2026-06-18 — Declarum locked.** Sonnet's sector-check at `docs/research/sag-rename-tm-sector-check-2026-06-18.md` returned CLEAR for Declarum (no software/AI/dev-tooling conflict) and HARD-NO for SAGE (Sage Intacct AI Gateway + Rubrik SAGE both in sector). Find/replace was executed across the substrate repo only per the soft-rename scope; this paper carries the locked name throughout.
2. **Hedge 3 (external reproduction) is still open.** All public-release roadmap items in §5 are gated on closing it. Do not promise public release before the gate is closed.
3. **Sonnet's reports are advisory, not binding.** §6 (license) cites FSL-2.0 as recommended but the architect's choice. §7 (trademark) cites ILPO costs but the actual filing is Eyal's decision. §8 (Tnufa) cites the report's path but actual application requires architect-level commitments not yet made.
4. **No commercial claims about revenue, traction, or adoption.** Sonnet's ARR projections ($7K → $68K → $318K) live in the IP/monetization report; this paper cites them only as projections, not as commitments.
5. **The single-architect caveat from Session 1 §5 carries forward.** Three demonstrations + one extraction + one dogfood are all the same person at multiple scopes. External reproduction remains the load-bearing falsification test.

## 1.7 · Defer-list (what NOT to put in PART 2)

- The actual Show HN post text. Session 3 names it as the first concrete next step but does not draft it; that's a separate writing exercise.
- The actual LICENSE file content. Session 3 names FSL-2.0 as the recommendation but does not commit it; the file write happens when the architect formally chooses.
- The actual Tnufa business plan. Session 3 names the application path; the actual business plan is its own writing exercise.
- Any rebranding of kg-factory itself. The soft rename scope (1.3) explicitly preserves kg-factory's "SAG" internal vocabulary.
- Any retraction of Sessions 1 + 2's "SAG" naming. Those papers stay as written; a one-paragraph migration note is the only modification.

## 1.8 · Verification — how PART 2 is done

PART 2 is done when:
1. The name has been picked (Sonnet returns, architect locks) and find/replace has been applied to this doc + the substrate repo.
2. Every load-bearing claim cites a doc path or labels as hedge.
3. The 4 roadmap strands each have: rationale + acceptance criteria + dependencies + effort estimate.
4. The soft-rename scope from §1.3 is honored — kg-factory's vocabulary stays untouched.
5. §10 ("What this paper does NOT promise") explicitly carries forward the hedges from Sessions 1 + 2.
6. CHECKPOINT-I exists alongside (next deliverable after this paper finalizes).

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PART 2 — THE CANONICAL PAPER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Roadmap + rename — closing the formalization arc

> **Naming note (2026-06-18 final).** This paper was drafted while a Sonnet sector-availability research pass ran at `docs/research/sag-rename-tm-sector-check-2026-06-18.md`. The verdict returned during the session: **Declarum** is clean across software / AI / developer-tooling sectors (the Spanish entities the architect recalled were tax/accounting firms with phonetically similar names — Declarando, DeclaraYa — not Declarum, not software). The alternative candidate **SAGE** was rejected: Sage Intacct's AI Gateway (Nov 2025, MCP-server product) and Rubrik SAGE (March 2026, Semantic AI Governance Engine for agent control planes) both occupy the exact developer-tooling / AI-infrastructure sector. **Declarum is the locked name as of 2026-06-18.** The architect chose a soft-rename scope: only the substrate repo (`~/declarum-substrate/` → `~/declarum-substrate/`) was renamed; kg-factory's `backend/sag.py` and Sessions 1 + 2 papers retain "SAG" as historical-and-operational vocabulary. The protocol's reserved namespace identifier `sag.*` is preserved for back-compat with kg-factory's running substrate; the project is named Declarum, but the namespace string in the bootstrap catalog carries its history.

## 1 · Abstract

This paper closes the three-session formalization arc. Session 1 articulated the methodology of the substrate primitive; Session 2 extracted the substrate as a distributable artifact at `~/declarum-substrate/`; Session 3 (this paper) names the substrate, defines the v0.1 protocol roadmap, and lays out the post-extraction sequence covering public release, license commit, trademark filing, and the Israel Innovation Authority Tnufa funding application. The roadmap is grounded in the pain-point survey (`docs/research/sag-pain-point-validation-2026-06-18.md`) and the two Sonnet strategy reports (`docs/research/sag-strategy-monetization-ip-2026-06-18.md` and `docs/research/sag-israel-innovation-authority-funding-2026-06-18.md`). The rename scope is deliberately minimized to honor the architect's "soft rename" preference: only the substrate repo gets the new identity; kg-factory's internal vocabulary stays intact. The load-bearing open condition — Hedge 3 from `docs/research/how-to-address-weaknesses.md` (external developer adoption) — gates every public-release item; the roadmap's first concrete step is the substrate's first external adoption signal.

## 2 · The rename — why a new name was chosen

"SAG" (Studio Awareness Gateway) was the substrate's name during the kg-factory build. Two reasons it no longer fits the substrate after extraction:

- **"Studio" is kg-factory's internal vocabulary.** kg-factory organizes its surface into "studios" — named subsystems with declared kind namespaces. The substrate extracted from kg-factory is not coupled to that vocabulary; it works equally well for projects organized as services, modules, agents, or any other shape. The name "Studio Awareness Gateway" embeds kg-factory's structural choice into the substrate's identity.
- **The acronym carries no information without the expansion, and the expansion does not describe what the substrate does.** Awareness is a vague AI-marketing term. Gateway suggests traffic routing when the substrate is fundamentally about declared structure plus an append-only event log. A name that requires the listener to know the project's history before it makes sense is a name that has aged badly.

The chosen replacement name is **Declarum** — Latin coinage meaning "the declared thing," from *declarare* (to make clear, to declare). The name says exactly what the substrate is: the place where structure is declared and validated. The name was selected against three criteria from the Session 3 planning lock-loop:

1. **It describes the primitive, not the use cases.** The substrate is declared event log + payload validation + mutation gates + WebSocket fan-out. The name carries that, not a use-case enumeration. (Anti-shape commitment from Session 2 §6 carries forward.)
2. **It survives being read by a stranger.** A first-time reader who has never seen the codebase should be able to take the name and infer at least the substrate's category. Acronyms whose expansion would not survive that test were rejected.
3. **It has acceptable trademark and sector clearance.** Sonnet's sector-availability research pass produced a verdict before commit; the final name went through that filter.

## 3 · Rename scope — soft rename, not full migration

The architect explicitly chose to minimize the rename surface: *"minimal until im positive about the name."* The scope:

| Surface | Rename action |
|---|---|
| `~/sag-substrate/` (substrate repo) | DONE. Renamed to `~/declarum-substrate/`. README, CLAUDE.md, spec (title + filename), MCP server, plugin manifest, TypeScript package, all skill / agent / command files updated. The protocol's reserved namespace identifier `sag.*` preserved deliberately for back-compat. |
| `docs/methodology/sag-substrate-methodology.md` (Session 1) | RETAINED. One-paragraph naming-note appended pointing to the new name going forward. |
| `docs/methodology/sag-core-extraction.md` (Session 2) | RETAINED. Same naming-note. |
| `docs/methodology/sag-roadmap-and-rename.md` (this paper) | NAMED FROM THE START with the new name as the substrate's identity. Working title "SAG" replaced by the final name on commit. |
| kg-factory `backend/sag.py`, `sag_catalog`, `sag.*` kind names, internal "SAG" vocabulary | RETAINED. kg-factory operates under its historical vocabulary; the substrate's new identity does not propagate inward. |
| `~/.claude/plans/polymorphic-finding-hamming.md` Session 1/2/3 sections | RETAINED. Plan history is not edited retroactively. |
| Memory entries | UPDATED — pointer added from old-name entries to new-name entries; old entries retained for historical lookup. |

The reasoning: the substrate's new identity matters for outside-world communication (publication, marketing, hiring conversations, funding applications); the substrate's historical identity matters for project continuity and grep-ability across years of work. The soft rename serves both. If the architect later chooses a full rename, that migration is its own pass — not foreclosed by this scope.

## 4 · v0.1 protocol additions — the five WITH-EXTENSION items

The pain-point validation survey (`docs/research/sag-pain-point-validation-2026-06-18.md`) classified five pain points as WITH-EXTENSION: pain the substrate addresses if a small named addition ships. Those five become the v0.1 protocol roadmap.

### 4.1 · `file.read` and `file.edit_applied` event kinds (pain points #8 + #9)

**Problem.** Models edit files they haven't read (1-in-3 edits when thinking budget is shallow, per [Issue #42796](https://github.com/anthropics/claude-code/issues/42796)). Edit tool returns success on string-match without confirming semantic correctness (per [Issue #32658](https://github.com/anthropics/claude-code/issues/32658)).

**Substrate addition.** Promote file reads and file edits to first-class events:
- `file.read` — payload `{path: string, lines?: number}`. Emitted by tooling each time a file is read.
- `file.edit_applied` — payload `{path: string, before_hash: string, after_hash: string, expected_diff?: string}`. Payload validation requires `before_hash` and `after_hash`; mismatches between expected and observed diff hashes are rejected at the boundary.

**Substrate-side enforcement.** Two rules in strict-mode (§14 of the spec):
- `file.edit_applied` for a path requires a prior `file.read` for the same path in the same session — substrate emits `sag.input_not_declared` on violation.
- `before_hash` / `after_hash` mismatch with the file's actual disk hash rejects the edit at the gate.

**Demonstration.** Already partially shipped in Session 2's dogfood (`~/declarum-substrate/examples/dogfood/test_sibling_install.py` uses `file_ops.*` kinds with required-hash validation; the dogfood proves the pattern works). v0.1 promotes from project-specific `file_ops.*` to substrate-canonical `file.*`.

**Effort.** Small. ~1 day to update bootstrap catalog + spec.

### 4.2 · Subagent role declaration in dispatch payload (pain point #12)

**Problem.** In multi-agent setups, coordinators drift into doing executor work — no declared boundary between coordinator and subagent responsibilities ([thenewstack 2026 retrospective](https://thenewstack.io/claude-code-vs-cursor-vs-codex-vs-antigravity-2026/)).

**Substrate addition.** Extend `sag.signal_routed` payload (or add a new kind `sag.subagent_dispatched`) with a declared `role` field: `{coordinator | executor | reviewer}`. The substrate enforces:
- A coordinator emitting work events under its own studio_id (rather than dispatch events) is observable as a boundary violation.
- A subagent receiving a `role` it didn't declare in its manifest emits `sag.input_not_declared`.

**Effort.** Small. Payload extension + manifest schema update.

### 4.3 · Prerequisite events for subagent start gates (pain point #13)

**Problem.** Subagents proceed without prerequisites. No declared dependency graph; subagents poll/start based on conversation cues rather than declared event satisfaction.

**Substrate addition.** Subagent manifests gain a `prerequisite_kinds: list` field. Substrate enforces:
- A subagent's first event in a session is rejected (emits `sag.input_not_declared`) if the declared prerequisite kinds are not present in the session log.
- Convention: prerequisite kinds may include `meta.user_approval` for human-gated start.

**Effort.** Medium. Requires session-scoped prerequisite checking at the gate, which is a small extension of the existing `_validate_kind_for_emit` flow.

### 4.4 · Intent-scoped approval gate UI (pain point #19)

**Problem.** Permission approval fatigue — 93% of prompts approved anyway. Per-tool-call approval is safety theater.

**Substrate addition.** The substrate already has `intent_user` and `intent_ai` columns on every event (§4.2 of the spec) and `sag.intent_validation_failed` (declared in §7.2). The missing piece is the consumer-side UI that lets users approve INTENT classes, not per-tool-call:
- A new MCP tool `sag_approve_intent` accepts an intent pattern (e.g. `{intent_user: {action: "build", scope: "canvas"}}`) and persists it as a session-scoped approval.
- The Claude Code plugin gains a `/sag-approve` slash command that lists pending intents + allows batch approval.
- A new `meta.intent_approved` event kind records each approval as a substrate fact.

**Effort.** Medium. UI work + new MCP tool + new kind. Spans both substrate runtime and consumer toolkit.

### 4.5 · Backfill payload schemas for legacy kinds

**Problem.** Identified during Session 2 build: kg-factory's `sag_catalog` has many kinds with empty `{}` payload schemas (the back-compat path from §5.3 of the spec). These ship without validation.

**Substrate addition.** Write a backfill script that takes the implicit shapes (inferred from existing event payloads in kg-factory's `events` table) and proposes a payload schema for each. Architect reviews + commits per kind.

**Effort.** Medium. Script is straightforward; per-kind review is the load-bearing time cost.

### 4.6 · Sequencing

| Item | Priority | Effort | Depends on |
|---|---|---|---|
| `file.*` kinds (4.1) | High — closes 2 pain points directly | Small | None |
| Subagent role declaration (4.2) | Medium | Small | None |
| Prerequisite events (4.3) | Medium | Medium | (4.2) recommended first |
| Intent-scoped approval (4.4) | High — closes major UX pain | Medium | (4.1-4.3) optional dependency |
| Legacy schema backfill (4.5) | Low — back-compat unchanged | Medium | None; runs anytime |

**Recommended order:** 4.1 → 4.2 → 4.3 → 4.4 → 4.5. Total v0.1 effort estimate: 1.5 to 2.5 working weeks.

## 5 · Public release path + Anthropic angle

The first Sonnet strategy report (`docs/research/sag-strategy-monetization-ip-2026-06-18.md`) named the Show HN post as a load-bearing first move because it serves *both* the first-external-adoption signal AND the job-application evidence the Anthropic acqui-hire path requires. Eyal explicitly named Anthropic as a dream employer; this strand gets a dedicated sequence.

### 5.1 · The Show HN post

- ~600 words.
- Framing: the substrate's primitive + the no-API-key worked example + the link to the open-source artifact.
- Anti-shape discipline: describes what the substrate IS, not what it's "for." The reader provides the use cases.
- Closing CTA: "install in your project and tell me what dissolved."
- Goal: first external installer. The substrate's Hedge 3 (external reproduction) closes mechanically when at least one external developer reports back which pain points actually dissolved.

### 5.2 · The publishing surface

| Surface | What ships | Order |
|---|---|---|
| GitHub repo (`github.com/eyalnof/<new-name>-substrate` or org account) | The full `~/declarum-substrate/` artifact | First |
| PyPI | `<new-name>-substrate` Python package + `<new-name>-mcp-server` | After name lock |
| npm | `@<new-name>/client` TypeScript package | After name lock |
| MCP marketplace (Apify / MCPize, ~80% rev share per Sonnet) | The MCP server as a published tool | After PyPI |
| Hugging Face Spaces | A live demo + the standalone skill | Optional, lower priority |

### 5.3 · The Anthropic acqui-hire angle

Sonnet's IP/monetization report named the Humanloop acqui-hire (Anthropic, August 2025 — team of 15 building LLM observability/evaluation) as the precedent. The substrate is architecturally adjacent. Sonnet flagged Anthropic's stated hiring rubric ("ship tools, not demos") as directly on-signal. Sequence:

1. Show HN post lands (5.1).
2. First external adopter reports back; Hedge 3 closes.
3. Open-source artifact accumulates GitHub stars + initial downloads.
4. Job application package assembled: methodology paper (Session 1) + extraction paper (Session 2) + roadmap paper (Session 3, this paper) + Show HN traction metrics + first-adopter testimony.
5. Application to Anthropic via the AI-tooling / developer-platforms team.

Honest constraint: this path takes time. The Show HN is fileable in days; meaningful traction takes weeks-to-months. Sonnet's projection: $7K ARR at 6 months, $68K at 12 months, $318K at 24 months — those are revenue projections, not job-application timeline projections, but the same traction curve drives both.

## 6 · License commit

The first Sonnet strategy report recommended the Functional Source License version 2.0 (FSL-2.0): source-available, free for non-commercial + non-competitive use, automatically transitions to MIT after 2 years (so older versions become permissively-licensed even if commercial use is restricted on current versions). Sentry's $100M+ ARR validates the model.

### 6.1 · The license commit

Replace `~/declarum-substrate/README.md`'s "License under active review" placeholder with:

- A `LICENSE` file containing FSL-2.0 text with explicit grant + restriction language.
- A `LICENSE-MIT` file containing the post-2-year transition text (this is the FSL-2.0 standard pattern).
- README updated to name the license + link to the FSL site for the licensee's reference.
- Spec at `~/declarum-substrate/spec/sag-protocol-1.0.md` carries a separate notice — the protocol specification itself is recommended to ship under CC0 or a similarly permissive license so that competing implementations are not legally encumbered by the choice of license on the reference implementation.

### 6.2 · The commercial-use boundary

FSL-2.0 prohibits "competing use" — building a substitute substrate intended to compete with the licensed substrate. Internal use, derivative use, and use as a dependency are all permitted. Non-competing commercial use is permitted.

### 6.3 · Effort

Small. ~1-2 hours: read FSL-2.0, draft both files, commit, update README. The decision is the work; the file edit is mechanical.

## 7 · Trademark filing

The first Sonnet strategy report recommended ILPO (Israel Patent Office) trademark filing for the chosen name. Cost: ~NIS 800-1,200 official fees, plus optional attorney support (~NIS 3,000-6,000). International coverage via WIPO / Madrid Protocol is post-traction.

### 7.1 · Pre-filing — sector clearance (done)

The Sonnet sector-check report at `docs/research/sag-rename-tm-sector-check-2026-06-18.md` (returns during Session 3 planning) is the pre-filing clearance pass. It identifies whether the chosen name has substantive conflict in developer-tooling / AI-infrastructure. The architect's commit happens only after the report returns green or yellow-with-narrowing.

### 7.2 · Filing path

- File at ILPO under the chosen name in the relevant Nice Classification class(es) — most likely Class 9 (software) + Class 42 (software services).
- Filing can be done directly via ILPO's online portal (cheaper) or via attorney (faster + lower error rate).
- Standard ILPO timeline: 6-12 months to examination + grant.
- Madrid Protocol international extension is a post-traction decision (Sonnet recommends after first paying customer or 100+ GitHub stars).

### 7.3 · Trade-secret discipline (Sonnet's parallel recommendation)

Sonnet flagged that trade-secret discipline on the catalog schema is stronger than patent at this stage. The kg-factory `sag_catalog` table is the substrate's structural innovation; the catalog's specific bootstrap kinds + validation regex shape are protectable as trade secrets if not publicly disclosed. **For the substrate going public: the bootstrap kinds are spec-documented (and therefore public); the architectural choices behind them (which kinds chosen, how they compose, which to add in v0.1) are the trade-secret surface.**

## 8 · Tnufa / IIA funding application

The second Sonnet report (`docs/research/sag-israel-innovation-authority-funding-2026-06-18.md`) named Tnufa as the right first program for Eyal's stage: fileable today without incorporating, NIS 200K (~USD 52K) at 80%, 12 months, 3% royalty on future revenue, no equity, 26% baseline approval rate (~100 awards/year).

### 8.1 · Application timeline (60-90 days)

| Week | Activity |
|---|---|
| 1-2 | Assemble evidence package (methodology paper, extraction paper, pain-point validation, dogfood test, three production Verbalogix deployments as execution evidence) |
| 3-4 | Draft business plan (R&D plan + financial projections + market analysis + IP-ownership claims) |
| 5-6 | Architect review + revisions |
| 7-8 | File at innovationisrael.org.il (Hebrew portal) |
| 9+ | Tnufa response timeline (typically weeks to months) |

### 8.2 · Permissible budget categories (per Sonnet)

- Sub-contractor for MCP server packaging
- Trademark filing (the ILPO costs from §7)
- Market research
- Business consultant fees

The 20% self-contribution (~NIS 50K equivalent) is the architect's own time, which is implicit in the application.

### 8.3 · Incorporation decision

Sonnet's recommendation: incorporate regardless of Tnufa. The Israeli Private Ltd. takes 1-3 business days and costs ~NIS 2,500. It is NOT required for Tnufa but opens the Startup Fund Pre-Seed (IIA co-invests 60% alongside private investor, up to NIS 1.5M) post-Tnufa. Standard two-stage path: Tnufa → Startup Fund. Incorporate after Tnufa decision OR before (no penalty either way for Tnufa specifically).

### 8.4 · Verification flag

Sonnet's report explicitly flagged: grant amounts, eligibility caps, and program parameters can change. All structural requirements should be confirmed at innovationisrael.org.il (Hebrew portal) or by direct IIA contact before filing.

## 9 · Verification path — how to test or refute this roadmap

Three steps from "defensible" to "demonstrated":

1. **Read the cited reports.** The pain-point survey, the weakness audit, and both Sonnet reports are the evidence base. Verify the cited claims hold at their cited paths.
2. **Execute the soft rename** for the substrate repo only. After Sonnet's sector-check returns + the architect locks the name, the rename is one find/replace pass per file. Verify by `grep -r SAG ~/declarum-substrate/` returning zero unexpected matches.
3. **Ship the Show HN post.** This is the load-bearing roadmap action. It tests whether the substrate's claims survive contact with an audience that has no prior context — the same "hostile reader" the methodology papers were written for. The post landing + at least one external installer reporting back closes Hedge 3 and unlocks the rest of the public-release sequence.

## 10 · What this paper is NOT

- This paper does NOT commit to the final name. Sonnet's sector-check must return; the architect's commit is final.
- This paper does NOT execute the rename. The rename is a separate action after the name is locked.
- This paper does NOT publish the substrate. Publication is gated on Hedge 3 closure (external reproduction).
- This paper does NOT commit to FSL-2.0 specifically. Sonnet recommended; the architect chooses. Other source-available licenses (BSL, Elastic License v2, custom) remain options.
- This paper does NOT file the Tnufa application. It documents the path; filing is a separate sequence.
- This paper does NOT claim the substrate's value can be proven without external adopters. Hedge 3 from `docs/research/how-to-address-weaknesses.md` §4 remains open as the load-bearing falsification test.
- This paper does NOT update Sessions 1 + 2. The soft rename scope (§3) explicitly preserves them.
- This paper does NOT make commercial revenue projections. Sonnet's $7K → $68K → $318K projections live in the IP/monetization report; this paper cites them only as projections, not as commitments.
- This paper does NOT promise an Anthropic position. The path is named; the application's success is not in any one party's hands.

## 11 · Open questions worth naming

- **Does the substrate's first external adopter actually report back?** Hedge 3. Without it, the public-release sequence stalls.
- **Does the new name survive 12 months without being renamed again?** The Sonnet sector-check reduces but does not eliminate the risk.
- **Does the FSL-2.0 license model produce adoption-friction the spec didn't anticipate?** Sentry's experience suggests no; the substrate's developer-tool positioning suggests similar but is untested for this exact shape.
- **Does Tnufa approve?** 26% baseline; well-constructed apps in AI/software 35-50% per Sonnet. Real probability is unknown until filing.
- **Does the no-API-key model dissolve cost attribution in practice?** Architectural claim clean (Session 2 §7); empirical claim untested.
- **Does the v0.1 protocol roadmap stop at five items, or do more emerge from external adopters' usage?** The pain-point survey captured June-2026 documented pain; new pain shapes from real adoption are the load-bearing input to v0.2.

---

## Provenance

Claude session 2026-06-18 (initial draft) + 2026-06-19 (standalone-polish pass). Termux on Android, kg-factory working directory. The initial draft was written while Sonnet's name sector-check ran in background; the rename was applied when the verdict returned and Eyal locked Declarum. All citations resolve to documents already shipped or to the substrate artifact at `~/declarum-substrate/`. The soft-rename scope from §3 governs all migration scope; kg-factory's "SAG" vocabulary is preserved deliberately.

Cross-refs:
- `docs/methodology/sag-substrate-methodology.md` — Session 1.
- `docs/methodology/sag-core-extraction.md` — Session 2.
- `docs/research/sag-pain-point-validation-2026-06-18.md` — §4 v0.1 roadmap source.
- `docs/research/how-to-address-weaknesses.md` — Hedge 3 gates §5.
- `docs/research/sag-strategy-monetization-ip-2026-06-18.md` — §5 + §6 + §7 sources.
- `docs/research/sag-israel-innovation-authority-funding-2026-06-18.md` — §8 source.
- `docs/research/sag-rename-tm-sector-check-2026-06-18.md` — §2 + §7.1 source (pending at draft time).
- `~/declarum-substrate/` — the artifact being renamed.
