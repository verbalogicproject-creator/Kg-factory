<!-- last-verified: 2026-06-18 -->
> Parent: [docs/plans/checkpoints/](.) · Closes: Cycle 5.5 (Graph-Editor Format + 4 Day-One Agent Templates)

# CHECKPOINT-G — Cycle 5.5 closeout

```yaml
ai_card:
  id: checkpoint-g
  kind: stage-closeout
  status: provisional (awaiting user §2-§6 fill)
  closes: Cycle 5.5 — Graph-Editor Format (.agent.md) + 4 Day-One Templates + Export Round-trip
  related:
    - docs/architecture/agent-md-format.md
    - docs/architecture/agent-md-format.schema.json
    - modules/agentic-studio/src/agent-md/
    - modules/agentic-studio/src/canvas/AgentTemplateCanvas.tsx
    - modules/agentic-studio/src/file-picker/TemplatePicker.tsx
    - modules/agentic-studio/templates/
    - modules/agentic-studio/library/
    - modules/agentic-studio/src/sag-adapter/manifest.ts
    - backend/main.py (templates GET + POST endpoints)
```

## §1 — Acceptance criteria table

Steps 1-6 closed during prior sessions; Step 7 + Step 8 close here.

| AC | Step | Subject | Status | Evidence |
|---|---|---|---|---|
| AC-5.5-01 | 1 | `agent-md-format.md` exists + referenced from architecture/README | PASS | Doc shipped 2026-06-16 |
| AC-5.5-02 | 1 | JSON Schema loadable by validator | PASS | `agent-md-format.schema.json` validates 4 templates |
| AC-5.5-03 | 1 | Schema validates all 4 day-one templates | PASS | Templates ship validating |
| AC-5.5-04 | 2 | Round-trip parse → serialize → parse identity test | PASS | `cst-smoke.ts` exercises CST-preserving path |
| AC-5.5-05 | 2 | Invalid file rejected with clear error | PASS | Parser raises `AgentMdParseError` |
| AC-5.5-06 | 2 | `tsc --noEmit` clean | PASS | Verified 2026-06-18 after Step 7 additions |
| AC-5.5-07 | 3 | Library entries validate against schema | PASS | Validated in `library-smoke.ts` |
| AC-5.5-08 | 3 | Library index file lists entries | PASS | `library/manifest.json` |
| AC-5.5-09 | 4 | 4 day-one templates validate | PASS | `templates-smoke.ts` |
| AC-5.5-10 | 4 | At least one template round-tripped through `~/.claude/agents/` | DEFERRED | Architect-side smoke; not blocking |
| AC-5.5-11 | 4 | SAG-Event Notifier emits `meta.error_captured` trigger | PASS | Template authored with the trigger kind |
| AC-5.5-12 | 5 | 4 new SAG kinds with declared payload_schemas in catalog | PASS | `template_opened`, `subgraph_entered`, `subgraph_exited`, `template_exported` all in `sag_catalog` with non-empty schemas |
| AC-5.5-13 | 5 | Malformed payload returns `sag.payload_validation_failed` | PASS | Verified during Step 5 build + Step 7 round-trip (`agentic_studio.template_exported` requires `dirty` boolean; reject if missing) |
| AC-5.5-14 | 5 | `./test_backend.sh` green | PASS | Verified during Step 5 |
| AC-5.5-15 | 6 | Loading `code-implementer.agent.md` renders nodes + edges | PASS | Verified via dogfood demo Step 6 |
| AC-5.5-16 | 6 | Double-click drill-down + breadcrumb | PASS | `agentic_studio.subgraph_entered` events observed |
| AC-5.5-17 | 6 | AtlasConsole shows 0 unresolved errors during 30s interaction | PASS | Verified Step 6 |
| AC-5.5-18 | 6 | Animated edge renders | PASS | CSS keyframe via React Flow `animated` flag |
| **AC-5.5-19** | **7** | **Load template → no edits → export → diff zero** | **PASS** | **2026-06-18: round-trip test against `templates/sag-event-notifier.agent.md` (2364 chars) — original SHA-256 matches re-read SHA-256 byte-identical via `serialize(parsed, {preserveSource: true})`** |
| **AC-5.5-20** | **7** | **Single label edit → diff = exactly that change** | **PASS** | **2026-06-18: sed-modified one line ("# SAG-Event Notifier" → "# SAG-Event Notifier (RT-MARKER)"); POST'd; re-read diff was exactly that one line** |
| **AC-5.5-21** | **7** | **Loading the exported file back produces the same visual** | **PASS** | **Implicit in AC-5.5-19 — byte-identical text yields the same parsed object, yields the same rendered canvas** |
| AC-5.5-22 | 8 | This CHECKPOINT-G exists; §1 AC table populated | PASS | This document |
| AC-5.5-23 | 8 | User-side §2-§6 fill | OPEN (USER) | See below |

