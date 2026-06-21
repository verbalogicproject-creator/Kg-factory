# Build Plan — Recursive Graph v0.1.1 Punch List

```yaml
plan:
  id: recursive-graph-v0.1.1
  date: 2026-06-21
  author: Opus 4.7 (kg-factory session)
  origin: scientifix-council verdict 2026-06-21 (5-agent dispatch on formalization)
  shape: gap_closure  # not architectural rewrite — code is ~80% built
  source_doc: docs/plans/recursive-graph-composition-formalization-2026-06-21.md
  council_inputs:
    - convergent_resolutions: 4 (≥2-agent agreement)
    - critical_from_red_team: 3
    - high_value_singles: 3
  total_tasks: 10
  estimated_build: 2-3 focused days
  blocking: none
  acceptance_summary: |
    All P0/P1 tasks complete = formalization claims match implementation behavior.
    Specifically: round-trip safety verified; cross-file cycles impossible; primitive
    catalog empirically validated; stack-overflow + RAM-exhaustion + data-loss removed.

format_note: |
  Hybrid YAML + Markdown by intent (per architect decision 2026-06-21):
  - YAML for: id, priority, votes, file paths, line ranges, estimated_loc,
    acceptance criteria, verify commands, dependencies, status.
  - Markdown for: section headers (scannability), WHY paragraphs (reasoning).
  - Pattern: every task is a structured record + one prose explanation.
```

---

## P0 — Convergent resolutions (≥2 council agents independently proposed; ship as one unit)

### T01: Cross-file cycle guard in `drillInto()`

```yaml
id: T01
priority: P0
votes: [adversarial, data_grounding, red_team, steelman]  # 4/5 — strongest convergence
files: [modules/agentic-studio/src/studio.tsx]
lines: 248-278
estimated_loc: 5-10
estimated_time: 30min
dependencies: []
status: pending
acceptance:
  - drillInto refuses to push a NavFrame if resolved path already in navStack
  - rejection emits SAG event: agentic_studio.drill_cycle_blocked
  - user sees structured toast: "cycle detected: A → B → A"
verify:
  test_input: |
    Create test fixture: A.skill.md with ref: ./B.skill.md
                        B.skill.md with ref: ./A.skill.md
    Open A in studio → drill into B → drill into A.
  expected: |
    Second drill triggers error path; navStack stays at depth 2; no infinite loop.
sag_event_added:
  kind: agentic_studio.drill_cycle_blocked
  payload_schema:
    cycle_path: {type: list, required: true}
    blocked_at: {type: string, required: true}
```

**Why P0:** 4-of-5 agents converged on this; current behavior is an exploitable infinite drill-in that takes down the WebView. Smallest fix in the punch list, highest agreement.

---

### T02: Vitest round-trip fixture on all 4 templates

```yaml
id: T02
priority: P0
votes: [adversarial, data_grounding, red_team]  # 3/5
files:
  new: [modules/agentic-studio/src/agent-md/round-trip.test.ts]
  read: [modules/agentic-studio/templates/*.agent.md]
estimated_loc: 60-80
estimated_time: 2h
dependencies: []
status: pending
acceptance:
  - for each template in modules/agentic-studio/templates/:
      - parse → serialize({preserveSource: true}) → bytes equal original (modulo \n EOF)
      - parse → serialize → parse → structural equal to first parse
  - test runs in Termux Node.js (no proot, no native deps beyond installed)
  - failures print byte diff with location markers
verify:
  command: cd modules/agentic-studio && npm test -- round-trip
  expected_pass: 4 templates × 2 assertions = 8 green
  failure_actions:
    - if YAML CST drift: tighten serialize.ts emit config
    - if body whitespace: spec amendment to define normalization scope
    - if mermaid block: T05 (mermaid heuristic fix) becomes P0 dependency
known_failure_modes:
  - yaml comments containing --- corrupt CST round-trip
  - block scalar chomping indicators (|-, >-) re-emit with subtle differences
  - body with trailing blank lines lost via /\s+$/ regex
```

**Why P0:** Round-trip safety is the load-bearing claim of "graph IS file." It's asserted in 3 places in the formalization, in zero tests in the repo. Council called this the *most dangerous unproven assumption*.

---

### T03: Forth-test primitive minimization (decompose-or-eliminate)

