# SAG Implementation Cycle — Completion Report
**Date:** 2026-06-06
**Branch:** `sag-implementation` (git worktree at `~/kg-factory-sag/`)
**Plan reference:** `~/.claude/plans/jiggly-splashing-cupcake.md` (11 stages + 3 checkpoints)
**Span:** 2026-06-05 (start) → 2026-06-06 (close).
**Outcome:** Plan fully executed. All 11 stages shipped. All 3 observable checkpoints dogfooded. Two unplanned stages (10a+ proto-10b additions, 10b fix) landed mid-cycle.

---

## 1. Headline

The KG Factory backend now exposes a complete **SessionAwarenessGateway** surface: versioned event envelopes, agent authentication, Context Visibility Profiles, audit logging, user-gated mutation review, provider-neutral chat aliases, agent UI directives with tiered trust + token-bucket rate limiting, and a runtime config panel for tuning everything live without restart. The frontend renders all of this — directives drive the canvas + tabs + selection + panels, proposals queue in a floating dock, and a new Claude Controls sheet provides per-tier auto/approve/block toggles, audit browse, and agent roster.

**The intelligence-neutral thesis surfaced in Checkpoint B was validated in production:** an 8-step bash-only AI-less worker successfully orchestrated the user's browser through SAG, indistinguishable to the system from an LLM-driven agent.

---

## 2. What Shipped

### 2.1 Stages 0–9 (Stages 0–2 + 3–9 per plan)

| Stage | Description | Commit |
|---|---|---|
| 0 | Pytest scaffold | baseline |
| 1 | Schema migrations + bootstrap agent | baseline |
| 2 | Unread/read endpoints + active_db capture | baseline |
| 3 | Auth dependency + admin CLI | baseline |
| 4 | Event envelope at broadcast seam (dual-emit) | baseline |
| 5 | Frontend consumes envelope | baseline |
| 6 | Context Visibility Profiles | baseline |
| 7 | Provider-neutral aliases (`/api/chat/agent` + `agent_response`) | baseline |
| 8 | Command approval flow + audit log | `ae9208d` |
| 9 | Proposal Review UI + legacy bare-dict emission cleanup | `240349d` |

### 2.2 Stage 10 — Agent UI Directives (3 commits)

Designed via 3-batch AskUserQuestion loop before any code landed. Locked the trust model (tiered by directive class), the safety envelope (pause button + profile gate as defense in depth), the rate model (token bucket), the visual cue rules (auto-navigate-then-act + flash + driving badge), and the runtime-tuning surface (Claude Controls panel) before writing implementation.

| Substage | Description | Commit |
|---|---|---|
| 10a | Backend POST `/api/agent/ui` + dispatcher hook + pause button + Claude-driving badge + flash CSS. 13 directives across 4 tiers. | `6d3aeca` |
| 10a+ | `scroll_page` directive (15th) + tier-policy override hook + `ai-less-worker-demo.sh` template | `807b026` |
| 10b | Claude Controls panel + `sag_runtime_config` table + `/api/snapshot` + tier-4 approval flow + 401 fix on `fetchPendingCommands` | `c387c8e` |
| 10b fix | In-panel paste-key fallback (mobile UX) | `2e77d08` |

**Directives shipped: 14** (`scroll_to_node`, `fit_view`, `center_on_selection`, `scroll_page`, `select_nodes`, `add_to_selection`, `clear_selection`, `open_panel`, `close_panel`, `open_command_sheet`, `close_command_sheet`, `open_review_dock`, `switch_task_tab`, `switch_view_mode`).

**Persistent runtime config**: tier overrides + bucket knobs land in `sag_runtime_config` and rehydrate on startup. The configuration the user tunes from the UI survives backend restarts — proven during dogfood when the view_shift→auto override I made before the morning crash survived the restart with no manual reapplication needed.

### 2.3 Stage 11 — Integration test sweep

| Description | Commit |
|---|---|
| `test_collaboration_manager.py` — 29 direct unit tests on data-layer contracts. Bypasses HTTP/TestClient. Covers crypto primitives, agent registry, message filtering, command lifecycle, audit log, runtime config, token bucket, pause toggle. | `aac0de7` |
| `test_backend.sh` updated to invoke pytest as primary gate before the legacy curl smoke tests. | `aac0de7` |

### 2.4 Checkpoints A / B / C (observable dogfood)

| Checkpoint | After Stage | Findings |
|---|---|---|
| A | 3 (auth) | User observation: "this is the doorway to runtime frontend for claude-code" → became §2 of `future-SAG-deepdive.md`. Reframed SAG from feature to runtime layer. |
| B | 6 (profiles) | User observation: "ai-less simple agents could be something we should add" → became §2.4 (intelligence-neutrality), §4.6 expansion, Q9/Q10. Validated the pattern is repeatable. |
| C | 10b (directives) | **§2.4 thesis was proven concretely**: the AI-less worker bash script orchestrated the user's browser identically to an LLM-driven agent. The audit log captured the run; SAG could not tell the difference. Also surfaced UX gap: WS race conditions on page load lose early envelopes (chat polls REST, directives don't — by design, but the impact wasn't anticipated). |

