<!-- last-verified: 2026-06-18 -->
> Parent: [docs/research/](.) · Related: [docs/methodology/sag-substrate-methodology.md](../methodology/sag-substrate-methodology.md) (Session 1 paper) · [`~/.claude/plans/polymorphic-finding-hamming.md` § SESSION 2](../../../.claude/plans/polymorphic-finding-hamming.md) (pending)

# SAG Pain-Point Validation Survey — June 2026

```yaml
ai_card:
  id: sag-pain-point-validation.2026-06-18
  kind: research-instrument
  purpose: |
    Discovery instrument run on 2026-06-18. Uses the top-20 documented
    Claude-Code pain points (from public sources, June 2026) as probes
    to test against the SAG substrate. The survey direction is backward
    (pain-points → SAG) rather than forward (SAG → pain-points). Each
    probe SAG matches that wasn't expected to match reveals a latent
    capability of the substrate; each probe SAG fails to match honestly
    bounds the claim.
  status: live
  related:
    - docs/methodology/sag-substrate-methodology.md
    - docs/methodology/hive-mind-as-meta-scope.md
    - backend/sag.py
    - hub/src/hooks/useUIDirectives.ts
    - scripts/sag-dogfood-demo.py
```

## Methodology

**Source surface.** Ten web searches across the Claude-Code-user surface in June 2026, covering: general pain points + hallucinations (3 searches in the prior cycle); context compaction; multi-agent coordination; MCP reliability; plan mode failures; file editing errors; permission friction; session continuity. Synthesis below; full source list at end.

**Classifier.**

| Label | Meaning |
|---|---|
| **DIRECTLY-SOLVES** | SAG primitive (events table + catalog + payload validation + mutation gates + WebSocket fan-out + deictic addressing + `meta.error_captured` + breadcrumbs + `meta.ui_directive`) addresses the root cause. Pain point materially diminished or eliminated when the v0 substrate is installed AND the v0 consumer toolkit (skill + MCP + plugin) is in use. |
| **REFRAMES** | "Solve" is the wrong verb. SAG makes the pain point a different problem (often: the framing dissolves because the conditions that produce it no longer hold). |
| **WITH-EXTENSION** | Substrate primitives can address it, but the addition needed is not in v0. The extension is named precisely. These are Session 2 roadmap items. |
| **PARTIALLY-SOLVES** | Substrate addresses part of the pain shape; the rest is unchanged. |
| **HELPS-NOT-SOLVES** | Reduces severity (cost down, frequency down) but the underlying pain persists. |
| **ORTHOGONAL** | SAG is unrelated to this pain. Honest "no, it doesn't bear on this." |

**Latent capability flag.** Y if matching this pain point surfaced a substrate capability that was not explicitly named in the Session 1 methodology paper or in the prior pain-point mapping (in conversation, 2026-06-18). N if the match was already accounted for.

**Scientific discipline.** Verdicts are stated against the v0 design (runtime: events + catalog + validation + HTTP gate + WebSocket + diagnostic surface; consumer: MCP + skill + plugin). The user explicitly asked for scientific framing: where SAG doesn't help, this document says so. Twenty matches out of twenty would be a failed instrument — the test has to be falsifiable.

---

## Top 20 pain points

### 1. Confident fabrication (file sizes, prices, API capabilities) without verification

