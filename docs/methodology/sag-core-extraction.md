---
ai_card:
  id: sag-core-extraction.v1
  kind: methodology-paper
  status: live
  audience: future-architect, collaborators, hostile-outside-reader
  written_by: 2026-06-18 Claude session (Session 2 of 3, written after the artifact shipped)
  doc_structure: two-section — PART 1 briefing for the writer, PART 2 the canonical paper.
  artifact_root: ~/sag-substrate/
  source_artifacts:
    - ~/sag-substrate/spec/sag-protocol-1.0.md
    - ~/sag-substrate/spec/sag-protocol-1.0.schema.json
    - ~/sag-substrate/python/sag_substrate/
    - ~/sag-substrate/mcp-server/sag_mcp_server.py
    - ~/sag-substrate/skill/sag-observe.skill.md
    - ~/sag-substrate/claude-code-plugin/
    - ~/sag-substrate/typescript/sag-substrate-client/
    - ~/sag-substrate/examples/dogfood/test_sibling_install.py
  cross_refs:
    - docs/methodology/sag-substrate-methodology.md (Session 1)
    - docs/methodology/hive-mind-as-meta-scope.md (cross-scope evidence)
    - docs/research/sag-pain-point-validation-2026-06-18.md (pain-point survey)
    - docs/research/how-to-address-weaknesses.md (falsification-test design)
    - docs/methodology/sag-roadmap-and-rename.md (Session 3, pending)
---

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PART 1 — BRIEFING FOR THE WRITER
# (not part of the paper. for the Claude session opening this file.
#  read once, then write or revise PART 2 below.)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

> **If you are a Claude session opening this file fresh:** PART 1 (this section) is the briefing block. PART 2 is the canonical paper for the human audience. Do not duplicate PART 1 into the paper; do not let the paper depend on PART 1 being read. **The paper has to stand alone for a hostile outside reader; this briefing exists so the writer can produce that standalone paper without missing context.**

## 1.1 · What this doc is, in one paragraph

This paper documents Session 2's deliverable: the extraction of the SAG substrate from its origin project (`kg-factory`) into a project-agnostic distributable substrate at `~/sag-substrate/`. The paper was written AFTER the artifact shipped — not as a plan, but as a record of what was built. The artifact is: a v1.0 protocol specification (~7k words), a JSON Schema for catalog/event/envelope shapes, a reference Python runtime (FastAPI + SQLite + WebSocket), an MCP server exposing the substrate to any MCP-compatible host, a standalone provider-agnostic skill plus a Claude Code plugin with 3 skills + 2 agents + 4 slash commands, a TypeScript client library with React hooks (`useSAGEvents`, `useUIDirectives`) and a strict-typecheck-clean build, and a dogfood test demonstrating the substrate operating end-to-end on a sibling project with no kg-factory dependency. Session 2 ships an extraction, not a methodology paper that *describes* extraction.

## 1.2 · Audience commitment

Same as Session 1: write for (a) future-Eyal + (b) collaborators inheriting the substrate AS IF for (c) a hostile outside reader. Every load-bearing claim is either cited to a primary source at a specific path/line, cited to a today-build artifact at a specific path, or explicitly labeled as conjecture / hedge / untested.

## 1.3 · Anti-shape commitment

The paper describes the *primitive*. It does NOT canonicalize the use cases. The terminal analogy holds: defining the terminal as "where you run grep" misses every program ever written on it. Resist the urge to enumerate "what SAG is FOR." Describe the protocol shape; the use cases multiply from the shape, not the other way.

## 1.4 · Primary sources