```yaml
id: T03
priority: P0
votes: [adversarial, data_grounding, outside_the_box, steelman]  # 4/5
files:
  modify: [docs/architecture/agent-md-format.md, docs/architecture/agent-md-format.schema.json, modules/agentic-studio/src/agent-md/types.ts]
  read: [modules/agentic-studio/templates/*.agent.md]
estimated_loc: 0-40 (depends on how many primitives collapse)
estimated_time: 3-4h
dependencies: []
status: pending
acceptance:
  - for EACH of the 16 candidate primitive types:
      - attempt to express it using only the OTHER 15 + edge attributes
      - if expressible: mark candidate for ELIMINATION
      - if not expressible: mark VERIFIED as primitive
  - output: docs/architecture/primitive-minimization-2026-06-21.md
    with one row per type, columns: expressible_via, verdict, removal_pr
  - prediction (from Outside-the-Box): 16 collapses to 10-11
candidates_pre_flagged:
  - hard-gate: likely edge attribute (edge.kind already supports "gates")
  - cost-ceiling: likely property of model node
  - effort: likely property of model node
  - review-gate: likely subagent-dispatch + validator pair
  - memory: speculative, no day-one template uses it
verify:
  - schema bump: kg-factory/1.1 reflects new (smaller) PrimitiveType enum
  - all 4 existing templates re-validate against the smaller schema
  - no template requires a type that was eliminated
```

**Why P0:** 4-of-5 convergence + format-version cost compounds. Each cycle that ships with dead types makes the eventual minimization a breaking change. Doing it now while the catalog is fresh is ~3x cheaper than later.

---

### T04: Nav-stack hard depth cap + lazy `_document` eviction

```yaml
id: T04
priority: P0
votes: [data_grounding, red_team]  # 2/5
files: [modules/agentic-studio/src/studio.tsx]
lines: 99 (navStack state), 248-278 (drillInto)
estimated_loc: 20-30
estimated_time: 1h
dependencies: []
status: pending
acceptance:
  - MAX_NAV_DEPTH constant = 6 (or 5; pick after T03)
  - drillInto refuses push when navStack.length >= MAX_NAV_DEPTH
  - non-current NavFrames drop _document field; only {path, frontmatter, body, mermaid} retained
  - re-parse on demand when frame becomes current (slice(0, -1) back-navigation)
verify:
  manual_test: |
    Open agent with 4-level deep refs; drill to depth 5; depth 6 = blocked with toast.
  memory_test: |
    Open chrome://memory in Hub WebView before/after deep drill;
    expect <2× growth (was unbounded).
acceptance_for_android:
  - test on Termux Hub during real session
  - no WebView crash at depth 5 under realistic template load
```

**Why P0:** Red Team flagged this as the second-most-likely-to-trigger failure (after T01); the 12GB Termux device tolerates current code, but each deep drill keeps full `ParsedAgentMd` × N frames live, plus the YAML CST is the heaviest object. Phantom-Process-Killer-friendly memory hygiene.

---

## P1 — Critical singletons (not convergent, but high blast-radius from Red Team)

### T05: Replace recursive DFS in `parse.ts` with iterative Kahn's algorithm

```yaml
id: T05
priority: P1
votes: [red_team]  # 1/5 — but flagged as WEAKEST LINK
files: [modules/agentic-studio/src/agent-md/parse.ts]
lines: 119-138 (detectCycle function)
estimated_loc: 25-35 (delete recursive impl, add iterative)
estimated_time: 2h
dependencies: []
status: pending
acceptance:
  - cycle detection no longer recursive; iterative Kahn's topo-sort via in-degree queue
  - O(V+E) time, O(V) space; zero stack frame growth
  - parse() rejects graphs with > 200 nodes with AgentMdParseError ("too_many_nodes")
  - existing DFS test cases (intra-file cycles) still pass
verify:
  unit_test_add: |
    parse(synthetic_graph_with_500_chained_nodes) → throws AgentMdParseError,
    NOT RangeError (was: RangeError: Maximum call stack size exceeded)
  benchmark_assert: |
    parse(30_node_template) completes < 50ms on Snapdragon-class CPU
    (was: 200-800ms via O(N²) path-array copying)
attack_closed:
  - hand-authored adversarial .agent.md with 1000-node chain
  - editor-constructed near-cycle at depth 10+ with fan-out
```

**Why P1 (despite single vote):** Red Team explicitly named this the WEAKEST LINK — runs on every file load, recursive on V8/Hermes WebView with low stack ceiling, O(N²) path-copy. A future template with 30+ chained nodes triggers visible UI freeze on this device.

---

### T06: Atomic file write via temp + rename

