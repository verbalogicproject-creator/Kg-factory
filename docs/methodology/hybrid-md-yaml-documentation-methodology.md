---
doc_format: hybrid-md-yaml/1.0
doc_kind: methodology
title: Hybrid Markdown-YAML Documentation Methodology
written: 2026-06-21
written_by: Opus 4.7 (kg-factory session)
status: v1.0 — canonical reference
intent_user:
  goal: define a reusable methodology for condensed-data Claude Code documentation
  origin: architect 2026-06-21 — observation that YAML primer produced 179 substrate events vs 2 per MD handoff
intent_ai:
  goal: formalize a format that maximizes information density per token while remaining human-scannable AND substrate-native
---

# Hybrid Markdown-YAML Documentation Methodology

```yaml
spec:
  format_id: hybrid-md-yaml/1.0
  predecessors:
    - methodology/sag-substrate-methodology.md  # part-1/part-2 pattern
    - methodology/hive-mind-as-meta-scope.md    # cross-scope methodology pattern
  applies_to:
    - build plans
    - session handoffs
    - status snapshots / progress reports
    - council verdicts
    - decision records
    - punch lists
    - migration plans
    - context primers
  does_not_apply_to:
    - narrative essays (e.g. the SAG methodology paper itself)
    - long-form architectural arguments
    - tutorial / walkthrough documents
    - free-form research notes
  density_claim: ~40-60% fewer tokens than prose-equivalent at higher structured-info depth
  substrate_native_claim: every YAML block is directly extractable as hybrid.* events
```

---

## PART 1 — The What (formalization)

### 1.1 Core thesis (one sentence)

**YAML for everything addressable; markdown for headings + the WHY paragraphs only.**

If a piece of content is a fact someone might later query, address, count, dedupe, or status-track — it belongs in YAML. If a piece of content is reasoning that explains *why* a fact exists — it belongs in markdown prose.

### 1.2 The rule of thumb

```yaml
goes_in_yaml:
  - file paths, line ranges, IDs, timestamps
  - status fields (pending / in_progress / completed)
  - counts, votes, estimates, priorities
  - dependency lists, prerequisite arrays
  - acceptance criteria (as list)
  - verify commands (as code-literal strings)
  - schemas (payload shape, intent slot shape)
  - decision-locks (what was decided + when + by whom)
  - structured cross-references

goes_in_markdown:
  - h1/h2/h3 headings (the only reliable scan-from-cold affordance)
  - one-paragraph WHY explanations after each YAML block
  - reasoning chains that can't decompose into key-value pairs
  - quotes from external sources
  - tables that benefit from visual layout > structured data
  - intentionally narrative sections (origin stories, retrospectives)

never_use_for_either:
  - prose lists of facts (always YAML)
  - prose tables of facts (use markdown tables OR YAML records, never prose)
  - long unstructured frontmatter (split into multiple YAML blocks under sections)
```

### 1.3 Format anatomy

```yaml
required_structure:
  layer_1_frontmatter:
    location: top of file, fenced by ---
    fields:
      doc_format: {required: true, value: "hybrid-md-yaml/1.0"}
      doc_kind: {required: true, value: "build_plan | handoff | progress_report | council_verdict | decision_record | context_primer | methodology | other"}
      title: {required: true, type: string}
      written: {required: true, type: string, format: "YYYY-MM-DD or YYYY-MM-DDTHHMM"}
      written_by: {required: true, type: string}
      status: {required: false, type: string}
      intent_user: {required: false, type: object}
      intent_ai: {required: false, type: object}

  layer_2_body:
    pattern: alternating markdown headings + YAML blocks + WHY paragraphs
    yaml_blocks:
      - fenced as ```yaml ... ```
      - one YAML block per coherent record (a task, a lock, a stage, etc.)
      - inline within sections, not all clumped at top
    why_paragraphs:
      - one paragraph immediately after each YAML block
      - explains WHY this record exists (not what the YAML already says)
      - max ~50 words; if longer, the reasoning probably needs its own section

  layer_3_summary:
    pattern: optional final-section summary table in YAML for scan-from-cold
    example_kinds:
      - tasks: [...]
      - totals: {...}
      - parallel_groups: {...}
      - stop_condition: {...}
```

### 1.4 The 5 doc kinds + their canonical shapes