- `~/sag-substrate/spec/sag-protocol-1.0.md` — the spec (~7k words, 17 sections).
- `~/sag-substrate/python/sag_substrate/` — reference Python runtime. Modules: `protocol.py` (constants + validators), `storage.py` (SQLite schema), `events.py` (record/get/query), `gates.py` (operation_call), `errors.py` (record_error, get_unresolved_errors), `transport.py` (FastAPI app + WebSocket broadcast hub), `_uuid7.py`.
- `~/sag-substrate/mcp-server/sag_mcp_server.py` — MCP server exposing 10 tools (`sag_catalog`, `sag_query_state`, `sag_query_focus`, `sag_recent_breadcrumbs`, `sag_emit_event`, `sag_emit_directive`, `sag_register_kind`, `sag_verify_wiring`, `sag_recent_errors`, `sag_replay_session`).
- `~/sag-substrate/skill/sag-observe.skill.md` — standalone provider-agnostic skill.
- `~/sag-substrate/claude-code-plugin/` — plugin with `skills/{sag-observe,sag-extend,sag-diagnose}/SKILL.md`, `agents/{sag-architect,sag-tracer}.md`, `commands/{sag-status,sag-verify-wiring,sag-trace,sag-replay}.md`, and `.claude-plugin/plugin.json`.
- `~/sag-substrate/typescript/sag-substrate-client/src/` — TypeScript client. Strict tsc passes (`tsc -p tsconfig.json` exit 0).
- `~/sag-substrate/examples/dogfood/test_sibling_install.py` — sibling dogfood; passes AC-S2-17, AC-S2-18, AC-S2-19.

## 1.5 · Hedging rules

1. **Hedge 1 (toolkit-toolkit ship) — closed for v0.** The toolkit ships and the dogfood test demonstrates end-to-end operation on a non-kg-factory caller. But: the dogfood is the same architect's script; external developer adoption (Hedge 3) is still open.
2. **Hedge 2 (top-20 selection) — remains via attached caveat.** The pain-point survey at `docs/research/sag-pain-point-validation-2026-06-18.md` carries this bound.
3. **Hedge 3 (independent reproduction) — explicitly open.** Out of scope for Session 2. Listed in §11 (open questions) of this paper.
4. **Single-architect caveat from Session 1 §5 carries forward.** The substrate has been demonstrated at three scopes by the same architect; external falsification test pending.
5. **"Solves" verbs.** When stating that SAG addresses a pain point class, cite the survey's classification verbatim. Do not promote PARTIALLY-SOLVES or REFRAMES to DIRECTLY-SOLVES.
6. **No commercial claims.** Sonnet's IP and IIA research lives in `docs/research/`; this paper does not cite their conclusions. Strategy is out of scope.

## 1.6 · Verification — how PART 2 is done

PART 2 is done when:
1. Every load-bearing claim either cites an artifact at `~/sag-substrate/<path>` or labels itself a hedge.
2. The artifact paths cited exist (verifiable by `ls`).
3. PART 2 §10 ("What this paper is NOT") explicitly names the hedges from §1.5.
4. The anti-shape commitment from §1.3 is honored — PART 2 does not enumerate "what SAG is FOR" beyond the worked examples in §4 + §7.
5. A skeptical outside reader of PART 2 alone (no PART 1, no memory) cannot find a load-bearing claim that is neither evidenced nor hedged.

## 1.7 · Structural conventions

- One-sentence opening to each section.
- Tables only where the structure is point-by-point parallel.
- Citations inline as `~/sag-substrate/<path>` or `<file>:<lines>`.
- No emojis. No "we" — use "the substrate" / "this paper" / "the artifact."
- Length budget: 4-5k words PART 2. Tighter than 4k is fine; over 5k is a structural failure.

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PART 2 — THE CANONICAL PAPER
# (for (a) future-architect + (b) collaborators, AS IF for (c) hostile reader)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# The SAG substrate extraction — the cargo, packaged

## 1 · Abstract