```yaml
id: T06
priority: P1
votes: [red_team]  # 1/5 — data loss risk
files: [backend/agentic_studio.py]
lines: write_template_text handler (currently calls candidate.write_text directly)
estimated_loc: 5-10
estimated_time: 30min
dependencies: []
status: pending
acceptance:
  - write path: tmp = candidate.with_suffix('.md.tmp'); tmp.write_text(...); tmp.rename(candidate)
  - rename() is atomic on same filesystem (Linux/Android Bionic confirmed)
  - kill-mid-write leaves either old file intact OR new file complete, never partial
  - tmp file cleaned up if write succeeds but rename fails (try/except + os.unlink)
verify:
  manual_test: |
    Patch backend with `time.sleep(0.5)` between tmp write and rename;
    in another terminal, send SIGKILL to backend mid-write;
    confirm original .agent.md file still parses (vs. truncated and unloadable).
trigger_scenarios:
  - Phantom Process Killer culling backend mid-export
  - Termux session backgrounded → OS reclaims memory → backend killed
  - User force-quits Hub while save in flight
```

**Why P1:** Termux's Phantom Process Killer is a *known* daily-occurrence event in the architect's environment (per memory + session-handoff primer). Non-atomic write + PPK = .agent.md file corruption, manual recovery from git. Five-line fix prevents the worst data-loss mode.

---

### T07: Schema drift CI gate

```yaml
id: T07
priority: P1
votes: [red_team]
files:
  modify: [modules/agentic-studio/src/agent-md/schema.ts]
  new: [modules/agentic-studio/src/agent-md/schema-sync.test.ts]
  read: [docs/architecture/agent-md-format.schema.json]
estimated_loc: 30 (new test) + 5 (delete misleading comment)
estimated_time: 1h
dependencies: []
status: pending
acceptance:
  - vitest assertion: deepEqual(JSON.parse(canonical_json), AGENT_MD_SCHEMA)
  - canonical = docs/architecture/agent-md-format.schema.json
  - mirror = modules/agentic-studio/src/agent-md/schema.ts AGENT_MD_SCHEMA constant
  - test runs in npm run build / tsc --noEmit pipeline
  - misleading comment in schema.ts (lines 8-15 claiming auto-assertion exists) DELETED
verify:
  - deliberately modify one field in canonical .json; npm test fails with diff
  - revert; test passes
followup_optional:
  - eliminate the duplication entirely by Vite-importing the JSON as the source
  - leave deferred unless schema-touching becomes frequent
```

**Why P1:** The TS schema and JSON schema are currently hand-synced. The schema.ts comment LIES about an auto-sync mechanism that doesn't exist. Any future field addition to one side that misses the other creates a class of files that pass one validator and fail the other. Silent at dev time, explosive at user-touch time.

---

## P2 — High-value singles (small fix, large UX clarity)

### T08: `leafPrimitive` discriminant on `ParsedAgentMd`

```yaml
id: T08
priority: P2
votes: [steelman]
files: [modules/agentic-studio/src/agent-md/types.ts, parse.ts, canvas/PrimitiveNode.tsx]
estimated_loc: 15
estimated_time: 45min
dependencies: []
status: pending
acceptance:
  - parse() computes leafPrimitive: boolean as: graph.nodes.length === 0 && graph.edges.length === 0
  - added to ParsedAgentMd type; not added to JSON Schema (round-trip preserved)
  - AgentTemplateCanvas uses leafPrimitive to decide drill-in affordance render
  - ref nodes pointing to leaf primitives show NO drill-in cursor (visual signal)
verify:
  - leaf .skill.md (no graph block) → leafPrimitive=true → ref node grayed out
  - composite .skill.md (has graph block) → leafPrimitive=false → ref node clickable
```

**Why P2:** Resolves the silent "is this ref a primitive or composite?" ambiguity that Steelman flagged as a Weak Formulation 2 (composite/primitive type polymorphism). Closes a UX confusion without touching the schema.

---

### T09: 3-agent ARIA decomposition exercise (proves T03 results)