---

## 3. Test + Quality Bar

| Gate | Final state |
|---|---|
| Backend pytest | **139 / 139 passing** across 12 test files |
| Frontend `tsc --noEmit` | clean |
| Frontend `npm run build` | clean (445 KB JS gzipped to 141 KB; 38 KB CSS to 8 KB) |
| Manual smoke (browser dogfood) | Checkpoint A, B, C all passed |
| Integration test runner | `test_backend.sh` now runs pytest before curl tests |

Test file inventory:

| File | Tests | Scope |
|---|---|---|
| `test_smoke.py` | 2 | Health |
| `test_migrations.py` | 7 | Schema migration idempotency + bootstrap |
| `test_messages_unread.py` | 4 | Unread/read message endpoints |
| `test_context_active_db.py` | 3 | Stage 2 context fields |
| `test_auth.py` | 17 | X-Agent-Key dependency + admin gate |
| `test_envelope.py` | 11 | Stage 4 envelope sequencing + broadcast |
| `test_profiles.py` | 17 | Stage 6 profile filtering + command intersection |
| `test_chat_agent.py` | 6 | Stage 7 provider-neutral chat |
| `test_command_approval.py` | 15 | Stage 8 review flow + audit |
| `test_ui_directives.py` | 18 | Stage 10a/a+ directive surface |
| `test_runtime_config.py` | 10 | Stage 10b persistence + snapshot + approve-tier |
| `test_collaboration_manager.py` | 29 | Stage 11 direct unit tests |

---

## 4. What Didn't Ship (Deferred to 10c / Post-SAG)

| Item | Original tier | Status |
|---|---|---|
| Command allowlist UI (toggle which command types are permitted from panel) | 10b nice-to-have | **Deferred to 10c** |
| Agent management UI (register/revoke from panel) | 10b nice-to-have | **Deferred to 10c** |
| Profile clone/edit/save UI | 10b stretch | **Deferred — post-SAG** |
| Per-directive override (drill into a tier and allow/deny single directives) | 10b stretch | **Deferred — post-SAG** |
| Audit log to JSONL archive (phone storage concern) | Surfaced during 10b design Q&A | **Deferred — backend hook tagged for post-SAG** |
| MCP server wrapper | Phase B in deepdive | **Post-SAG (this is the natural next big project)** |
| Session replay UI | Phase D in deepdive | **Post-SAG** |

All deferrals are intentional. The backend persistence layer + tier override hook landed *now* in 10b, so the missing UI is the only gap — which means each can ship later as ~30 LOC additions without further architectural work.

---

## 5. Deviations From Plan

The plan was 11 stages. Reality shipped **13 git commits** (11 + 2 mid-cycle insertions):

1. **Stage 10 split into 10a + 10a+ + 10b + 10b fix.** The directive surface was too large for one commit. Splitting along the design-lock boundary (10a was the design-locked MVP, 10b was the runtime-config panel) kept each commit observable and rollback-safe.
2. **`ai-less-worker-demo.sh` added as a persisted artifact.** Originally planned as ephemeral curl, but the user wanted it as a re-runnable template for future cron workers — and the file lives in the repo as a standing smoke test.
3. **Mobile UX bug surfaced and fixed in-cycle.** The right-anchored Claude Controls sheet covered the header input on phone. Fixed with an in-panel paste-key fallback. This is the third time an observable checkpoint caught a real-deployment UX issue before lock-in.

No stages were skipped or shortcut. The deferred 10c items were always nice-to-haves; nothing on the plan's "minimum bar to ship" list was missed.

---

## 6. Patterns Proven

### 6.1 Observable Checkpoints (3x validation)

The pattern was lifted from instinct to durable working norm after Checkpoint B. Checkpoint C confirmed: the highest-leverage observation in each checkpoint was *unprompted by my plan* and *initially hedged by the user*. C surfaced two: the WS race-on-load issue (UX-critical bug discovered during dogfood, not during testing) and the validation that AI-less agents could drive the system identically to me.

**The pattern is now memorialized in:**
- Repo doc: `OBSERVABLE-CHECKPOINTS.md`
- Persistent memory: `feedback_observable_checkpoints.md`

### 6.2 Design-Lock via Q&A Loop Before Implementation

New pattern emerged in Stage 10. The directive surface was complex enough (14 directives × 4 tiers × pause-vs-profile-vs-rate safety axes × runtime tunability) that a 3-batch `AskUserQuestion` loop was used to lock the design BEFORE any code was written. The user explicitly named this: *"this will need wiggle room, we will need to make it air tight, and extra safe... askuserquestion loop in order to lock it in"*.