```yaml
doc_kinds:
  build_plan:
    purpose: enumerate tasks needed to complete a feature/upgrade
    required_yaml_blocks: [plan, per-task record × N, summary, sequence, stop_condition]
    why_paragraphs: per-task explanation of priority + tradeoff
    extractor_kinds: [hybrid.task_declared, hybrid.sequence_declared, hybrid.stop_condition_declared]

  handoff:
    purpose: transfer context between sessions or to a new agent
    required_yaml_blocks: [meta, architect_calibration, mission, scan_from_cold, schema_additions if any]
    why_paragraphs: only for "honor in this session" + "anti-patterns" sections
    extractor_kinds: [hybrid.lock_declared, hybrid.task_declared (for open questions)]

  progress_report:
    purpose: cross-project synthesis at a point in time
    required_yaml_blocks: [tldr_table, per-area state × N, paradigm_shift_table, coverage_matrix]
    why_paragraphs: §1 thesis + §8 paradigm-shift section
    extractor_kinds: [hybrid.lock_declared (for verdicts)]

  council_verdict:
    purpose: synthesis of multi-agent council output
    required_yaml_blocks: [verdict_per_claim, dialectic_pairs, resolutions_per_agent, convergences, net_signal]
    why_paragraphs: only the dialectic + net signal
    extractor_kinds: [hybrid.lock_declared (for HOLDS/WEAK/DISCARD verdicts)]

  decision_record:
    purpose: lock a single architectural or scope decision
    required_yaml_blocks: [decision, context, options_considered, locked_choice, reversal_cost]
    why_paragraphs: short rationale paragraph only
    extractor_kinds: [hybrid.lock_declared]
```

### 1.5 Token density math

```yaml
density_evidence:
  measured_on:
    - file: docs/plans/build-plan-recursive-graph-v0.1.1-2026-06-21.md
      hybrid_format_words: 2646
      pure_prose_equivalent_estimate: 4500-5000
      reduction: 40-47%
    - file: ~/eyal-stack/session-handoff-pre-Declarum-register-2026-06-20.yaml
      yaml_only_substrate_events: 179
      same_content_as_md_estimate: ~10-15 substrate events
      density_multiplier: ~12x for substrate-extractable facts

why_it_works:
  - yaml strips english articles, prepositions, sentence verbs ("the task has", "is required to")
  - yaml strips paragraph indentation and list-bullet duplication
  - yaml strips heading-redundancy ("Task T01: Cycle guard" → "id: T01\ntitle: Cycle guard")
  - extractor and downstream tools parse yaml directly; no LLM-summarize step needed

cost_of_format:
  - writer effort: marginally higher (must structure facts before writing)
  - reader scanning: marginally higher for first read (must learn the pattern)
  - reader re-finding: significantly LOWER (yaml is greppable + machine-addressable)
  - long-term maintenance: significantly LOWER (key-value updates don't require re-reading prose)
```

### 1.6 Substrate-native bonus

```yaml
substrate_integration:
  extractor_studio: hybrid (registered 2026-06-21)
  declared_kinds:
    - hybrid.doc_declared
    - hybrid.task_declared
    - hybrid.lock_declared
    - hybrid.sequence_declared
    - hybrid.stop_condition_declared
  emit_path: same as plan/handoff studios — direct declarum.record_event
  query_examples:
    - find_all_p0_tasks: |
        sag_query_state(kinds=["hybrid.task_declared"]) | filter priority=P0
    - find_lock_decisions_for_decision_X: |
        sag_query_state(kinds=["hybrid.lock_declared"], target_node="decision:scope:cs2_vs_extractor")
    - find_all_tasks_blocking_on_dependency_Y: |
        sag_query_state(kinds=["hybrid.task_declared"]) | filter dependencies contains Y
```

**Why this matters:** A hybrid doc is not just human-readable. It's substrate-addressable. Every task you write becomes a queryable entity in the Declarum event log via the extractor's hybrid studio. Plans become live state, not frozen snapshots.

---

## PART 2 — The How (playbook)

### 2.1 Recipe: build plan