```yaml
id: T09
priority: P0  # ties T03's empirical validity
votes: [data_grounding, steelman]
files:
  new: [docs/research/aria-agent-decomposition-2026-06-21.md]
estimated_loc: 0 (research output, not code)
estimated_time: 4-6h
dependencies: [T03 (informs which primitives to test against)]
status: pending
acceptance:
  - pick 3 structurally-distinct ARIA agents from /su voice OS
  - for each: express in kg-factory/1.1 format using only the post-T03 primitive set
  - record: primitives_used, primitives_missing (would need 17th type), primitives_unused
  - output table: agent_name × primitive_type → used | unused | missing
verify:
  empirical_claim: |
    If any decomposition requires a NEW primitive type not in the catalog,
    T03 verdict needs revision (catalog too small).
    If ALL decompositions never use 3+ primitives in the catalog,
    those 3 are speculative and should be removed.
methodology:
  - prefer ARIA agents over kg-factory agents (richer behavioral surface)
  - decompose without referring to the catalog first (avoid catalog-bias)
  - compare against catalog only after decomposition complete
```

**Why P0 (despite P2 designation in Red Team scope):** This is the *empirical* falsification of T03's Forth test predictions. Without it, T03 is reasoning; with it, T03 is evidence. Steelman's MVB names this as a 2-week-MVB requirement.

---

### T10: Claude Code loads round-tripped file (Layer 1 alignment verification)

```yaml
id: T10
priority: P0  # smallest test, largest claim being verified
votes: [steelman]
files:
  new: [scripts/verify-claude-code-load.sh OR docs/verification/claude-code-load-2026-06-21.md]
estimated_loc: 0 (verification artifact, not code)
estimated_time: 15min
dependencies: [T02 (round-trip fixture must pass first)]
status: pending
acceptance:
  - take one round-tripped .agent.md from templates/
  - cp to ~/.claude/agents/test-roundtrip.md
  - invoke Claude Code: /agents
  - observe: agent appears in list without parse error
  - observe: invoking the agent uses Layer 1 system prompt verbatim
verify:
  positive_test: |
    Round-tripped file loads as functional Claude Code subagent.
    Layer 1 fields (name, description, tools, model) all respected.
    Layer 2 (graph_format, graph) ignored gracefully (additionalProperties: true).
  negative_test: |
    Deliberately corrupt one Layer 1 field (e.g., name with spaces);
    confirm Claude Code surfaces the error rather than silently mis-parsing.
```

**Why P0:** This is the *single most important falsification test* in the punch list. The entire "standalone-loadable" claim from the formalization either holds or doesn't. 15-minute test that converts the largest unverified architectural claim into a mechanical fact. Steelman MVB names this as a 10-minute-test that proves the Layer 1 contract.

---

## Summary table (scan-from-cold)

```yaml
tasks:
  - {id: T01, priority: P0, votes: 4, loc: 5-10,  time: 30m, blocking: false, depends: []}
  - {id: T02, priority: P0, votes: 3, loc: 60-80, time: 2h,  blocking: false, depends: []}
  - {id: T03, priority: P0, votes: 4, loc: 0-40,  time: 3-4h, blocking: false, depends: []}
  - {id: T04, priority: P0, votes: 2, loc: 20-30, time: 1h,  blocking: false, depends: []}
  - {id: T05, priority: P1, votes: 1, loc: 25-35, time: 2h,  blocking: false, depends: []}
  - {id: T06, priority: P1, votes: 1, loc: 5-10,  time: 30m, blocking: false, depends: []}
  - {id: T07, priority: P1, votes: 1, loc: 30-35, time: 1h,  blocking: false, depends: []}
  - {id: T08, priority: P2, votes: 1, loc: 15,    time: 45m, blocking: false, depends: []}
  - {id: T09, priority: P0, votes: 2, loc: 0,     time: 4-6h, blocking: false, depends: [T03]}
  - {id: T10, priority: P0, votes: 1, loc: 0,     time: 15m, blocking: false, depends: [T02]}

totals:
  files_touched: ~8
  lines_changed_estimate: 160-285
  time_estimate: 14-18h focused (~2 build days)
  p0_count: 6
  p1_count: 3
  p2_count: 1
  parallel_groups:
    group_a_independent: [T01, T02, T03, T04, T05, T06, T07, T08]
    group_b_depends_on_a: [T09, T10]
```

---

## Build sequence (recommended order; honors dependencies + risk-first ordering)