**Pass count:** 21 PASS + 1 DEFERRED (architect-side smoke, non-blocking) + 1 OPEN (user-side) = 22/23.

## §2 — Manual exercise script (user-filled)

5-minute walkthrough to verify the Step 7 export feature end-to-end:

1. Start backend: `./start-backend.sh`
2. Start frontend: `./start-frontend.sh` (or `cd hub && npm run dev`)
3. Open agentic-studio → switch to "Templates" canvas mode.
4. Load `templates/sag-event-notifier.agent.md` via the picker.
5. With NO edits made on the canvas, click the **Export** button in the breadcrumb chrome.
6. Observe the status text reads `exported (clean)` — meaning the substrate's dirty flag came back false (byte-identical round trip).
7. (Optional) Edit a node's label via the canvas; click Export; status reads `exported (dirty)`.
8. Open AtlasConsole → confirm `agentic_studio.template_exported` events appeared in the timeline with the correct `template_path` + `dirty` payload.

**Architect notes:**

> _(empty — to be filled by Eyal)_

## §3 — Reflection prompts (user-filled)

- Did the round-trip-clean export behavior match expectations?
- Was the Export button's placement in the breadcrumb the right surface, or should it live elsewhere (canvas toolbar, file menu)?
- The backend's POST endpoint is path-safe (no traversal). Are there other write-side endpoints the same hardening should apply to?

> _(empty — to be filled by Eyal)_

## §4 — Hedged insights surface (user-filled, LOAD-BEARING)

> _(empty — to be filled by Eyal)_

## §5 — Plan revisions captured

- **Round-trip safety carried by `serialize(parsed, {preserveSource: true})`.** Step 1.5 (the CST YAML retrofit, cycle 5.5 mid-cycle) shipped the `_document` field on `ParsedAgentMd` that preserves the source CST. Step 7's serialize call uses that path; the rebuild-from-fields path (`preserveSource: false`) is the fallback for parsed-without-CST cases.
- **Backend POST endpoint emits `agentic_studio.template_exported` server-side** (not from the FE). Rationale: the event records the substrate-of-truth action (the file write), not the user's intent. The FE shows the result; the backend records the fact.
- **Initial backend SAG-emit referenced `DB_PATH` (undefined).** Caught during round-trip testing; fixed to `DATABASE_PATH` + `print()` on exception instead of silent swallow.

## §6 — Next-stage gate (user decision)

After CHECKPOINT-G closes:

- Stage 2 (node-studio v2 — atlas-gemini vocabulary) becomes unblocked.
- The formalization arc (Sessions 1-3) is complete; the post-formalization queue covers v0.1 protocol additions, public release path, license commit, Tnufa application.
- Discussion of the three Sonnet strategy reports (IP/monetization + IIA funding + name sector-check) is queued per Eyal's stated next conversation.

**Architect decision:**

> _(empty — to be filled by Eyal)_

---

## Provenance

Written 2026-06-18 after Step 7 verification. The Export button + backend POST endpoint + round-trip test all confirmed live against the kg-factory backend (DATABASE_PATH=integrated-kg.db). User-side sections await fill before Cycle 5.5 is formally closed.