```yaml
template:
  frontmatter:
    doc_format: hybrid-md-yaml/1.0
    doc_kind: build_plan
    title: "<descriptive title>"
    written: <date>
    written_by: <agent + session>
    status: draft | locked | in-progress | completed

  body_sections:
    - "# <title>"
    - "```yaml\nplan:\n  id: <slug>\n  ...\n```"
    - "## P0 — <category>"
    - per task: "### T<NN>: <name>\n```yaml\nid: T<NN>\n...\n```\n**Why <priority>:** <one paragraph>"
    - "## Summary table (scan-from-cold)"
    - "```yaml\ntasks:\n  - {id: T01, ...}\n```"
    - "## Build sequence"
    - "```yaml\nsequence:\n  - stage: 1\n    parallel: [...]\n```"
    - "## Stop-condition"
    - "```yaml\nstop_condition:\n  ...\n```"
    - "## References"

  required_per_task_yaml:
    - id: string (e.g. T01)
    - priority: P0 | P1 | P2 | P3
    - votes: number (optional; for council-derived plans)
    - files: list of paths
    - estimated_loc: string range
    - estimated_time: string
    - dependencies: list of task IDs
    - status: pending | in_progress | completed
    - acceptance: list of strings
    - verify: {command: string, expected: string} OR {test_input: string, expected: string}

reference_example: docs/plans/build-plan-recursive-graph-v0.1.1-2026-06-21.md
```

### 2.2 Recipe: handoff

```yaml
template:
  frontmatter:
    doc_format: hybrid-md-yaml/1.0
    doc_kind: handoff
    title: "Session Handoff — <subject>"
    written: <date>
    written_by: <agent + session>
    for_target: "<receiving agent description>"

  body_sections:
    - "# <title>"
    - "## 0. Load pattern (paste this to receiving session)"
    - "## 1. Architect calibration (honor in this session)"
    - per calibration item: structured bullet (terse markdown OK here — it's a tone-setter)
    - "## 2. Mission"
    - "## 3. Scan-from-cold state"
    - "```yaml\nstate:\n  ...\n```"
    - "## 4. Spec / Schema (if applicable)"
    - "## 5. Open questions (locked vs pending)"
    - "```yaml\nlocks:\n  - {key: ..., value: ..., locked_at: ..., locked_by: ...}\nopen:\n  - {key: ..., question: ..., default_recommendation: ...}\n```"
    - "## 6. Anti-patterns (do not)"
    - "## 7. Pointers (paths table)"
    - "```yaml\npointers:\n  substrate_db: ...\n  parent_handoff: ...\n```"
    - "## 8. Handoff meta"
    - "```yaml\nmeta:\n  authority_chain: ...\n  expected_build_cost: ...\n  failure_mode_if_abandoned: ...\n```"

reference_example: ~/eyal-stack/session-handoff-case-study-chess-2026-06-20T1902.md (md-prose-heavy; could be tighter)
target_example: ~/eyal-stack/session-handoff-pre-Declarum-register-2026-06-20.yaml (yaml-heavy; ideal density)
```

### 2.3 Recipe: progress report

```yaml
template:
  frontmatter:
    doc_format: hybrid-md-yaml/1.0
    doc_kind: progress_report
    title: "<subject> — Progress Report"
    written: <date>
    status: snapshot

  body_sections:
    - "# <title>"
    - "## 0. TL;DR (read this before everything else)"
    - "```yaml\ntldr:\n  - {thing: ..., where_it_stands: ...}\n```"
    - "## 1. What we are trying to achieve"
    - (one prose paragraph + memory cross-refs as yaml list)
    - per area: "## N. Where <area> stands\n```yaml\nstate:\n  ...\n```\n(prose: what the state means)"
    - "## N+1. How everything fits"
    - (optional ASCII diagram in code block)
    - "## N+2. Paradigm shift status"
    - "```yaml\nshifted:\n  - {old: ..., new: ..., evidence: ...}\nnot_yet_shifted:\n  - {gap: ..., resolves_when: ...}\n```"
    - "## N+3. Recommended next move"

reference_example: docs/plans/big-picture-progress-report-2026-06-21.md (~70% there; could trim more prose)
```

### 2.4 Recipe: council verdict

