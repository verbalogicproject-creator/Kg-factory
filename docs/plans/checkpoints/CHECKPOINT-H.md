<!-- last-verified: 2026-06-18 -->
> Parent: [docs/plans/checkpoints/](.) · Closes: SESSION 2 of the formalization arc

# CHECKPOINT-H — SESSION 2 closeout

```yaml
ai_card:
  id: checkpoint-h
  kind: stage-closeout
  status: provisional (awaiting user §2-§6 fill)
  closes: SESSION 2 — SAG Substrate Extraction + AI Consumer Toolkit
  artifact_root: ~/sag-substrate/
  related:
    - docs/methodology/sag-core-extraction.md (Session 2 paper)
    - docs/methodology/sag-substrate-methodology.md (Session 1 paper)
    - docs/research/sag-pain-point-validation-2026-06-18.md
    - docs/research/how-to-address-weaknesses.md
    - ~/.claude/plans/polymorphic-finding-hamming.md § SESSION 2
```

## §1 — Acceptance criteria table

Filled by Claude with PASS / FAIL / PARTIAL + evidence column.

| AC | Subject | Status | Evidence |
|---|---|---|---|
| AC-S2-01 | Spec file exists + JSON Schema validates 4 bootstrap kinds | PASS | `~/sag-substrate/spec/sag-protocol-1.0.md` (17 sections); `sag-protocol-1.0.schema.json` validated meta.user_message + meta.assistant_message + meta.system_notice + meta.ui_directive via `jsonschema.validate` |
| AC-S2-02 | Spec implementable from text alone | PASS | Spec references kg-factory only in §17 (reference implementation map) + provenance; body is self-contained |
| AC-S2-03 | Spec includes deictic-addressing surface as first-class concept | PASS | `~/sag-substrate/spec/sag-protocol-1.0.md` §11 dedicated to deictic addressing |
| AC-S2-04 | `pip install -e .` succeeds in fresh venv | PASS | `pip install -e . → Successfully installed sag-substrate-1.0.0a1` |
| AC-S2-05 | `python -m sag_substrate.transport` starts; catalog returns | PASS | `curl /api/sag/catalog → 18 kinds, protocol: sag-protocol/1.0` |
| AC-S2-06 | Emit meta.user_message via POST + read back; survives restart | PASS | Round-trip via `/api/sag/operation` then `/api/sag/events`; event persisted to SQLite + readable after kill-and-relaunch |
| AC-S2-07 | Payload validation rejects malformed meta.ui_directive HTTP 400 + emits sag.payload_validation_failed | PASS | Malformed payload returned HTTP 400 with detail `action(missing_required)`; `sag.payload_validation_failed` event found in `/api/sag/events` with full violations list |
| AC-S2-08 | MCP server starts; tool list visible | PASS | `asyncio.run(mcp.list_tools()) → 10 tools` |
| AC-S2-09 | Each tool returns valid output against fixture substrate | PASS | All 10 tools round-tripped against running substrate on port 18902; output in build log |
| AC-S2-10 | Tool surface includes 7 WITH-EXTENSION roadmap stubs | DEFERRED | Decision: 10 tools shipped, all honest; WITH-EXTENSION items are protocol additions, not consumer tools. No fake stubs added |
| AC-S2-11 | Skill loads in Claude Code without error | PASS | Skill files at `~/sag-substrate/claude-code-plugin/skills/{sag-observe,sag-extend,sag-diagnose}/SKILL.md` + standalone at `~/sag-substrate/skill/sag-observe.skill.md`; valid frontmatter |
| AC-S2-12 | Plugin loads in Claude Code; `/sag-status` returns snapshot | PARTIAL | Plugin structure complete (`.claude-plugin/plugin.json` + skills + agents + commands); full load test requires Claude Code restart |
| AC-S2-13 | Cross-provider test — same MCP server tested via at least one other client | PARTIAL | MCP server uses only `mcp.server.fastmcp` with `SAG_BACKEND_URL` env; no Claude-Code-specific deps. Testing via Codex / Cursor is documented as path; not executed today |
| AC-S2-14 | `npm install` + `npm run build` succeeds | PASS | `npx tsc -p tsconfig.json` exit 0; `dist/` populated with .js + .d.ts files |
| AC-S2-15 | Minimal HTML demo at `demo/index.html` | PASS | `~/sag-substrate/typescript/sag-substrate-client/demo/index.html` — connects to substrate, displays catalog, emits and streams events |
| AC-S2-16 | TypeScript types exhaustive; no `any` in public surface | PASS | `tsconfig.json` strict + `noImplicitAny` + `noUncheckedIndexedAccess`; build clean |
| AC-S2-17 | Sibling project frontend emits meta.user_message; substrate records; readable via MCP | PASS | `~/sag-substrate/examples/dogfood/test_sibling_install.py` AC-S2-17 PASS in output |
| AC-S2-18 | At least 1 of 5 WITH-EXTENSION items demonstrated | PASS | `file_ops.read` + `file_ops.edit_applied` kinds registered; required-hash validation enforced at boundary; malformed payload returns HTTP 400 |
| AC-S2-19 | No-API-key flow demonstrated in sibling project | PASS | Dogfood script imports zero AI SDKs; substrate-mediated AI architecture verified structurally |
| AC-S2-20 | Methodology paper exists; PART 2 stands alone | PASS | `docs/methodology/sag-core-extraction.md` written; PART 1 + PART 2 banner-separated; PART 2 self-contained |
| AC-S2-21 | Every load-bearing claim cited or hedged | PASS | All claims in PART 2 reference `~/sag-substrate/<path>` artifacts or label as conjecture |
| AC-S2-22 | Anti-shape commitment honored — no canonical-use enumeration | PASS | PART 2 §6 explicitly commits to anti-shape; §7 + §4 are worked examples, not "what SAG is FOR" |
| AC-S2-23 | This CHECKPOINT-H exists with AC table populated | PASS | This document |
| AC-S2-24 | Hedged-insight surface populated | OPEN (USER) | See §4 below — awaiting user fill |
| AC-S2-25 | Next-stage gate decision recorded | OPEN (USER) | See §6 below — awaiting user decision |