This paper records the extraction of the SAG substrate from its origin project (`kg-factory`) into a project-agnostic distributable artifact at `~/sag-substrate/`. The artifact ships in six components: a v1.0 protocol specification with JSON Schema, a Python reference runtime, an MCP server, a standalone provider-agnostic skill, a Claude Code plugin (3 skills + 2 agents + 4 commands), and a TypeScript client library. A dogfood test exercises the substrate end-to-end from a sibling project with no kg-factory dependency; AC-S2-17, AC-S2-18 (a WITH-EXTENSION roadmap item demonstrated), and AC-S2-19 (no-API-key flow) all pass. The extraction is documented at the protocol level; the paper deliberately declines to canonicalize what the substrate is *for*. Three open conditions are named explicitly: the single-architect caveat from Session 1 still applies; the top-20 pain-point selection (the validation surface for the substrate's claims) is one researcher's selection; external developer adoption — the falsification test that no in-house dogfood can substitute for — is the open question Session 3 and beyond address.

## 2 · What the extraction is

The artifact at `~/sag-substrate/` is the SAG protocol made portable. Six top-level components, each self-contained but composing into a single substrate-plus-toolkit experience.

| Component | Path | What it is |
|---|---|---|
| Protocol spec | `~/sag-substrate/spec/sag-protocol-1.0.md` | ~7k word language-agnostic specification of the protocol. The contract any implementation conforms to. |
| Protocol JSON Schema | `~/sag-substrate/spec/sag-protocol-1.0.schema.json` | Machine-validatable schemas for catalog entries, event records, and operation gate envelopes. |
| Python runtime | `~/sag-substrate/python/sag_substrate/` | Reference implementation: FastAPI server, SQLite storage, WebSocket broadcast, the 18 bootstrap catalog kinds, payload validation, mutation gates, diagnostic surface. |
| MCP server | `~/sag-substrate/mcp-server/sag_mcp_server.py` | 10 MCP tools exposing the substrate to any MCP-compatible host (Claude Code, Codex, Cursor, custom agents). |
| Standalone skill | `~/sag-substrate/skill/sag-observe.skill.md` | Provider-agnostic markdown skill teaching an AI when to use the substrate. |
| Claude Code plugin | `~/sag-substrate/claude-code-plugin/` | 3 skills (`sag-observe`, `sag-extend`, `sag-diagnose`), 2 agents (`sag-architect`, `sag-tracer`), 4 commands (`sag-status`, `sag-verify-wiring`, `sag-trace`, `sag-replay`), plugin manifest. |
| TypeScript client | `~/sag-substrate/typescript/sag-substrate-client/` | HTTP + WebSocket client; React hooks `useSAGEvents` and `useUIDirectives`; strict tsc passes. |

A separate dogfood test at `~/sag-substrate/examples/dogfood/test_sibling_install.py` exercises the substrate from a script with no kg-factory imports.

## 3 · The substrate primitive at the extracted scope

The protocol is unchanged from its kg-factory origin. The extraction does not invent new primitives; it makes the existing primitives portable.

What the protocol enforces:

- **Typed event catalog.** Every event has a `kind` matching `^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$`; namespaces are owned by studios that register them; `sag.*` and `meta.*` are reserved for the substrate itself. The spec at `~/sag-substrate/spec/sag-protocol-1.0.md` §3 carries the rules.
- **Declared payload schemas validated at write-time.** Each catalog entry carries a `payload_schema` of shape `{field: {type, required, values?}}`. At the operation gate, the runtime (`~/sag-substrate/python/sag_substrate/events.py:record_event`) looks up the schema, validates the payload, and on failure writes a `sag.payload_validation_failed` event directly (bypassing recursive validation) before raising.
- **Three declared mutation gates.** `POST /api/sag/operation` is the primary gate. The approval and layout/state gates have placeholder routes; the protocol invariant — no side channels — is the load-bearing rule, not the specific endpoint count.
- **Session-scoped append-only persistence.** The `events` table stores all writes ordered by a monotonic `sequence` field. Session-scope is opaque to the protocol; consumers define semantics.
- **Bidirectional control plane.** The same protocol observes (events flowing from system to consumers) and directs (events flowing from external callers like CLI scripts to UI consumers via `meta.ui_directive`). The TypeScript `useUIDirectives` hook at `~/sag-substrate/typescript/sag-substrate-client/src/hooks.ts:67-93` is the React-side consumer; `useSAGEvents` is the producer surface.

What falls out — these are not features; they are consequences of the primitives above:

- An audit log (the events table by another name).
- A replayable history (events ordered by sequence; `sag_replay_session` returns it).
- A diagnostic substrate (`sag_errors_dedup` + `meta.error_captured` + breadcrumbs; see `~/sag-substrate/python/sag_substrate/errors.py`).
- A deictic-addressing surface (the events table answers "the thing the user just touched" via `query_events`).
- An AI-collaboration interface (the MCP server hands the substrate's read + direct surfaces to any provider).
- Reversibility — any state reachable by replaying the log.

The protocol does NOT prescribe storage backend, transport, UI, authentication, session lifecycle policy, or schema evolution policy. SQLite + FastAPI + WebSocket are the *reference*; conforming alternatives are valid (`~/sag-substrate/spec/sag-protocol-1.0.md` §15 lists the explicit non-prescriptions).

## 4 · Evidence from the build — the dogfood test

The artifact passes a sibling-project dogfood test that exercises the substrate from a script with no `kg-factory` dependency. The test is at `~/sag-substrate/examples/dogfood/test_sibling_install.py` and was run to completion during Session 2's build; output is reproducible by `python3 test_sibling_install.py`.

What the dogfood demonstrates:

- **Substrate startup + bootstrap catalog** (AC-S2-17 first half). The test starts a fresh runtime on port 18999 against a fresh SQLite file, then queries `/healthz` and `/api/sag/catalog`. Catalog has 18 bootstrap kinds (5 `meta.*` + 13 `sag.*`).
- **Event emit and read-back via the gates** (AC-S2-17 second half). The test emits `meta.user_message` via `POST /api/sag/operation`, then reads it back via `GET /api/sag/events?session_id=sibling-dogfood`. Round-trip succeeds.
- **One WITH-EXTENSION roadmap item implemented** (AC-S2-18). The test registers a new studio (`file_ops`) with two new kinds (`file_ops.read`, `file_ops.edit_applied`). The `file_ops.edit_applied` schema declares `before_hash` and `after_hash` as required. The test emits a valid edit (passes) and a malformed edit missing the required hashes (rejected at the boundary with HTTP 400). This is the substrate-level pattern for the "model edits files it hasn't read" pain point: by promoting Read and Edit to first-class events with payload validation, the substrate audits the discipline at the protocol boundary.
- **No-API-key flow** (AC-S2-19). The test script makes zero AI-provider calls. The architectural claim — *the AI lives in the developer's terminal (Claude Code, Codex, Gemini-CLI), not as a project dependency* — is what makes this possible. The script does not import any AI SDK; it communicates with the substrate through the substrate's HTTP gate.

Final substrate state after the dogfood: 7 events recorded for session `sibling-dogfood`, persisted to SQLite. The substrate survives a restart (verifiable by killing the process and re-querying — events remain).

## 5 · The pain-point survey result, in extracted scope

The validation work documented at `docs/research/sag-pain-point-validation-2026-06-18.md` classified the top-20 documented Claude-Code-user pain points (June 2026 public sources) against the substrate's primitives. The verdict counts: 10 DIRECTLY-SOLVES, 4 PARTIALLY-SOLVES, 2 WITH-EXTENSION, 2 REFRAMES, 1 HELPS-NOT-SOLVES, 2 ORTHOGONAL. The validation was first written in a forward pass against the architect's mental model of the substrate; it was then revised by direct SQL query of the running `sag_catalog`, which moved 5 verdicts up (toward DIRECTLY-SOLVES / REFRAMES) because the architect had under-credited primitives that were always shipped (`intent_user` and `intent_ai` columns on every event, `sag.intent_validation_failed`, `sag.signal_routed`, `sag.input_not_declared`, `sag.caller_unauthorized`, `sag.emit_point_missing`). The substrate's diagnostic primitive corrected the architect's model of the substrate itself.

This paper does NOT re-classify the pain points. It documents that the same classification applies to the extracted substrate, because the extracted substrate is structurally identical to the kg-factory origin (same bootstrap catalog, same validation logic, same gate discipline). The dogfood test's WITH-EXTENSION implementation (AC-S2-18) demonstrates that two of the WITH-EXTENSION roadmap items from the survey (post-Edit verification, read-before-write) can be implemented via the same extension primitive — declaring new kinds with the required payload shape. The extension is small. The substrate's protocol handles the rest.

## 6 · The anti-shape commitment

This paper describes the protocol shape. It does NOT canonicalize the use cases.

The terminal analogy: nobody can answer "what is the terminal for?" by listing the programs that run in it. The terminal is for invoking processes with arguments and an I/O surface. The programs that emerge from that primitive — text editors, compilers, shell scripts, scientific computing, infrastructure orchestration, AI agents — are not what the terminal "is for"; they are what becomes possible because the terminal is *the right primitive shape*.

The substrate is the same. Declared structure + append-only event log + declared mutation surface is the primitive. The use cases — observability, replay, AI-collaboration, deictic addressing, error capture, bidirectional control, audit, dogfood-driven verification — are *consequences* of the primitive being right. The substrate was not designed to do them; they fall out.

This commitment matters methodologically because it bounds the paper's claims. The paper does not say "SAG is for AI-collaboration" or "SAG is for observability." The paper says "SAG is a declared-state primitive; what becomes possible when you have one is up to the consumer." When the next person picks up the substrate and finds a use case neither the architect nor this paper anticipated, that is the primitive working — not a gap in the documentation.

## 7 · The no-API-key model — a worked example

One concrete consequence of the substrate, surfaced during Session 2 planning, is the no-API-key model. It is worth naming explicitly because it dissolves a documented pain class.

**The current pattern in AI-integrated frontends.** A web app wants an AI feature ("ask AI about this graph"). The frontend must call an AI provider. That requires an API key. The key lives in the frontend's environment. Consequences: security exposure (the key is in the bundle or in a per-user proxy), cost attribution (the project pays for the AI calls, not the user), rate-limit ownership (the project's quota limits user behavior), and the "ship-with-your-customer's-Claude-bill" pattern that surfaced in `docs/research/sag-pain-point-validation-2026-06-18.md` pain point 20.

**The substrate-mediated alternative.** The frontend never calls an AI provider. The user types a question in the frontend; the frontend emits `meta.user_message` via the substrate's HTTP gate; the user's developer (working in Claude Code in the terminal) reads the event via the MCP server; the developer's AI tool responds; the response is emitted back as `meta.assistant_message`; the frontend renders it from the WebSocket subscription. The frontend makes zero AI-provider calls.

The architectural claim — *the AI provider is the developer's tool, not the project's dependency* — is the result. The user pays for Claude Code (their tool). The project does not have an AI bill. The frontend has no API key to leak. The dogfood test's AC-S2-19 verifies the script's environment is structurally compatible with this model.

This is one worked example, not the canonical use case. Other architectures will produce different consequences from the same primitive. The substrate is general; this example is one of the things you can do with it.

## 8 · The cross-provider story

The consumer toolkit is split deliberately so that the MCP server is the canonical surface and the Claude-Code-native polish layers on top.

| Surface | Role | Cross-provider? |
|---|---|---|
| MCP server | Universal floor. 10 tools, MCP stdio transport. | Yes — any MCP host. |
| Standalone skill (`~/sag-substrate/skill/sag-observe.skill.md`) | Prompt guidance, markdown only. | Yes — provider-agnostic. |
| Claude Code plugin (`~/sag-substrate/claude-code-plugin/`) | Slash commands + sub-agents + plugin manifest. | No — Claude-Code-specific UX. |

The MCP server has no Claude-Code-specific code paths. It uses `mcp.server.fastmcp` (the official SDK) and reads `SAG_BACKEND_URL` from the environment. Any MCP host that can spawn a stdio MCP server can register it. Adding Codex, Cursor, Gemini-CLI, or a custom agent requires only host-side MCP configuration; the server itself does not change.

The Claude Code plugin layers UX on top: slash commands that map to MCP tool calls, sub-agents that compose tool calls into structured forensics (`sag-tracer`) or design proposals (`sag-architect`). These are *polish*, not *substrate access*. Other providers can choose to build similar polish from the same tool surface; the substrate does not require it.

## 9 · The falsification test — what would refute the claims here

This section names what would break the paper.

1. **The substrate does not work outside kg-factory.** If a new project installs the runtime and the MCP server, points the consumer toolkit at it, and the toolkit fails to read or emit events because of an undeclared dependency on kg-factory, the extraction is incomplete. The dogfood test at `~/sag-substrate/examples/dogfood/` is the in-house version of this test; an external version (a developer this architect has never met installing the substrate in a project this architect has never seen) is the load-bearing falsification test. It has not been run.

2. **The protocol does not survive contact with a problem the architect did not anticipate.** The validation logic at `~/sag-substrate/python/sag_substrate/protocol.py:validate_payload` handles six type categories. If a real-world project needs a seventh (sum types, dependent types, runtime-computed predicates), the protocol's v1.0 vocabulary is insufficient and a v1.1 needs to define what to do. This is anticipated in `~/sag-substrate/spec/sag-protocol-1.0.md` §14 (strict-mode optional behaviors), but the spec does not promise that v1.0 covers every shape.

3. **The MCP surface is too narrow.** The 10 tools shipped cover the read + direct + register surfaces. If a real consumer needs a tool the surface does not expose, the surface is incomplete. This is the easiest failure to address — add the tool to `~/sag-substrate/mcp-server/sag_mcp_server.py` — but the failure is real until the gap is named.

4. **The consumer toolkit does not produce the claimed efficiency.** The forward thesis is that an AI assistant reading the substrate completes investigations with fewer tool calls than the same AI grepping source. This is testable but unmeasured. Session 1's §8 carries the same caveat. Until measured, the claim is a labeled prediction, not a result.

These four failure modes are the explicit invitation for the next reader to break this work.

## 10 · What this paper is NOT

- This paper does NOT claim the substrate is finished. The roadmap (`docs/research/sag-pain-point-validation-2026-06-18.md` §"What this means for Session 2's build sequence") names five v0.1 items beyond the v0 ship.
- This paper does NOT claim external validation. The single-architect caveat from Session 1 §5 carries forward; the dogfood is the same architect's script. The Hedge 3 (external reproduction) from `docs/research/how-to-address-weaknesses.md` remains open.
- This paper does NOT enumerate "what SAG is FOR" beyond the worked examples in §4 and §7. The anti-shape commitment (§6) is methodologically load-bearing.
- This paper does NOT make commercial or licensing claims. Sonnet's strategy research at `docs/research/sag-strategy-monetization-ip-2026-06-18.md` and `docs/research/sag-israel-innovation-authority-funding-2026-06-18.md` carry that surface; this paper does not adopt their recommendations.
- This paper does NOT solve provider-side pain points (token pricing, MCP harness scaling, OAuth refresh). The substrate addresses missing-or-inadequate-declared-state pain; that is the class and not more.
- This paper does NOT commit to a license. `~/sag-substrate/README.md` carries the placeholder; the decision is queued.
- This paper does NOT canonicalize the new name for "SAG." Session 3 picks the name. The artifact ships under the working title.

## 11 · Open questions

- **What is the right new name?** Session 3.
- **When does the substrate go public?** Gated on the independent-reproduction acceptance criteria from `docs/research/how-to-address-weaknesses.md` §4. Session 3 + post-Session-3.
- **What is the minimum substrate runtime that can serve a non-kg-factory project well?** The v0 ship answers this with a working artifact; v0.1 needs (file.read / file.edit_applied as primitives; subagent role declaration; full DAG prerequisite events; intent-approval UI) are roadmap items from the pain-point survey.
- **Does the no-API-key model dissolve cost attribution in practice?** The architectural claim is clean. The empirical claim — that a real frontend running on the substrate actually does not need an AI bill — needs a deployment to verify.
- **Does the MCP surface scale to enough providers to be honestly called cross-provider?** Tested in Claude Code today. Codex, Cursor, Gemini-CLI integrations are documentation tasks, not protocol tasks.
- **Does the protocol's v1.0 payload vocabulary cover real-world projects?** §9 failure mode 2. Tested as projects encounter it.

---

## Provenance

Single Claude session, 2026-06-18, Termux on Android, kg-factory working directory. The artifact at `~/sag-substrate/` was built during Session 2; this paper documents what shipped. All citations resolve to artifacts on disk or to documents already shipped in this repository. The hedges from `docs/research/how-to-address-weaknesses.md` are explicitly preserved in §10. Adversarial re-read by the architect is welcomed.

Cross-refs:
- `docs/methodology/sag-substrate-methodology.md` — Session 1 (active).
- `docs/methodology/hive-mind-as-meta-scope.md` — meta-scope reproducibility (active).
- `docs/methodology/sag-roadmap-and-rename.md` — Session 3 (pending).
- `~/sag-substrate/spec/sag-protocol-1.0.md` — the canonical specification.