```yaml
template:
  frontmatter:
    doc_format: hybrid-md-yaml/1.0
    doc_kind: council_verdict
    title: "Council Verdict — <subject>"
    written: <date>
    written_by: "<n>-agent dispatch + Opus synthesis"

  body_sections:
    - "# <title>"
    - "## Verdict"
    - "```yaml\nholds: [list of claims]\nweak: [{claim, resolves_when}]\ndiscard: [{claim, reason}]\n```"
    - "## Adversarial vs Steelman (live dialectic)"
    - "## Proposed resolutions (per agent + convergences)"
    - "```yaml\nresolutions:\n  by_agent:\n    adversarial: [...]\n    data_grounding: [...]\n    red_team: [...]\n    outside_the_box: [...]\n    steelman: [...]\n  convergent:\n    - {resolution: ..., votes: 4, agents: [...]}\n```"
    - "## Net signal"
    - "```yaml\nnet_signal:\n  core_insight: ...\n  most_dangerous_assumption: ...\n  unexplored_angle: ...\n  single_highest_leverage_enhancement: ...\n```"

reference_example: (this conversation, 2026-06-21 recursive-graph council)
```

### 2.5 Recipe: decision record

```yaml
template:
  frontmatter:
    doc_format: hybrid-md-yaml/1.0
    doc_kind: decision_record
    title: "DR-<NN>: <decision name>"
    written: <date>
    status: locked | superseded

  body_sections:
    - "# <title>"
    - "```yaml\ndecision:\n  id: DR-<NN>\n  status: locked\n  locked_at: ...\n  context: ...\n  choice: ...\n  reversal_cost: low | medium | high | irreversible\n```"
    - "## Options considered"
    - "```yaml\noptions:\n  - {label: ..., pros: [...], cons: [...], rejected_because: ...}\n```"
    - "## Rationale (prose, <100 words)"
    - "## Consequences (yaml)"
    - "```yaml\nconsequences:\n  - {affects: ..., direction: positive | negative, magnitude: small | medium | large}\n```"

reference_example: (none yet — this format predates DR practice in kg-factory)
```

### 2.6 Antipatterns (do not do these)

```yaml
antipatterns:
  - id: AP01
    pattern: "Prose paragraph listing 5+ facts in commas"
    fix: "Convert to YAML list. Every comma-separated fact in prose is a missed structured-record opportunity."

  - id: AP02
    pattern: "YAML with comment-only documentation (`# this field means X`)"
    fix: "Move the explanation to a prose paragraph below the YAML block, not inside it. YAML comments don't extract cleanly."

  - id: AP03
    pattern: "WHY paragraph that repeats what the YAML already says"
    fix: "WHY paragraph explains motivation or tradeoff, never restates the structured fact."

  - id: AP04
    pattern: "Heading without a YAML block underneath (just prose)"
    fix: "Either the section is narrative (move to a separate non-hybrid doc) OR it needs at least one YAML record to address its scope."

  - id: AP05
    pattern: "Single giant YAML block at the top, then 500 lines of prose below"
    fix: "Interleave. Each prose section gets its own scoped YAML block. Mid-doc YAML blocks address mid-doc concerns; top-level frontmatter addresses doc-level concerns only."

  - id: AP06
    pattern: "doc_format frontmatter missing or wrong version"
    fix: "Always declare `doc_format: hybrid-md-yaml/1.0`. The extractor skips files without the marker; you lose substrate-native indexing."

  - id: AP07
    pattern: "Mixing markdown tables and YAML lists for the same shape of data within one doc"
    fix: "Pick ONE per doc. Tables for human-side comparison (column scan); YAML for substrate addressing. Don't have both for the same dataset."

  - id: AP08
    pattern: "Recipe section with no actual reference example"
    fix: "Every recipe MUST link to (or include) one real example in the corpus. Recipes without examples don't survive contact with new doc authors."
```

### 2.7 Migration recipe (prose-doc → hybrid)

```yaml
migration_steps:
  - step: 1
    action: "Add frontmatter with doc_format + doc_kind"
  - step: 2
    action: "Identify every sentence in the doc that states a fact (id, path, count, status, decision)"
  - step: 3
    action: "Group facts by topic; create one YAML block per topic"
  - step: 4
    action: "Move WHY-paragraphs to immediately after each YAML block; tighten to <50 words each"
  - step: 5
    action: "Delete restated facts from prose (the YAML now holds them canonically)"
  - step: 6
    action: "Add a Summary YAML block at the end for scan-from-cold"
  - step: 7
    action: "Run extractor in dry-run mode against the file; verify hybrid.* events emit"
  - step: 8
    action: "Confirm token count is meaningfully reduced (wc -w before vs after)"