```yaml
sequence:
  - stage: 1
    name: Safety-net + verification harness first
    parallel: [T05, T06, T07]
    rationale: |
      Critical-risk fixes (stack overflow, data loss, schema drift) go first.
      Each is independent. ~3.5h aggregate; 1h if truly parallel.
  - stage: 2
    name: Convergent-resolution P0 batch
    parallel: [T01, T02, T04]
    rationale: |
      4-agent + 3-agent + 2-agent resolutions; no dependencies.
      T02 unlocks T10. ~3.5h aggregate.
  - stage: 3
    name: Primitive minimization (catalog-shaping)
    serial: [T03, T09]
    rationale: |
      T03 produces hypothesis (Forth-test results).
      T09 falsifies/confirms via real ARIA decomposition.
      Order matters: T03 informs which primitives T09 tests against.
      Combined: ~7-10h.
  - stage: 4
    name: UX polish + falsification tests
    parallel: [T08, T10]
    rationale: |
      T08 closes the primitive/composite drill-in ambiguity.
      T10 (after T02 passes) proves Layer 1 alignment end-to-end.
      ~1h aggregate.

closeout:
  - bump format version: kg-factory/1.0 → kg-factory/1.1
  - update formalization doc: add "Status: v0.1.1 — 10/10 tasks complete" header
  - emit completion note: docs/plans/recursive-graph-v0.1.1-completion-{date}.md
  - update merge-context (or write new) reflecting recursive-graph status flip
    from "designed but unbuilt" → "v0.1.1 shipped"
```

---

## Stop-condition (mechanical, all 4 must hold)

```yaml
stop_condition:
  - all_p0_p1_tasks: status=completed (9 of 10 tasks)
  - round_trip_fixture: |
      cd modules/agentic-studio && npm test -- round-trip
      → 4 templates × 2 assertions = 8 green
  - primitive_decomposition: |
      docs/research/aria-agent-decomposition-2026-06-21.md exists
      with table showing: 3 ARIA agents × N primitive types → used/unused/missing
  - claude_code_load: |
      ~/.claude/agents/test-roundtrip.md loads in Claude Code
      → invokable via /agents; Layer 1 fields honored verbatim
  - empirical_primitive_count: |
      kg-factory/1.1 schema has N primitives where N reflects T03+T09 results
      (predicted: 10-11; falsifiable: could be 8 or could be 17)

if_all_hold:
  next_action: |
    Move recursive-graph from "designed" to "v0.1.1 shipped" in merge-context.
    Decide next: Stage-2 (write path / canvas mutation) OR pivot to extractor C-D-E
    completion-completion (substrate enrichment) OR Aria-core voice loop (Stage 3).

if_any_fails:
  next_action: |
    Update formalization doc with the specific falsification finding.
    Council re-run on the failure: /scientifix on what was newly learned.
    Do NOT silently work around; honor the falsifier per merge-context §12 pattern.
```

---

## References

```yaml
references:
  council_verdict_source: this conversation, 2026-06-21 (5-agent dispatch)
  formalization_doc: docs/plans/recursive-graph-composition-formalization-2026-06-16.md
  current_implementation:
    - modules/agentic-studio/src/agent-md/{parse,serialize,schema,types}.ts
    - modules/agentic-studio/src/studio.tsx
    - modules/agentic-studio/src/canvas/{AgentTemplateCanvas,PrimitiveNode}.tsx
    - modules/agentic-studio/src/sag-adapter/manifest.ts
    - docs/architecture/agent-md-format.{md,schema.json}
  spec_alignments:
    - claude_code_subagents: https://code.claude.com/docs/en/sub-agents
    - okf_v0.1_google: https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md
  big_picture_context: docs/plans/big-picture-progress-report-2026-06-21.md §6 (recursive-graph)
  merge_context: ~/eyal-stack/merge-context-2026-06-21.md
  predecessor_plans:
    - build-plan-extractor-2026-06-21.md (extractor merge thesis)
    - build-plan-case-study-sequencer-2026-06-20.md (CS2)
```

---

## Plan meta

```yaml
meta:
  authority_chain: |
    Council verdict 2026-06-21 (Opus-coordinator synthesis of 5 parallel agents) →
    architect-approved punch list framing → this plan documents the 10 tasks.
    Architect approval still pending for individual task priorities.
  failure_mode_if_abandoned: |
    Recursive-graph code stays at ~80% with documented gaps. No data is lost.
    The formalization doc would need a "Status: gaps documented but unaddressed"
    addendum so future-architect knows the punch list exists.
  format_meta: |
    Markdown-YAML hybrid per architect request. YAML for everything addressable
    (per merge-context §9.2 + YAML-density observation from handoff studio:
    179 events per YAML primer vs 2 per MD handoff). MD for headings + WHY paragraphs.
    Token density estimated ~2-3x higher than pure-prose plan of equivalent depth.
```