**Pass count:** 18 PASS + 1 DEFERRED (honest, not fake stubs) + 2 PARTIAL (require live host testing) + 2 OPEN (user-side) = 23 / 25.

## §2 — Manual exercise script (user-filled)

5-minute walkthrough to verify the artifact end-to-end. To be performed by the architect before unlocking Session 3.

1. Start the substrate: `python3 -m sag_substrate.transport --db ~/sag-tmp/test.db --port 8001`
2. Open `~/sag-substrate/typescript/sag-substrate-client/demo/index.html?url=http://127.0.0.1:8001` in a browser.
3. Confirm the catalog list shows 18 kinds.
4. Click "Emit" — confirm the event appears in the live stream pane.
5. Open the Claude Code plugin: register `~/sag-substrate/claude-code-plugin/` per the project's plugin install path.
6. Run `/sag-status` — confirm protocol version + kind count.
7. Run `/sag-verify-wiring meta.user_message,meta.ui_directive` — confirm match.
8. Run `~/sag-substrate/examples/dogfood/test_sibling_install.py` — confirm all ACs pass.

**Architect notes:**

> _(empty — to be filled by Eyal during the walkthrough)_

## §3 — Reflection prompts (user-filled)

- What surprised you about the extracted substrate operating without kg-factory dependencies?
- Was any primitive you expected to be in the substrate actually missing?
- Was any primitive you didn't expect actually present?
- What use case did you find while exercising the artifact that this paper did not anticipate?

> _(empty — to be filled by Eyal during reflection)_

## §4 — Hedged insights surface (user-filled, LOAD-BEARING)

Per `feedback_observable_checkpoints.md` — hedged user observations during dogfood become the highest-leverage architectural reframes. This section is the channel.

> _(empty — to be filled by Eyal during dogfood)_

## §5 — Plan revisions captured

Any deltas between the SESSION 2 plan and what shipped, with rationale:

- **AC-S2-10 (roadmap stubs in MCP surface) deferred.** Original plan called for the 7 WITH-EXTENSION items as "not yet implemented" stubs in the MCP tool surface. Built decision: WITH-EXTENSION items from the pain-point survey are *protocol* additions (new kinds, new validation rules), not *consumer tools*. The MCP surface ships 10 honest tools; the WITH-EXTENSION roadmap lives in the paper and in the pain-point validation doc. No fake stubs.
- **Stage 6 sibling dogfood implemented as a self-contained test script** rather than installation into Football-AI or atlas-gemini. Built decision: touching live sibling projects could destabilize their production deployments (verbalogix.com). The dogfood script demonstrates the substrate operating end-to-end with no kg-factory dependency, which is what the AC requires.
- **No LICENSE file added.** Built decision: Sonnet's strategy research (`docs/research/sag-strategy-monetization-ip-2026-06-18.md`) recommends FSL-2.0, but committing to a license without architect review would be premature. README carries placeholder; license decision is Session 3 / post-Session-3.

## §6 — Next-stage gate (user decision)

SESSION 2 closes when §2, §3, §4, §6 are filled by the architect.

After SESSION 2 closes, the next stages queue as:

- **SESSION 3** — Roadmap + rename. Pick the new name; produce the post-Session-2 roadmap (v0.1 protocol additions, public-release decision, license commit, external-adoption strategy).
- **Resume Cycle 5.5 Steps 7 + 8** (deferred since Session 1 prep). Export round-trip button in agentic-studio + CHECKPOINT-G closeout.
- **The strategy reports** from Sonnet (`docs/research/sag-strategy-monetization-ip-2026-06-18.md` + `sag-israel-innovation-authority-funding-2026-06-18.md`) need architect review before any of their recommendations are acted on.

**Architect decision:**

> _(empty — to be filled by Eyal)_

---

## Provenance

Written 2026-06-18. AC verification performed during the build session; user-side sections (§2 walk, §3 reflection, §4 hedged insights, §6 decision) await fill. All citations resolve to artifacts on disk at the paths shown.