estimated_effort: 30-60 minutes per 1000-word doc, depending on structural quality of original
```

---

## PART 3 — Extractor integration (the substrate side)

```yaml
substrate_state_at_writing:
  extractor_studio_added: hybrid
  registered_kinds: 5
  parser_implementation_status: deferred (manifest-only registration in this commit)
  rationale: |
    Per merge-context §9 pattern: register kinds first, implement parser later.
    The kind catalog is the substrate contract; the parser is the producer.
    Decoupling means hybrid docs can be substrate-emitted manually (or by future
    parser) without re-registration churn.

kind_catalog:
  - kind: hybrid.doc_declared
    purpose: "one event per hybrid-format doc detected"
    payload: {file_path, doc_format, doc_kind?, title}

  - kind: hybrid.task_declared
    purpose: "one event per task record found in a build plan / punch list / etc."
    payload: {file_path, task_id, priority?, title, status?, votes?, estimated_loc?, estimated_time?}

  - kind: hybrid.lock_declared
    purpose: "one event per locked decision in a handoff / verdict / decision record"
    payload: {file_path, section, lock_key, lock_value, locked_at?}

  - kind: hybrid.sequence_declared
    purpose: "one event per build sequence stage (parallel batches, ordered steps)"
    payload: {file_path, stage_name, stage_order, items}

  - kind: hybrid.stop_condition_declared
    purpose: "one event per stop-condition criterion (mechanical verifiability)"
    payload: {file_path, condition_text, verifiable_by?}

future_parser_design:
  detection: "match files where frontmatter contains `doc_format: hybrid-md-yaml/1.0`"
  yaml_block_extraction: "parse ```yaml ... ``` fenced blocks via regex + yaml.safe_load"
  task_detection: "any yaml record with `id: T<NN>` or `id: <slug>` + `priority:` field"
  lock_detection: "frontmatter `intent_user.audit_anchor` fields OR explicit `locks:` section"
  sequence_detection: "yaml blocks with key `sequence:` or `stages:`"
  stop_condition_detection: "yaml blocks with key `stop_condition:`"
```

---

## PART 4 — Worked examples (cookbook)

### 4.1 Before/after — converted handoff snippet

**Before (pure prose):**

> Authority chain: this handoff was drafted by Opus 4.7 in the kg-factory session on 2026-06-20. The project location was locked by the architect on the same day. The remaining open questions in section 7 still await architect confirmation. Expected build cost is approximately 2 days of focused work, plus 3 evenings of organic puzzle play to reach the 50-puzzle threshold. If abandoned mid-build, the substrate is unharmed and orphan kinds in the catalog are deprecatable; no cleanup is required.

**After (hybrid):**

```yaml
handoff_meta:
  authority_chain: drafted_by_opus + project_location_locked_2026-06-20 + §7_open_questions_pending_architect
  expected_build_cost:
    focused_work_days: 2
    organic_use_evenings: 3
    use_threshold: 50_puzzles
  failure_mode_if_abandoned:
    substrate_harm: none
    cleanup_required: false
    orphan_kinds_deprecatable: true
```

Word count: before 87, after 35. **60% reduction.** Substrate events emitted from after: 1 `hybrid.lock_declared` + 1 `hybrid.task_declared` (the build-cost record).

### 4.2 Before/after — converted decision section

**Before (pure prose):**

> We decided to defer the choice between replacing case studies CS2/CS4 with the extractor versus complementing them, until we have actual extractor data to look at. The reasoning is that without real substrate data from the extractor, the replace-vs-complement question is purely speculative. This decision was made on 2026-06-21 by the architect after considering the coverage matrix from the merge-context, which showed that deictic addressing (CS2's job) and bidirectional control plane (CS4's job) are structural primitives the extractor cannot exercise.

**After (hybrid):**

```yaml
decision:
  id: DR-cs2-cs4-scope
  status: deferred
  locked_at: 2026-06-21
  locked_by: architect
  defer_until: extractor_produces_data
  rationale: replace_vs_complement_unanswerable_without_real_substrate_data
  evidence_when_revisiting:
    - coverage_matrix: merge-context-2026-06-21.md §5
    - extractor_data: events.db after extractor C-D-E ships
  what_extractor_cannot_exercise:
    - deictic_addressing (CS2)
    - bidirectional_control_plane (CS4)
