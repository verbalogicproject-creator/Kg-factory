# Build Plan — Declarum Extractor (the 4th "case study" by composition, not merge)

**Date:** 2026-06-21
**Author:** Opus 4.7 (kg-factory session)
**Status:** All structural locks captured (Batches 1 + 2 of AskUserQuestion). Ready for Stage A.
**Carrier:** A Python batch tool at `~/kg-factory/modules/extractor/` that processes existing artifacts (markdown + YAML + git log + allowlisted transcripts) and emits **pure-declared** Declarum events.
**Cargo:** Force-multiplier substrate enrichment from the corpus the architect has already produced — replaces CS3 outright, defers replace-or-complement decision on CS2/CS4 until extractor data exists to look at.

---

## 1. Decision summary

This is not a mechanical merge of indexer_v5.2 + aria-core + Atlas. It is a **composition**: a new module that borrows the *pattern* from each (indexer's parse+score pipeline as the bone structure, aria-core's manifest-as-Python-data as the kinds-registration template, Atlas's studio-of-studios naming for organization). Three upstream sources keep evolving independently.

**All 8 structural locks** (from `~/eyal-stack/merge-context-2026-06-21.md` §9.2 + §9.3):
- Module location: `~/kg-factory/modules/extractor/`
- Sources: markdown + YAML + git log + allowlisted Claude Code transcripts
- Namespace: split by source — `git.*`, `plan.*`, `handoff.*`, `transcript.*` as separate SAG studios
- Provenance: **pure-declared only** — no `extracted_inferred`, no `extracted_synthesized` in v0.1
- Privacy: allowlist on transcript projects — Stage 1 = `~/kg-factory/`, `~/eyal-stack/`, `~/glassbox-os/`
- Emit: direct Python API (`from declarum import record_event`), no MCP/HTTP IPC
- Idempotency: file-sha skip on re-run, zero dup events
- State: separate `~/glassbox-os/.glassbox/extractor-state.db`

---

## 2. What Declarum gets from this build (cargo)

| Effect | Magnitude |
|---|---|
| Net new declared events from existing corpus | Estimated 500–2000 events from first run (depends on git history depth + plan file count) |
| New SAG studios registered | 4 (git, plan, handoff, transcript) |
| New event kinds in catalog | 11 (2 git + 3 plan + 3 handoff + 3 transcript) |
| Provenance integrity | 100% — every event cites file_path + section_path or sha to a literal source line |
| Dogfood multiplier | Replaces CS3 (diary) outright. Each new plan/handoff/commit/transcript hereafter auto-enriches on next run. |
| Coverage gaps NOT closed | Deictic addressing (CS2's job), bidirectional control plane (CS4's job), Anthropic 4-metric (CS1 ✓ already shipped) |

**Force-multiplier hedge:** the claim "this replaces 3+ case studies of manual instrumentation" holds ONLY IF Stages A–C succeed cheaply. If parser swap turns out to require deeper indexer changes than the agent report claimed (`dimension_scorer.py` is domain-agnostic, etc.), the cost calculus shifts. **Stage A IS the falsification test for the whole merge thesis.**

---

## 3. Architecture — where this fits

### 3.1 Module placement (deliberate precedent break)

`~/kg-factory/modules/` has been TS-only so far (aria-core, agentic-studio, node-studio, persona-studio, etc.). The extractor is **Python** — it's offline batch, not a runtime Hub studio. The placement at `modules/extractor/` is **organizational, not runtime**:

- Co-located with `aria-core/` for manifest-pattern reference
- Co-located with `SAG/SAG-EVENT-PROTOCOL.md` so the schema contract is one directory away
- Inherits kg-factory's CLAUDE.md scope (mutation boundaries, conventions)

`modules/extractor/README.md` will document this is a different module *type* — Python CLI, not TS runtime studio. No Hub mounting.

### 3.2 File layout (studio-of-studios applied internally)

```
~/kg-factory/modules/extractor/
├── README.md                    # what this is, how to run, module-type clarification
├── pyproject.toml               # Python package
├── cli.py                       # entrypoint: `python -m extractor run [--studio=plan]`
├── config.py                    # allowlist, paths, defaults
├── studios/                     # one micro-studio per source type
│   ├── git/
│   │   ├── __init__.py
│   │   ├── manifest.py          # GIT_KINDS = [...]
│   │   ├── parser.py            # git log → declared events
│   │   └── extractor.py         # orchestrator for this studio
│   ├── plan/
│   │   ├── __init__.py
│   │   ├── manifest.py          # PLAN_KINDS = [...]
│   │   ├── parser.py            # markdown → declared events (LOCKED/DECIDED/STATUS markers)
│   │   └── extractor.py
│   ├── handoff/
│   │   ├── manifest.py          # HANDOFF_KINDS = [...]
│   │   ├── parser.py            # markdown + YAML → declared events
│   │   └── extractor.py
│   └── transcript/
│       ├── manifest.py          # TRANSCRIPT_KINDS = [...]
│       ├── parser.py            # JSONL → declared events (allowlist-gated)
│       └── extractor.py
├── core/                        # shared infrastructure
│   ├── emitter.py               # wraps declarum.record_event with extractor metadata
│   ├── state.py                 # extractor-state.db CRUD (sha tracking)
│   ├── allowlist.py             # path-matching policy
│   └── scorer.py                # OPTIONAL: ported from indexer_v5.2/core/dimension_scorer.py
└── tests/
    ├── test_parsers.py
    ├── test_idempotency.py
    └── fixtures/
        └── ...
```

### 3.3 Pattern provenance (what came from where)

| Pattern | Borrowed from | Lives at | Modification |
|---|---|---|---|
| Module scaffolding | `aria-core/src/` layout | `extractor/studios/<id>/` | TS → Python; manifest is Python data |
| Kinds manifest shape | `aria-core/src/sag-adapter/manifest.ts` | `studios/<id>/manifest.py` | TS dict → Python dict, same schema |
| Parse+score pipeline | `indexer_v5.2/cli.py` + `parsers/treesitter_multi.py` | `studios/<id>/parser.py` + optional `core/scorer.py` | code parsers → text parsers; scorer ported as-is |
| Source class tagging | NEW — chess studio's existing `source_class="studio_event"` pattern in events.db | `core/emitter.py` | Adds `source_class="extracted_declared"` consistently |
| Studio-of-studios naming | Atlas + SAG protocol §3 | `studios/<id>/` directory layout | Each source = own studio with single owner |

---

## 4. Declarum schema additions (11 new kinds across 4 studios)

These get registered in the substrate catalog at Stage A. Once registered, downstream extractors emit against them; the substrate validates every payload at write time.

### 4.1 `git.*` studio (2 kinds — pure-declared keeps it small)

```python
GIT_KINDS = [
    {
        "kind": "git.commit_authored",
        "payload_schema": {
            "sha":         {"type": "string", "required": True},
            "author":      {"type": "string", "required": True},
            "subject":     {"type": "string", "required": True},
            "body":        {"type": "string", "required": False},
            "repo":        {"type": "string", "required": True},
            "committed_at":{"type": "string", "required": True},
        },
        "owner_studio": "git",
    },
    {
        "kind": "git.conventional_commit_marker",
        "payload_schema": {
            "sha":     {"type": "string", "required": True},
            "type":    {"type": "enum", "values": ["feat","fix","chore","docs","refactor","test","build","ci","perf","style","revert"], "required": True},
            "scope":   {"type": "string", "required": False},
            "summary": {"type": "string", "required": True},
        },
        "owner_studio": "git",
    },
]
```

### 4.2 `plan.*` studio (3 kinds)

```python
PLAN_KINDS = [
    {
        "kind": "plan.section_declared",
        "payload_schema": {
            "file_path":    {"type": "string", "required": True},
            "section_path": {"type": "string", "required": True},  # "§5.3 Where to create…"
            "heading":      {"type": "string", "required": True},
            "body_excerpt": {"type": "string", "required": True},  # bounded ~500 chars
        },
        "owner_studio": "plan",
    },
    {
        "kind": "plan.decision_declared",
        "payload_schema": {
            "file_path":      {"type": "string", "required": True},
            "section_path":   {"type": "string", "required": True},
            "decision_text":  {"type": "string", "required": True},
            "marker_pattern": {"type": "enum", "values": ["LOCKED","DECIDED","RECOMMENDED","AUTHORITY","STATUS"], "required": True},
        },
        "owner_studio": "plan",
    },
    {
        "kind": "plan.open_question_declared",
        "payload_schema": {
            "file_path":     {"type": "string", "required": True},
            "section_path":  {"type": "string", "required": True},
            "question_text": {"type": "string", "required": True},
        },
        "owner_studio": "plan",
    },
]
```

### 4.3 `handoff.*` studio (3 kinds)

```python
HANDOFF_KINDS = [
    {
        "kind": "handoff.created",
        "payload_schema": {
            "file_path":   {"type": "string", "required": True},
            "written_at":  {"type": "string", "required": True},
            "written_by":  {"type": "string", "required": True},
            "for_target":  {"type": "string", "required": True},  # "Sonnet 4.6, fresh session"
        },
        "owner_studio": "handoff",
    },
    {
        "kind": "handoff.intent_slot_declared",
        "payload_schema": {
            "file_path":  {"type": "string", "required": True},
            "section":    {"type": "string", "required": True},
            "slot_path":  {"type": "string", "required": True},  # "architect.signals.cognitive_limit"
            "value":      {"type": "string", "required": True},
        },
        "owner_studio": "handoff",
    },
    {
        "kind": "handoff.locked_decision_declared",  # the "LOCKED 2026-06-20" pattern
        "payload_schema": {
            "file_path":     {"type": "string", "required": True},
            "section":       {"type": "string", "required": True},
            "locked_at":     {"type": "string", "required": True},
            "decision_text": {"type": "string", "required": True},
        },
        "owner_studio": "handoff",
    },
]
```

### 4.4 `transcript.*` studio (3 kinds — only explicit declarations, never inferred)

```python
TRANSCRIPT_KINDS = [
    {
        "kind": "transcript.askuserquestion_answered",
        "payload_schema": {
            "session_id_source": {"type": "string", "required": True},  # the original Claude Code session_id
            "question_text":     {"type": "string", "required": True},
            "answer_label":      {"type": "string", "required": True},
            "answered_at":       {"type": "string", "required": True},
        },
        "owner_studio": "transcript",
    },
    {
        "kind": "transcript.command_invoked",  # /slash-commands explicitly invoked
        "payload_schema": {
            "session_id_source": {"type": "string", "required": True},
            "command_name":      {"type": "string", "required": True},
            "args":              {"type": "string", "required": False},
            "invoked_at":        {"type": "string", "required": True},
        },
        "owner_studio": "transcript",
    },
    {
        "kind": "transcript.tool_use_recorded",  # MCP / Bash / Write etc tool invocations
        "payload_schema": {
            "session_id_source": {"type": "string", "required": True},
            "tool_name":         {"type": "string", "required": True},
            "invoked_at":        {"type": "string", "required": True},
            "outcome":           {"type": "enum", "values": ["ok","error"], "required": True},
        },
        "owner_studio": "transcript",
    },
]
```

**Total: 11 new kinds. Substrate catalog grows from 26 → 37 after Stage A.**

### 4.5 Emitter metadata (consistent across all 4 studios)

Every emit goes through `core/emitter.py`, which adds:
- `source_class = "extracted_declared"` (set in caller_id / source_class field per substrate convention)
- `caller_id = "extractor.<studio>"`
- `intent_user = {"audit_anchor": "<file_path>:<section_or_sha>", "source_class": "extracted_declared"}`
- `intent_ai = {"goal": "re-record declared event for substrate enrichment", "extractor_version": "0.1.0"}`

The `audit_anchor` is the load-bearing field for provenance verification — every event is traceable to a literal location in a real artifact.

---

## 5. Build sequence

### Stage A — Scaffold + state DB + register schemas
- [ ] `mkdir -p ~/kg-factory/modules/extractor/{studios/{git,plan,handoff,transcript},core,tests}`
- [ ] Write `pyproject.toml`, `README.md`, `cli.py` skeleton, `config.py` with allowlist constant.
- [ ] Implement `core/state.py` — wraps `~/glassbox-os/.glassbox/extractor-state.db` (one table: `files_processed (path, sha, processed_at, studio)`).
- [ ] Implement `core/emitter.py` — wraps `declarum.record_event` with extractor metadata defaults.
- [ ] Write all 4 `studios/<id>/manifest.py` modules.
- [ ] Write a one-shot `register_all_kinds.py` that imports each manifest + registers via `declarum.register_studio` / catalog API.
- [ ] Run it.
- **Verify:** `sag_catalog` returns 37 kinds (26 existing + 11 new). All 11 have correct `owner_studio` per §4.

### Stage B — Plan parser (start here — richest declared content in the corpus)
- [ ] Implement `studios/plan/parser.py`:
  - Walk `~/kg-factory/docs/plans/*.md` and `~/eyal-stack/*.md`.
  - For each file, parse headings → `plan.section_declared` events (one per heading).
  - Scan for the marker patterns (`LOCKED`, `DECIDED`, `RECOMMENDED`, `AUTHORITY`, `STATUS`) → `plan.decision_declared` events.
  - Scan for questions (lines ending in `?` inside numbered/bulleted lists) → `plan.open_question_declared` events.
- [ ] Hook `core/state.py` so file-sha tracking works.
- [ ] CLI: `python -m extractor run --studio=plan`.
- **Verify:**
  1. Run once. Check `sag_query_state(kinds=["plan.section_declared","plan.decision_declared","plan.open_question_declared"], limit=50)`. Expect events from at least `build-plan-case-study-sequencer-2026-06-20.md` and `triple-module-plan-2026-06-12.md`.
  2. Run again immediately. Check event count delta. Expect 0 new events (sha-skip working).
  3. Spot-check 5 events: each `audit_anchor` should point to a real `file:section` location, and the `decision_text` should match the literal source quote.

### Stage C — Handoff parser
- [ ] Implement `studios/handoff/parser.py`:
  - Walk `~/eyal-stack/session-handoff-*.{md,yaml}`.
  - For YAML handoffs: walk the dict tree, every leaf with a string value → `handoff.intent_slot_declared` with `slot_path` = dotted path.
  - For MD handoffs: detect `**Locked YYYY-MM-DD by architect:**` pattern → `handoff.locked_decision_declared`. Detect `13. Handoff meta` style headers → `handoff.created`.
- [ ] CLI: `python -m extractor run --studio=handoff`.
- **Verify:**
  1. Run once. Expect events from the 3 case-study handoffs + the substrate-state primer YAML.
  2. Run again. 0 new events.
  3. Spot-check: a `handoff.intent_slot_declared` event with `slot_path=architect.signals.cognitive_limit` should map to the actual line in the YAML.

### Stage D — Git parser
- [ ] Implement `studios/git/parser.py`:
  - For each repo in allowlist (`~/kg-factory/`, `~/glassbox-os/`, and `~/eyal-stack/` if it's a git repo):
    - `git log --pretty=format:%H|%an|%aI|%s|%b --no-merges` (parse this — don't shell out per commit).
    - Emit `git.commit_authored` per commit.
    - Parse `subject` for `^(feat|fix|chore|...)(\(scope\))?:` → emit `git.conventional_commit_marker`.
- [ ] CLI: `python -m extractor run --studio=git`.
- **Verify:**
  1. Run once. `sag_query_state(kinds=["git.commit_authored"], limit=10)` returns recent commits.
  2. Re-run with no new commits. 0 new events. (State tracks last-extracted sha per repo.)
  3. Make a real commit. Re-run. 1 new event.

### Stage E — Transcript parser (with allowlist enforcement)
- [ ] Implement `studios/transcript/parser.py`:
  - Walk `~/.claude/projects/**/*.jsonl`.
  - For each file, check `allowlist.is_project_allowed(decoded_project_path)`. Skip if not.
  - For each JSONL entry, detect:
    - AskUserQuestion answers (tool result containing "User has answered your questions:" pattern) → `transcript.askuserquestion_answered`
    - Slash-command invocations (user message with `command-name` block) → `transcript.command_invoked`
    - Tool uses (assistant message with tool_use blocks) → `transcript.tool_use_recorded`
- [ ] Implement `core/allowlist.py` with the 3 paths from §1.
- [ ] CLI: `python -m extractor run --studio=transcript`.
- **Verify:**
  1. Run once. Expect events ONLY from allowlisted project paths.
  2. Hand-check: pick a transcript from a non-allowlisted project (e.g. `/su/aria` if any). Confirm 0 events emitted for it.
  3. Spot-check 5 `transcript.askuserquestion_answered` events. The `answer_label` should match the actual user answer recorded in the JSONL.

### Stage F — Full-corpus run + completion verification
- [ ] `python -m extractor run` (no studio flag = all 4).
- [ ] Wait for completion (estimated <5min on the locked allowlist).
- [ ] Run all verification queries from §6.
- [ ] Write completion note at `~/kg-factory/docs/plans/extractor-completion-<date>.md` with the 4 stop-condition numbers.

---

## 6. Verification commands (mechanical, all via the Declarum MCP)

```python
# Are the 4 studios + 11 kinds registered?
sag_catalog()  # filter for owner_studio in {"git","plan","handoff","transcript"}, count = 11

# Per-studio event counts
sag_query_state(kinds=["plan.section_declared"],      limit=500)
sag_query_state(kinds=["plan.decision_declared"],     limit=500)
sag_query_state(kinds=["plan.open_question_declared"],limit=500)
sag_query_state(kinds=["handoff.intent_slot_declared"], limit=500)
sag_query_state(kinds=["git.commit_authored"],        limit=500)
sag_query_state(kinds=["transcript.askuserquestion_answered"], limit=500)

# Provenance audit — every event should have intent_user.audit_anchor
# Run a sample of 20 events and confirm the audit_anchor points to a real location

# Idempotency check
# Run extractor twice in a row; second run's event count delta must be 0
```

---

## 7. Open questions to resolve in-build (don't pre-lock — easier to decide once parsers are working)

1. **Dimension-scorer adoption** — does v0.1 include indexer_v5.2's LLM dimension scorer (5D scoring per event)? Adds cost (token spend) + latency. **Recommend: skip in v0.1**, optional Stage G in v0.2. Pure-declared events already carry strong provenance; dimensions add an interpretation layer.
2. **Run cadence** — manual CLI invocation only, or scheduled cron (`0 */6 * * *`), or file-watch hook? **Recommend: manual for v0.1**; add cron in v0.2 once stability proven.
3. **Declaration-detection algorithm** — regex/pattern-match only (cheap, deterministic), LLM-judge (expensive, may drift into inference), or hybrid (pattern first, escalate to LLM for ambiguous). **Recommend: pattern-only for v0.1**. The "pure-declared" lock favors explicit markers (`LOCKED`, `DECIDED`, conventional-commit prefixes); these are pattern-detectable without LLM. LLM-judge would creep toward inference, violating the §6 lock.
4. **Event-count cap per run** — should the first run extract everything (potentially thousands of events), or limit to N most-recent files per studio for safety? **Recommend: no cap**; the substrate handles thousands of events trivially, and we want the first run to be the "before" snapshot for future delta runs.
5. **`extractor.run_started` / `extractor.run_completed` meta-events?** — should the extractor emit its own runtime events (which file ranges processed, total emitted count)? **Recommend: yes, in v0.1.5** — they help with observability but aren't strictly needed for the extraction itself.

---

## 8. Out of scope for v0.1 (queue for later)

- `extracted_inferred` events (LLM-summarized multi-sentence context). v0.2 if explicitly unlocked.
- `extracted_synthesized` events (cross-artifact aggregates like "the Aria-lift arc"). v0.2 if explicitly unlocked.
- Cross-artifact entity resolution (same person/commit/file mentioned in multiple sources → same node).
- Real-time / streaming extraction. Batch only in v0.1.
- UI for browsing extracted events — use `sag_query_state` and Hub's existing EventStreamView.
- Re-extraction with parser improvements (would require a "re-extract --force" flag; defer until needed).
- Indexer_v5.2's `.npz` vector outputs. Extractor emits Declarum events, not embeddings.
- Cloud sync of `extractor-state.db`. Single-machine in v0.1.
- Adversarial input handling (malformed YAML, corrupt JSONL). Skip + log; don't try to recover gracefully in v0.1.

---

## 9. References

| Purpose | Path |
|---|---|
| Merge context (the source of all 8 locks) | `~/eyal-stack/merge-context-2026-06-21.md` |
| SAG event protocol spec | `~/kg-factory/modules/SAG/SAG-EVENT-PROTOCOL.md` |
| aria-core (manifest pattern reference) | `~/kg-factory/modules/aria-core/src/sag-adapter/manifest.ts` |
| indexer_v5.2 (parse+score reference) | `/storage/emulated/0/Download/indexer_v5.2/` |
| Indexer current state | `/storage/emulated/0/Download/indexer_v5.2/comprehensive-current-state-2026-06-21.md` |
| Declarum Python API | `~/glassbox-os/mcp-servers/declarum/python/declarum/__init__.py` |
| Declarum MCP server | `~/glassbox-os/mcp-servers/declarum/mcp-server/declarum_direct_mcp.py` |
| Events DB | `~/glassbox-os/.glassbox/events.db` |
| Sibling: CS1 chess (shipped) | (Sonnet built; events landing as `chess.*` since 2026-06-20T17:45) |
| Sibling: CS3 diary (shipped) | (Sonnet built; events landing as `diary.*` since 2026-06-21T01:05) |
| Sibling: CS2 sequencer (parked) | `~/kg-factory/docs/plans/build-plan-case-study-sequencer-2026-06-20.md` |
| Sibling: CS4 focus-coach (parked) | `~/eyal-stack/session-handoff-case-study-focus-coach-2026-06-20T1920.md` |

---

## 10. Estimated build cost

- Stage A (scaffold + register): ~half day
- Stage B (plan parser): ~half day (richest data, well-known patterns)
- Stage C (handoff parser): ~half day (YAML tree-walk + MD marker detection)
- Stage D (git parser): ~half day (well-defined `git log` shape)
- Stage E (transcript parser): ~1 day (largest input, allowlist enforcement, JSONL streaming)
- Stage F (full run + verification): ~half day

**Total: ~3.5 build days.**

This is roughly equivalent to one case study's build cost, but produces evidence across all sources at once instead of one app's worth.

---

## 11. Stop-condition (extractor done)

All four conditions must be mechanically verifiable:

1. **Catalog coverage:** `sag_catalog` returns 37 kinds, with 4 new `owner_studio` values (`git`, `plan`, `handoff`, `transcript`) and 11 new `kinds` total.
2. **Real corpus emitted:**
   - ≥30 `plan.*` events from `~/kg-factory/docs/plans/` + `~/eyal-stack/*.md`
   - ≥20 `handoff.*` events from `~/eyal-stack/session-handoff-*`
   - ≥50 `git.commit_authored` events across the 3 allowlisted repos
   - ≥10 `transcript.askuserquestion_answered` events (this conversation alone has produced 2 of them already; Stage E will pick them up)
3. **Idempotency proven:** second consecutive run produces 0 new events. State DB shows non-empty `files_processed` table.
4. **Provenance integrity:** spot-check audit of 20 randomly-sampled events confirms `intent_user.audit_anchor` points to a real `file_path:section_path` (or `sha`) and the event content matches the literal source quote.

When (1)–(4) hold, write `~/kg-factory/docs/plans/extractor-completion-2026-06-XX.md` summarizing:
- Total events emitted per studio
- Top 5 most-extracted file paths
- Any kinds that registered but never had a real event emit (signals a parser gap)
- Whether to proceed with the **CS2/CS4 scope re-evaluation** (the deferred §7 question from merge-context — now answerable with real substrate data)

---

## 12. Falsification triggers (when to stop and re-plan, not push forward)

Per the "force-skeptical-audit as falsification probe" pattern:

- **Stage A fails** (manifest registration errors, schema rejected by substrate): the kind designs in §4 don't fit Declarum v1.0's protocol. Re-design before continuing.
- **Stage B produces <10 events from kg-factory/docs/plans/**: the pattern-match approach is wrong; the markers I assumed aren't actually present in the corpus. Audit the source files manually before retrying.
- **Idempotency fails (Stage B re-run produces dup events)**: state tracking is broken; fix before Stages C–E (otherwise the bug compounds across studios).
- **Provenance audit fails (audit_anchor points to wrong location)**: the parsers are mis-extracting structure; halt and fix before Stage F mass-runs.
- **Transcript allowlist leaks (events emitted for non-allowlisted projects)**: privacy failure. Halt immediately. Wipe affected events from events.db (acceptable since they shouldn't exist), fix allowlist enforcement, re-run from scratch.

If any falsifier triggers, the appropriate response is to update merge-context §9 with the new state and ping the architect — not to "fix and continue silently."