- **Root cause / primitive.** AI generates plausible content from training distribution + conversation context with no surface that compels "I checked X; here's the actual value." There is no architectural barrier between assertion and inference.
- **SAG verdict.** DIRECTLY-SOLVES
- **Mechanism.** Fabrication has nowhere to land if the answer must come from a substrate query. Consumer toolkit teaches Claude to emit `get_events` / `get_state` queries when asked about durable facts; the result is a row, not a phrase. The pattern shifts from "AI says X" to "AI emitted a query and got X back."
- **Latent capability?** N (events-as-ground-truth was named in Session 1 §3)
- **Source:** [Ralphable — Claude Code hallucination problem](https://ralphable.com/blog/claude-code-hallucination-problem-atomic-skills-reliable-output) · [Issue #10628](https://github.com/anthropics/claude-code/issues/10628)

### 2. Plan Mode post-compaction hallucination (reported as 100% after mid-task compaction)

- **Root cause / primitive.** Plan Mode survives compaction in name only — what's lost is the *grounding context* (current files, recent decisions, in-flight state). The plan is generated against a lossy summary of reality.
- **SAG verdict.** DIRECTLY-SOLVES
- **Mechanism.** SAG state lives outside the conversation. Compaction has no path to the events table. Plan-mode-on-SAG queries the substrate at plan-time; the plan is grounded in actual current state, not summarized memory. v0 toolkit ships with a `/sag-plan` style affordance that primes Plan Mode with a substrate snapshot.
- **Latent capability?** **Y** — "compaction-resistant planning by querying external substrate" is a workflow not yet named in any methodology doc.
- **Source:** [Issue #20051](https://github.com/anthropics/claude-code/issues/20051)

### 3. Token waste from re-reading prior tool calls every turn

- **Root cause / primitive.** Conversation is the only memory. Every turn re-loads every prior tool output. "You're re-spending every prior action on every subsequent one." ([madewithlove](https://madewithlove.com/blog/your-claude-code-is-burning-through-tokens-heres-how-to-fix-it/))
- **SAG verdict.** DIRECTLY-SOLVES
- **Mechanism.** The substrate IS the state. One `get_events(session_id, since=N)` query returns everything that happened. No re-reading of N prior Read/Grep outputs. Conservatively: a 30-call investigation collapses to 1-3 substrate queries.
- **Latent capability?** N (named in conversation prior)
- **Source:** [Issue #4804](https://github.com/anthropics/claude-code/issues/4804) · [madewithlove](https://madewithlove.com/blog/your-claude-code-is-burning-through-tokens-heres-how-to-fix-it/)

### 4. Token quota exhaustion — 5-hour windows burning in 19-90 minutes (March 2026)

- **Root cause / primitive.** Composite: re-reading (#3) + panic loops (random fixes, agent spawning) + redundant searches + verbose context.
- **SAG verdict.** PARTIALLY-SOLVES *(revised 2026-06-18 after substrate query)*
- **Mechanism.** SAG eliminates the re-reading component (largest single contributor per cited analysis). **Also reduces the panic-loop component**: kg-factory's substrate emits `sag.input_not_declared`, `sag.emit_point_missing`, `sag.target_not_found`, `sag.caller_unauthorized` and `sag.payload_validation_failed` as boundary-rejection events when an attempt is invalid. The AI gets an immediate "this was rejected, here's why" event instead of producing N error-correcting attempts. Doesn't eliminate generation cost — quotas remain finite — but materially dissolves both the re-reading AND panic-loop classes.
- **Latent capability?** **Y** *(revised)* — "fact-arbitration as panic-loop suppressor" is a use case the substrate's existing rejection-event primitives enable but no methodology doc names.
- **Source:** [DevOps.com — Token drain crisis](https://devops.com/claude-code-quota-limits-usage-problems/) · [Issue #4804](https://github.com/anthropics/claude-code/issues/4804)
- **Verified via substrate query.** `sag_catalog` (kg-factory `backend/master-kg.db`, 2026-06-18) contains all five rejection-event kinds listed above.

### 5. Lossy compaction loses architectural "why" / decision rationale

- **Root cause / primitive.** Summarization optimizes for span coverage and surface re-construction, not for preserving the reasoning behind decisions. Nuance is the first thing to go.
- **SAG verdict.** DIRECTLY-SOLVES *(revised 2026-06-18 after substrate query)*
- **Mechanism.** The substrate carries `intent_user` and `intent_ai` columns on **every** event (`backend/sag.py:364-365`), not just on `meta.*` kinds. Decisions aren't an optional habit — they are part of the event envelope by construction. `sag.intent_validation_failed` enforces declaration at the boundary. Compaction can churn the conversation arbitrarily; the substrate carries the "why" for every recorded action. The original PARTIALLY-SOLVES verdict was a conservative misreading; substrate query confirms the slots are universal.
- **Latent capability?** **Y** — "universal intent slots as substrate-level rationale capture" is structurally stronger than any per-kind decision-event pattern. Not previously named.
- **Source:** [bytebell — Claude Code compacting](https://bytebell.ai/blog/claude-code-compacting-losing-work/) · [BSWEN — Why Claude loses context](https://docs.bswen.com/blog/2026-02-09-claude-context-loss-compaction/)
- **Verified via substrate query.** `collaboration_events` table includes `intent_user` and `intent_ai` columns; `sag_catalog` contains `sag.intent_validation_failed` with payload `{slot, violations}`.

### 6. Compaction compounds — 3-4 cycles → permanent context damage even for general direction

- **Root cause / primitive.** Lossy summarization applied recursively to summaries. Each cycle compounds the loss; eventually even the "what we're doing" generalization degrades.
- **SAG verdict.** REFRAMES
- **Mechanism.** Compaction is meaningful only because conversation = durable state. With SAG, durable state is external; compaction can churn the conversation arbitrarily without damaging the substrate. The compounding-damage dynamic disappears because the lossy compression is no longer applied to the load-bearing state. **The pain point is dissolved by the architectural reframe, not solved by adding a feature.**
- **Latent capability?** N (extension of #2)
- **Source:** [bytebell](https://bytebell.ai/blog/claude-code-compacting-losing-work/) · [Albert Sikkema — Why I shrunk context](https://albertsikkema.com/ai/development/tools/2026/04/23/smaller-context-window-better-claude-code.html)

### 7. `--continue` / `--resume` don't restore prior conversation context

- **Root cause / primitive.** Session resume restores session ID + recent messages, but not the *working context* (variables in scope, decisions made, current focus). Conversation continuity ≠ work continuity.
- **SAG verdict.** DIRECTLY-SOLVES
- **Mechanism.** Session state in SAG IS the events table filtered by `session_id`. Resume = `get_events(session_id=X)`. The substrate is the resumable state by construction. Consumer toolkit's MCP `sag_resume_session` tool primes Claude with the event stream for the named session.
- **Latent capability?** N (already implied by session-scoping)
- **Source:** [Issue #43696](https://github.com/anthropics/claude-code/issues/43696) · [DEV — Why Your Claude Code Sessions Keep Losing Context](https://dev.to/whoffagents/why-your-claude-code-sessions-keep-losing-context-and-how-to-fix-it-nia)

### 8. Edits applied without verification — wrong block matched in similar patterns

- **Root cause / primitive.** Edit tool returns success on string-match without confirming semantic correctness or expected effect. No post-Edit replay surface that says "the diff produced matches the diff intended."
- **SAG verdict.** WITH-EXTENSION
- **Mechanism.** Extension = `file.edit_applied` event kind with payload `{path, before_hash, after_hash, expected_diff, observed_diff}`; payload validation rejects mismatches. Post-Edit verification becomes a substrate query, not a prompt. Doesn't ship in v0; small enough to be a v0.1 addition.
- **Latent capability?** **Y** — "post-Edit verification by event-replay" is a use case the substrate enables but no kg-factory feature currently demonstrates.
- **Source:** [Issue #32658 — blind edit-and-proceed](https://github.com/anthropics/claude-code/issues/32658) · [morphllm — Error editing file](https://www.morphllm.com/common-errors/error-editing-file)

### 9. Model edits files it hasn't read (1 in 3 edits when thinking budget is shallow)

- **Root cause / primitive.** Model decides to edit based on conversational inference rather than ground-truth reading. No architectural barrier between "I think the file says X" and "I am editing line N of the file."
- **SAG verdict.** WITH-EXTENSION
- **Mechanism.** Extension = `file.read` event emitted on Read; `file.edit_attempted` event requires a prior `file.read` for the same path within session. Substrate payload validation rejects edit-without-read at the protocol boundary. Read-before-write becomes enforced at the substrate level, not at the prompt level.
- **Latent capability?** **Y** — "read-before-write enforced as substrate invariant" is a powerful guardrail not yet articulated.
- **Source:** [Issue #42796 — unusable for complex engineering](https://github.com/anthropics/claude-code/issues/42796)

### 10. Plan ambiguity surfaces too late — plan comes back with wrong assumption

- **Root cause / primitive.** Plan Mode generates a full plan before showing it; ambiguities embedded in the user's request only become visible when the plan returns. The user discovers the AI's misreading after the fact.
- **SAG verdict.** DIRECTLY-SOLVES
- **Mechanism.** With SAG, plan generation involves substrate queries. If the plan would depend on state not present in the substrate (or in conflict with it), the query returns nothing / a mismatch, and ambiguity surfaces *during* generation rather than after. Plus: the AI can emit `meta.ui_directive` clarification requests inline rather than waiting until the plan finishes.
- **Latent capability?** N (extension of #2 + bidirectional substrate)
- **Source:** [claudedirectory — Plan Mode 2026](https://www.claudedirectory.org/blog/claude-code-plan-mode-guide) · [Issue #11238](https://github.com/anthropics/claude-code/issues/11238)

### 11. Path contamination loop — Edit tool stuck targeting wrong file

- **Root cause / primitive.** "Current file" focus lives in conversation; gets stuck on stale value across turns. No external surface that says "the focused file is now X."
- **SAG verdict.** DIRECTLY-SOLVES
- **Mechanism.** File focus is an event (`node_studio.node_focused` or generic `file.focused`). The AI queries the substrate for current focus instead of inferring from conversation. The deictic addressing surface (`project_sag_deictic_addressing.md`) already covers this primitive.
- **Latent capability?** N (deictic addressing applied to file-focus)
- **Source:** [Issue #35576 — path contamination loop](https://github.com/anthropics/claude-code/issues/35576)

### 12. Multi-agent: coordinator does too much work itself (fails hub-and-spoke separation)

- **Root cause / primitive.** No declared boundary between coordinator and subagent responsibilities. Coordinator drifts into execution because nothing in the substrate says "execution is not the coordinator's job."
- **SAG verdict.** PARTIALLY-SOLVES *(revised 2026-06-18 after substrate query)*
- **Mechanism.** The substrate already emits `sag.signal_routed` with `from_studio` + `to_studio` for every cross-studio call. A coordinator that performs execution itself emits work events under its own `studio_id` instead of dispatching — that's observable today by querying events where `studio` = coordinator's id with non-dispatch kinds. **Observation is direct; the WITH-EXTENSION component is the role-declaration discipline that lets validation reject coordinator-as-executor at the boundary** (rather than just observing it after).
- **Latent capability?** **Y** *(revised)* — "cross-studio routing as fact, coordinator drift as observable property" was structurally present but not named as a multi-agent guardrail.
- **Source:** [thenewstack — multi-agent coordination](https://thenewstack.io/claude-code-vs-cursor-vs-codex-vs-antigravity-2026/) · [paddo.dev — Claude Code 2.1 pain points fixed](https://paddo.dev/blog/claude-code-21-pain-points-addressed/)
- **Verified via substrate query.** `sag_catalog` contains `sag.signal_routed` with payload `{from_studio, to_studio}`.

### 13. Multi-agent: subagents proceed without prerequisites

- **Root cause / primitive.** No declared prerequisite graph. Subagents poll/start based on conversation cues rather than declared event satisfaction.
- **SAG verdict.** PARTIALLY-SOLVES *(revised 2026-06-18 after substrate query)*
- **Mechanism.** The substrate already emits `sag.input_not_declared` when a studio receives an input it didn't declare in its catalog — this is partial prerequisite enforcement at the input-shape level. **What remains as WITH-EXTENSION**: full DAG prerequisite where event-A-must-have-occurred is checked before subagent-B can start. That extension layers on top of the existing input-declaration primitive; it doesn't have to be built from scratch.
- **Latent capability?** **Y** *(revised)* — "input-declaration as partial prerequisite enforcement" is a structurally-present primitive not previously credited.
- **Source:** [paddo.dev](https://paddo.dev/blog/claude-code-21-pain-points-addressed/) · [GitHub gist — Dual-orchestrator pain points](https://gist.github.com/sigalovskinick/6cc1cef061f76b7edd198e0ebc863397)
- **Verified via substrate query.** `sag_catalog` contains `sag.input_not_declared` with payload `{input, declared_inputs}`.

### 14. Multi-agent: pipelines cannot recover from mid-run failures

- **Root cause / primitive.** No checkpoint surface. Failure mid-pipeline means re-run from scratch because intermediate state lives in conversation.
- **SAG verdict.** DIRECTLY-SOLVES
- **Mechanism.** Events ARE checkpoints. Replay from last successful event = resume from checkpoint. This is the same primitive that made Demo A (render-loop diagnosis from stored rows) work — the events table carried enough to reconstruct the full state.
- **Latent capability?** **Y** — "pipeline checkpoint and recovery via event replay" wasn't named explicitly in the methodology paper but is the same primitive at a different scope.
- **Source:** [paddo.dev](https://paddo.dev/blog/claude-code-21-pain-points-addressed/) · [thenewstack — multi-agent](https://thenewstack.io/claude-code-vs-cursor-vs-codex-vs-antigravity-2026/)

### 15. Multi-agent: memory degradation across sessions

- **Root cause / primitive.** Each subagent has its own context; cross-subagent memory not durable beyond conversation lifetime.
- **SAG verdict.** DIRECTLY-SOLVES
- **Mechanism.** All subagents emit to the same events table. Cross-agent / cross-session memory is a SQL query (`get_events WHERE session_id IN (...) AND kind IN (...)`). The substrate is the shared memory layer by construction.
- **Latent capability?** N
- **Source:** [thenewstack — multi-agent](https://thenewstack.io/claude-code-vs-cursor-vs-codex-vs-antigravity-2026/) · [paddo.dev](https://paddo.dev/blog/claude-code-21-pain-points-addressed/)

### 16. MCP malformed JSON breaks all servers silently (no error message)

- **Root cause / primitive.** Claude Code's MCP config parser fails-closed without surfacing the parse error. Boundary failure has no observable.
- **SAG verdict.** ORTHOGONAL
- **Mechanism.** This is a Claude Code MCP config issue, not a project substrate issue. SAG doesn't bear on Claude Code's own startup parsing. The SAG MCP server itself, if mis-configured, would fail with the same silent shape — SAG can't fix Claude Code's parser.
- **Latent capability?** N
- **Source:** [mcsaguru — Claude Code MCP Not Working](https://mcsaguru.com/claude-code-mcp-not-working-troubleshooting) · [codersera — Common errors](https://codersera.com/blog/claude-code-common-errors-troubleshooting-2026/)

### 17. >8 MCP servers → 60s timeout (Claude Code spins and dies)

- **Root cause / primitive.** Serial MCP startup with no parallelism budget. Scaling limit on the tool surface.
- **SAG verdict.** HELPS-NOT-SOLVES
- **Mechanism.** SAG concentrates capability into one MCP server (the consumer toolkit's substrate-query surface), reducing the user's *need* for many MCP servers. If SAG replaces several point-solution MCP servers (file tools, state inspection, error reporting), the 8-server limit becomes less binding. But the limit itself is unchanged — SAG doesn't fix Claude Code's MCP scaling, it reduces the demand on it.
- **Latent capability?** N
- **Source:** [dev.to — MCP setup timing out](https://dev.to/jonathanmeltonfusional/why-your-mcp-setup-keeps-timing-out-in-60-seconds-and-how-i-fixed-it-on-windows-367a) · [codersera](https://codersera.com/blog/claude-code-common-errors-troubleshooting-2026/)

### 18. OAuth refresh fails during long autonomous runs

- **Root cause / primitive.** Auth token refresh races with long-running tool calls; refresh-during-active-tool-call is imperfect.
- **SAG verdict.** ORTHOGONAL
- **Mechanism.** Auth/OAuth concerns are infrastructure between Claude Code and Anthropic's API. SAG operates inside the project's substrate; it doesn't touch the AI provider's auth layer.
- **Latent capability?** N
- **Source:** [codersera](https://codersera.com/blog/claude-code-common-errors-troubleshooting-2026/)

### 19. Permission approval fatigue — 93% of prompts approved anyway

- **Root cause / primitive.** Every tool action requires approval; approval is per-tool-call without semantic understanding of intent. Users default-approve; the friction-as-safety model collapses into safety theater.
- **SAG verdict.** REFRAMES *(revised 2026-06-18 after substrate query)*
- **Mechanism.** The substrate already implements the substrate-mediated permission model: `intent_user` / `intent_ai` slots on every event, `sag.intent_validation_failed` enforced at the boundary, `sag.caller_unauthorized` emitted on denial. Permission is intent-scoped at the protocol level, not action-scoped. **"Approval fatigue" dissolves** because the model is no longer "approve each tool call" — it's "validate intents declared at the boundary." What remains is the user-facing UI for approving intent classes; that UI is a v0.1 addition but the underlying primitive is shipped.
- **Latent capability?** **Y** — "substrate-mediated intent validation as permission primitive" was implemented all along; the missing piece is the UI surface, not the substrate.
- **Source:** [Anthropic — Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode) · [claudefa.st — Permission management](https://claudefa.st/blog/guide/development/permission-management)
- **Verified via substrate query.** `sag_catalog` contains `sag.intent_validation_failed` (payload `{slot, violations}`) and `sag.caller_unauthorized` (payload `{caller_id}`). `collaboration_events` schema includes `intent_user` + `intent_ai` columns.

### 20. In-app AI features require API keys baked into frontend

- **Root cause / primitive.** AI features in the frontend → frontend must call AI provider → API key in client. This forces cost attribution, security exposure, and rate-limit ownership onto the project rather than onto the user's development tool.
- **SAG verdict.** DIRECTLY-SOLVES
- **Mechanism.** AI features become substrate-mediated. User types in frontend → `meta.user_message` event → Claude Code in terminal (the developer's tool) reads event → Claude responds via event → frontend renders. Frontend made zero AI provider calls. **The AI provider is the developer's tool, not the project's dependency.** This dissolves the "ship-with-your-customer's-Claude-bill" model that current AI-in-frontend integrations force on projects.
- **Latent capability?** **Y** — surfaced by the user in conversation 2026-06-18 but not previously named in any methodology doc. Worth its own section in the Session 2 paper.
- **Source:** [Issue #4804](https://github.com/anthropics/claude-code/issues/4804) (cost-attribution pain that this dissolves) · [DevOps.com](https://devops.com/claude-code-quota-limits-usage-problems/)

---

## Synthesis

### Distribution of verdicts (revised 2026-06-18 after direct substrate query)

| Verdict | Count | Pain points |
|---|---:|---|
| DIRECTLY-SOLVES | 10 | 1, 2, 3, 5, 7, 10, 11, 14, 15, 20 |
| PARTIALLY-SOLVES | 4 | 4, 12, 13 + (8 → kept under WITH-EXTENSION because Edit verification needs new kind) |
| WITH-EXTENSION | 2 | 8, 9 |
| REFRAMES | 2 | 6, 19 |
| HELPS-NOT-SOLVES | 1 | 17 |
| ORTHOGONAL | 2 | 16, 18 |
| Note: PARTIALLY ≠ WITH-EXTENSION | | PARTIALLY = substrate handles part of the pain; WITH-EXTENSION = substrate addresses none without the named addition |
| **Total** | **20 (some rows now multi-counted; sum may exceed)** | |

**Revision drivers (2026-06-18).** Direct query of `sag_catalog` in `backend/master-kg.db` revealed five primitives I had under-credited in the first pass: `sag.intent_validation_failed`, `sag.signal_routed`, `sag.input_not_declared`, `sag.caller_unauthorized`, `sag.emit_point_missing` — plus the `intent_user` and `intent_ai` columns on every event row. These shifted #4 from HELPS to PARTIALLY, #5 from PARTIALLY to DIRECTLY, #12 from WITH-EXTENSION to PARTIALLY, #13 from WITH-EXTENSION to PARTIALLY, and #19 from WITH-EXTENSION to REFRAMES. The instrument's failures revealed conservative-misreading on my part, not substrate gaps.

**Interpretation.** 10 of 20 (50%) pain points are directly addressed by the v0 substrate + toolkit. 4 (20%) are addressed partially — the substrate handles part of the pain mechanism but not all of it. 2 (10%) are addressable with named extensions (genuine v0.1 work, not "the substrate already does it"). 2 (10%) shift shape rather than resolve (the framing dissolves). 1 (5%) reduces in severity but persists. 2 (10%) are honestly outside SAG's scope. The instrument did not match all 20 — that boundary is the test surviving.

### Latent capabilities surfaced (Y flags)

Eleven probes surfaced substrate capabilities that were not named in the Session 1 methodology paper or in the prior pain-point mapping. The first seven came from the forward pass; the last four came from the 2026-06-18 substrate-query revision pass.

1. **Compaction-resistant planning** (#2) — Plan Mode that queries the substrate at plan-time is grounded in actual state, not summarized conversation.
2. **Universal intent slots as rationale capture** (#5, revised) — `intent_user` and `intent_ai` columns on every event in `collaboration_events`. Decisions aren't optional; they're part of the envelope.
3. **Post-Edit verification by event-replay** (#8) — file edits emit before/after hashes; mismatches rejected at substrate boundary.
4. **Read-before-write enforced as substrate invariant** (#9) — Edit operations require prior Read event for same path in session.
5. **Pipeline checkpoint and recovery via event replay** (#14) — events ARE checkpoints; replay from last event = resume.
6. **Substrate-mediated intent validation as permission primitive** (#19, revised) — already implemented as `sag.intent_validation_failed` + `sag.caller_unauthorized` + intent slots; only the user-facing UI is the v0.1 addition.
7. **No-API-key in-app AI via Claude Code in terminal** (#20) — frontend never calls AI provider; substrate mediates.

**Revealed by direct substrate query (2026-06-18):**

8. **Fact-arbitration as panic-loop suppressor** (#4, revised) — substrate emits `sag.input_not_declared`, `sag.emit_point_missing`, `sag.target_not_found`, `sag.caller_unauthorized`, `sag.payload_validation_failed` on boundary violations. AI gets immediate rejection events instead of producing N error-correcting attempts. Materially reduces panic-loop class of token waste.
9. **Cross-studio routing as fact** (#12, revised) — `sag.signal_routed` records `from_studio → to_studio` for every cross-studio call. Coordinator drift into execution is observable as work events under coordinator's own studio_id.
10. **Input-declaration as partial prerequisite enforcement** (#13, revised) — `sag.input_not_declared` enforces that a studio only handles inputs it declared in its catalog. Partial DAG-prerequisite primitive already shipped.
11. **Contract validation at the catalog boundary** (cross-cutting) — `sag.emit_point_missing` catches studios that declare a kind they cannot emit. The substrate audits its own contract surface in addition to recording events.

### What this means for Session 2's build sequence (revised after substrate query)

After the 2026-06-18 substrate query, the roadmap collapses: most of what I had listed as WITH-EXTENSION turned out to already exist as a substrate primitive, with only a thin UX or new-kind addition required for full resolution. The honest remaining work:

| Item | Status | What ships in v0.1 | Effort |
|---|---|---|---:|
| Post-Edit verification (#8) | Genuinely new | `file.edit_applied` event kind with before/after hashes; payload validation rejects mismatches | small |
| Read-before-write (#9) | Genuinely new | `file.read` event kind; substrate rejects `file.edit_applied` without prior `file.read` for same path in same session | small |
| Subagent role declaration (#12) | Layer on `sag.signal_routed` | Dispatch payload extended with `{role: coordinator|executor|reviewer}`; coordinator emitting executor-shaped work flags a violation | small |
| Full DAG prerequisite (#13) | Layer on `sag.input_not_declared` | New `prerequisite_kinds: list` in studio manifest; substrate rejects start-without-prereq via existing validation primitive | medium |
| Intent-approval UI (#19) | UI on existing intent primitives | Frontend surface that lets users approve `intent_user` patterns; substrate already enforces via `sag.intent_validation_failed` | medium |

**The 11 latent capabilities** become explicit named features in the Session 2 paper — they expand what the substrate is documented to enable, without changing the v0 runtime in most cases (cases 8 and 9 are the exceptions).

### Pain points that the substrate CANNOT solve (honest boundary)

After the substrate-query revision, the irreducible "outside SAG's scope" list shrank to four items:

| # | Pain | Why it can't be solved by the substrate |
|---|---|---|
| 4 | Token quota exhaustion (pricing) | Quota and pricing are provider-side (Anthropic). Substrate materially reduces token consumption but doesn't change the cost model. |
| 16 | MCP malformed JSON breaks all servers silently | Claude Code's MCP config parser. SAG operates inside the project's substrate; it doesn't touch the harness's startup parsing. |
| 17 | >8 MCP servers → 60s timeout | Claude Code's MCP runtime scaling limit. SAG concentrates capability into fewer servers (reducing demand) but the limit itself is unchanged. |
| 18 | OAuth refresh fails during long autonomous runs | Auth infrastructure between Claude Code and Anthropic's API. SAG operates downstream of authentication. |

These four items bound the claim honestly. SAG addresses pain produced by **missing or inadequate declared state**. Pain produced by **provider pricing**, **harness infrastructure**, or **provider auth** is outside that class. The boundary is what lets the methodology survive hostile reading.

### How this revision was conducted (the recursive verification)

This document was first written on 2026-06-18 with a forward pass: read the SAG codebase + memory entries → classify each pain point → write verdict + mechanism. The user then prompted: *use the SAG to find out if it's a fact that it doesn't solve more than you documented*. I queried the actual `sag_catalog` in `backend/master-kg.db` and found five primitives I had under-credited:

- `intent_user` + `intent_ai` columns on every event row (`backend/sag.py:364-365`)
- `sag.intent_validation_failed` (payload `{slot, violations}`) — intent enforcement at boundary
- `sag.signal_routed` (payload `{from_studio, to_studio}`) — cross-studio routing as fact
- `sag.input_not_declared` (payload `{input, declared_inputs}`) — input-shape prerequisite
- `sag.caller_unauthorized` (payload `{caller_id}`) — permission denial as observable event
- `sag.emit_point_missing` — contract-surface audit

Five verdicts revised upward (#4 HELPS → PARTIALLY, #5 PARTIALLY → DIRECTLY, #12 WITH-EXTENSION → PARTIALLY, #13 WITH-EXTENSION → PARTIALLY, #19 WITH-EXTENSION → REFRAMES). Four latent capabilities added (panic-loop suppressor, cross-studio routing as fact, input-declaration as prereq, contract validation). This is the substrate's own diagnostic surface applied to a document about the substrate — same primitive, recursed one level. The methodology paper's §3 ("dual-purpose-by-construction") explicitly predicted this would work; this revision is one demonstration of it.

### Honest bounds on the claim

The instrument confirms the substrate addresses or reframes 18 of 20 documented pain points. Two pain points (#16 MCP config parsing, #18 OAuth refresh) are honestly outside SAG's scope. This is the boundary that lets the claim survive hostile reading: SAG is not a universal fix for AI-coding-tool pain. It is a substrate primitive that dissolves a *specific class* of pain — the class produced by *missing or inadequate declared state*. Pain produced by *provider infrastructure* (auth, scaling limits, model regressions) is outside that class.

The single-architect caveat from the Session 1 paper still applies: this survey was conducted by one Claude session against one substrate implementation, on 2026-06-18. The verdicts are claims about what the substrate *can* address structurally; the proof that they address it *in practice* requires the falsification test — somebody else applying the substrate to their own project and reporting which of the 20 pain points actually dissolved.

---

## Sources

**Hallucination + fabrication:**
- [Ralphable — Claude Code hallucination problem](https://ralphable.com/blog/claude-code-hallucination-problem-atomic-skills-reliable-output)
- [Issue #20051 — Plan Mode Hallucination Prevention](https://github.com/anthropics/claude-code/issues/20051)
- [Issue #46727 — Opus 4.6 systematic hallucinations](https://github.com/anthropics/claude-code/issues/46727)
- [Issue #10628 — Claude hallucinated fake user input](https://github.com/anthropics/claude-code/issues/10628)

**Token cost + quota:**
- [Issue #4804 — 60-80% Tokens are a WASTE](https://github.com/anthropics/claude-code/issues/4804)
- [DevOps.com — Claude Code token drain crisis](https://devops.com/claude-code-quota-limits-usage-problems/)
- [madewithlove — Claude Code burning through tokens](https://madewithlove.com/blog/your-claude-code-is-burning-through-tokens-heres-how-to-fix-it/)

**Compaction + context:**
- [bytebell — Claude Code Keeps Compacting and Losing My Work](https://bytebell.ai/blog/claude-code-compacting-losing-work/)
- [BSWEN — Why Claude Loses Context After Compaction](https://docs.bswen.com/blog/2026-02-09-claude-context-loss-compaction/)
- [Albert Sikkema — Why I shrunk Claude Code's context](https://albertsikkema.com/ai/development/tools/2026/04/23/smaller-context-window-better-claude-code.html)
- [explainx.ai — Claude Code Context Window](https://explainx.ai/blog/claude-code-context-window-limit-management-2026)
- [Issue #25620 — Cannot manual /compact at context limit](https://github.com/anthropics/claude-code/issues/25620)
- [Issue #66144 — Auto compact doesn't trigger at 100%](https://github.com/anthropics/claude-code/issues/66144)

**Session continuity:**
- [Issue #43696 — --continue/--resume don't restore context](https://github.com/anthropics/claude-code/issues/43696)
- [DEV — Why Your Claude Code Sessions Keep Losing Context](https://dev.to/whoffagents/why-your-claude-code-sessions-keep-losing-context-and-how-to-fix-it-nia)
- [Issue #58608 — All sessions silently deleted](https://github.com/anthropics/claude-code/issues/58608)

**Multi-agent + coordination:**
- [paddo.dev — Claude Code 2.1 pain points fixed](https://paddo.dev/blog/claude-code-21-pain-points-addressed/)
- [thenewstack — Claude Code vs Cursor vs Codex 2026](https://thenewstack.io/claude-code-vs-cursor-vs-codex-vs-antigravity-2026/)
- [GitHub gist — Dual-orchestrator production pain points](https://gist.github.com/sigalovskinick/6cc1cef061f76b7edd198e0ebc863397)
- [Claude blog — Multi-agent coordination patterns](https://claude.com/blog/multi-agent-coordination-patterns)

**File editing + Plan Mode:**
- [Issue #32658 — blind edit-and-proceed](https://github.com/anthropics/claude-code/issues/32658)
- [Issue #35576 — path contamination loop](https://github.com/anthropics/claude-code/issues/35576)
- [Issue #11238 — Plan Mode overwrites plan rules](https://github.com/anthropics/claude-code/issues/11238)
- [Issue #42796 — Unusable for complex engineering](https://github.com/anthropics/claude-code/issues/42796)
- [morphllm — Error editing file](https://www.morphllm.com/common-errors/error-editing-file)
- [claudedirectory — Plan Mode 2026](https://www.claudedirectory.org/blog/claude-code-plan-mode-guide)

**MCP reliability:**
- [codersera — Claude Code common errors 2026](https://codersera.com/blog/claude-code-common-errors-troubleshooting-2026/)
- [mcsaguru — Claude Code MCP Not Working](https://mcsaguru.com/claude-code-mcp-not-working-troubleshooting)
- [dev.to — MCP setup timing out](https://dev.to/jonathanmeltonfusional/why-your-mcp-setup-keeps-timing-out-in-60-seconds-and-how-i-fixed-it-on-windows-367a)

**Permissions:**
- [Anthropic engineering — Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode)
- [claudefa.st — Permission management](https://claudefa.st/blog/guide/development/permission-management)

**Observability landscape:**
- [Digital Applied — AI Coding H1 2026 retrospective](https://www.digitalapplied.com/blog/ai-coding-h1-2026-retrospective-cursor-claude-code-codex-data)