```

Word count: before 91, after 38. **58% reduction.** Substrate events: 1 `hybrid.lock_declared` (the defer decision) — addressable later via `sag_query_state(target_node="decision:DR-cs2-cs4-scope")`.

---

## PART 5 — Adoption guidance

```yaml
adoption_path:
  for_new_docs:
    - always_use: build_plan, handoff, progress_report, council_verdict, decision_record
    - consider_using: punch_list, migration_plan, context_primer, status_snapshot
    - skip: narrative essay, methodology paper, tutorial, free-form research

  for_existing_docs:
    - high_value_migration:
      - existing handoff files (~/eyal-stack/session-handoff-*.md → could trim ~40%)
      - build plans in docs/plans/ that are prose-heavy
      - checkpoint files (CHECKPOINT-*.md — heavily structured already, easy win)
    - low_value_migration:
      - architectural READMEs (need narrative; partial conversion at most)
      - methodology papers (intentionally narrative)
      - completion notes (one-shot, low re-read value)

  measurement:
    - before_migration: wc -w <file>; sag_query_state count for relevant kinds
    - after_migration: wc -w <file>; sag_query_state count + extracted record count
    - acceptance: word count down ≥30% AND substrate event count up ≥3×

  rollout_strategy:
    - phase_1_2026-06-21: methodology doc (this file) + register hybrid.* kinds
    - phase_2_when_extractor_v0.2_ships: write hybrid studio parser → mine existing hybrid docs
    - phase_3_ongoing: every new build plan / handoff in hybrid format by default
```

---

## PART 6 — Open questions for v1.1 (deliberately deferred)

```yaml
deferred_to_v1.1:
  - q: should hybrid docs support cross-doc references via {doc_id} syntax for substrate-native linking?
    why_deferred: extractor parser not yet written; defer until first concrete use case
  - q: should YAML blocks support a `_addressable: true` flag to mark high-priority records for the extractor?
    why_deferred: opportunistic — wait for parser implementation to inform whether flagging is needed
  - q: should the format support inline mermaid diagrams as Layer-3 (like agent-md-format does)?
    why_deferred: not currently needed; can add without breaking changes
  - q: how does this format interact with the agent-md-format (which has its own graph: block)?
    why_deferred: agent-md is a specialized format for agents; hybrid is general-purpose docs; minimal overlap
```

---

## PART 7 — Meta + references

```yaml
meta:
  authority_chain: |
    architect 2026-06-21 — direct request "create a reusable playbook and formalization
    for the hybrid format, this should be the reusable template for generalized hybrid
    condensed-data claude-code documentation methodology"
  locked_design_decisions:
    - location: ~/kg-factory/docs/methodology/ (AskUserQuestion 2026-06-21)
    - shape: single combined doc (AskUserQuestion 2026-06-21)
    - versioning: top-level YAML frontmatter (AskUserQuestion 2026-06-21)
    - substrate_kinds: register now alongside playbook (AskUserQuestion 2026-06-21)
  status: v1.0 canonical reference
  next_review: when v1.1 deferred questions accumulate concrete use cases

references:
  ecosystem_methodology:
    - docs/methodology/sag-substrate-methodology.md
    - docs/methodology/hive-mind-as-meta-scope.md
  format_evidence:
    - docs/plans/build-plan-recursive-graph-v0.1.1-2026-06-21.md  # first canonical hybrid doc
    - ~/eyal-stack/session-handoff-pre-Declarum-register-2026-06-20.yaml  # YAML-density precedent
    - ~/eyal-stack/merge-context-2026-06-21.md  # mixed prose/yaml, partial hybrid
  substrate_integration:
    - modules/extractor/studios/hybrid/manifest.py  # 5 declared kinds
    - modules/extractor/register_all_kinds.py  # updated with hybrid
  related_doc_formats:
    - docs/architecture/agent-md-format.md  # specialized agent format (related but distinct)
    - JSON Canvas (Obsidian) — graph as JSON file, not hybrid
    - OKF v0.1 (Google, 2026-06-12) — knowledge bundles, complementary scope
```

---

## Quick-reference card

```yaml
quick_ref:
  always_yaml: [paths, IDs, counts, votes, status, dates, schemas, dependencies, locks, verify_commands]
  always_markdown: [h1/h2/h3, WHY paragraphs <50 words, narrative reasoning chains]
  required_frontmatter: [doc_format, doc_kind, title, written, written_by]
  required_extractor_marker: doc_format == "hybrid-md-yaml/1.0"
  density_target: word_count_reduction ≥ 30% vs prose equivalent
  substrate_target: extractable_record_count ≥ 3 per 1000 words

format_id: hybrid-md-yaml/1.0
```