Three batches asked 9 questions total. The answers shaped not just the implementation but also the deferral decisions (Tier 4 blocked-by-default in 10a so 10b's UI could unlock it later — this came from the safety-axis answer).

This is now a new memory entry (`feedback_design_lock_loop.md`).

### 6.3 Schema-Extension Hygiene

Bug caught during Stage 10b: I added a `kind` column to `collaboration_commands` and updated `get_pending_commands` (the list path) but forgot `get_pending_command` (the single-row path). The approve handler routes off `kind`, so the bug only showed up in the approval-flow test. Single test failure, easy fix — but the lesson is durable: **when you add a column, every SELECT that materializes the row to a dict needs updating, not just the most obvious one.** Worth a `_row_to_command_dict()` helper in a future refactor.

### 6.4 Persistence Tier Selection

10b accidentally produced a clean teaching example of "matching persistence to lifetime":

| Data | Persistence | Why |
|---|---|---|
| Bootstrap key | Single plaintext file (gitignored) | Written once, never rotated under normal use |
| Tier overrides + bucket knobs | SQLite k/v table | Set frequently from UI, read on startup |
| Pause state + current bucket tokens | Pure in-memory | Resets on restart by design (safer default) |
| Event envelopes + audit log | SQLite append-only with indexes | Replay foundation; loss is unacceptable |
| Active profile, selection, view state | Materialized "latest" row + envelope log | Current state needs fast read, history needs replay |

Each chosen with intent. None reused the wrong tier.

### 6.5 The `kind` Column as Smallest Polymorphism

`collaboration_commands` now holds both Stage 8 mutation proposals AND Stage 10b directive proposals via one TEXT column with `DEFAULT 'command'`. Both share the same approve/reject endpoints; the dispatcher branches once on `kind` inside the approve handler. ~5x less code than parallel tables would have been, and the discrimination is visible at every query site.

---

## 7. Open Questions for Next Cycle

These surfaced during this cycle but aren't blockers:

1. **WS race-on-load semantics.** Currently early envelopes can be missed if the WS hasn't connected when the broadcast fires. Chat survives because of REST polling; directives don't. Solution candidates: (a) buffer envelopes server-side until the WS has caught up to last-known sequence (would extend the existing `GET /api/events?since_sequence=N` mechanism), (b) have the dispatcher hook fetch missed events on WS reconnect, (c) accept it as "agent dispatches into the void are audit-logged for forensic purposes" and tell agents to expect occasional drops.
2. **Audit log retention.** Currently writes forever. User flagged phone-storage concern. Sketched solution: a `/api/audit/archive` admin endpoint that writes pre-N rows to JSONL and deletes from DB. ~30 LOC.
3. **`/api/positions` 500 errors** surfaced in browser console (unrelated to SAG — pre-existing layout-persistence bug). File for a separate investigation.
4. **React Flow `nodeTypes` recreation warning** (also pre-existing, cosmetic perf concern).
5. **MCP server wrapper for SAG** — the natural next big project. Would let any MCP-aware client (Claude Code, Cursor, Codex) consume SAG capabilities as tools without bespoke integration.

---

## 8. Personnel + Process Notes

- **Implementer:** Claude Sonnet 4.6 (then Opus 4.7 from the final session segment)
- **Reviewer / dogfooder / vision-holder:** the user
- **Working pattern:** observable checkpoints between behaviorally-disruptive stages, with hedged-insight extraction at each
- **Hosting reality:** backend on Termux/Android phone. Two crashes occurred during the cycle, both Android OS process kills (no Python exception). Mitigations: `termux-wake-lock`, `setsid nohup`. Phone-as-host limits the cycle's pace but the SAG architecture itself is host-agnostic.

---

## 9. Recommendation for Brainstorming Session

The user has signaled a eureka they've been sitting on. Three things to bring into that conversation, fresh:

1. **The intelligence-neutral thesis is no longer hypothetical.** The AI-less worker bash script ran end-to-end. The supervisor-pattern dream (cheap workers + occasional LLM judgment) is feasible *today*, with what shipped. `/api/snapshot` is the load-bearing surface; everything else is application-layer composition.
2. **SAG-MCP is the natural next big project.** This cycle built the surface that MCP would expose. Wrapping the existing routes as MCP tools is mostly mechanical now.
3. **The `runtime config` pattern (tier overrides + bucket knobs + Claude Controls panel) is generalizable to any user-facing safety knob.** Same pattern would work for "which files Claude can read," "how many API calls per hour Claude is budgeted," etc. The data structure (`sag_runtime_config` k/v) is trivially extensible.

Whatever the eureka turns out to be, these three should be reachable from it.

---

**Plan execution complete. Cycle closed.**
