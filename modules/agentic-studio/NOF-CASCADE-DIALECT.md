# NOF Cascade-Dialect Specification

This document specifies the **cascade dialect** of the NOF (Node-Orchestration Format) workflow
language as adopted in Cascade v0.3.4. NOF is a Markdown-embedded, human-readable format for
describing multi-agent workflows; the cascade dialect extends and constrains the base format for
use in Cascade's Agent-tool dispatch environment.

**Scope of this document:** All versions of `nof/1.0` (the v0.3.4 base) and the reserved
`nof/1.1` (planned for v0.5.0 cross-orchestrator use). This document does NOT cover the
`nlke` dialect used in the gemini-sdk project; that is a sibling dialect with a separate spec.

**Author trail:** v0.3.4 Track G — three sub-tasks, one document:
- **G1a** authored §1 (Overview), §2 (Format Version), §3 (Frontmatter Schema), §6 (Routing
  Rules Grammar) — this task.
- **G1b** authors §4 (State Schema Conventions) and §5 (Accumulator Reducer Semantics).
- **G1c** authors §7 (Topology Mermaid Conventions) and §8 (Workload-Dict Parser Specification).

Readers editing the spec: honor section-header verbatim contracts so G1b/G1c output can be
appended without merge conflicts.

---

## 1. Overview

### 1.1 What is NOF?

NOF (Node-Orchestration Format) is a Markdown-embedded format for describing multi-agent
workflows. A `.nof.md` file is a valid GitHub-rendered Markdown document AND a parseable
workflow descriptor. This dual nature is intentional: the format is authored by humans,
reviewed by humans, committed to version control, and parsed by machine.

NOF is **not** a programming language in the traditional sense. The `## Agent Nodes` code
blocks contain what the spec calls "hybrid pseudocode" — structured enough that the runner can
extract dispatch parameters mechanically, but written in a style a human reviewer can read
without running anything. Python syntax is used because it is familiar, not because the blocks
are ever evaluated as Python at runtime. The runner extracts the `workload = {...}` literal
dict and synthesizes a subagent prompt; everything else in the code block is documentation.

### 1.2 Why a dialect rather than a fork?

The cascade dialect is a **profile** on top of the nof/1.0 base, not a separate format.
A hypothetical `nof/1.0` base spec would define the minimum viable fields, grammar rules, and
dispatch semantics. The cascade dialect:

1. **Adds mandatory fields** that the base might leave optional (e.g., `state_schema`,
   `dialect`, `cost_estimate`).
2. **Constrains** the state schema to a mandatory set of accumulator fields (`tasks_completed`,
   `tasks_failed`, `cost_usd_so_far`, `errors`, `decisions_log`).
3. **Restricts** the routing predicate vocabulary to an enumerated safe set, explicitly
   forbidding arbitrary `eval`.
4. **Names the environment:** the cascade agent registry (`haiku-coder`, `sonnet-coder`,
   `haiku-dimension-reasoner`, …) is the dispatch target.

This dialect approach means that a workflow file conforming to the cascade dialect will also
parse cleanly as a generic nof/1.0 file in a less strict parser. Cascade adds constraints; it
does not diverge from the base grammar.

The sibling `nlke` dialect (used in the gemini-sdk project) follows the same design: it
profiles the base format for a different environment (Gemini agents vs. Claude agents). The two
dialects can exchange state when running under the `nof/1.1` cross-orchestrator `meta-dialect`
planned for v0.5.0.

### 1.3 Why NOF instead of code?

For Cascade's Agent-tool dispatch environment, there are three plausible representation choices:

| Option | Description | Reason not chosen |
|--------|-------------|------------------|
| Pure Python | Real Python code defining a LangGraph or similar graph | Coupling to a specific framework; hard to author inside a session; not human-readable in git review |
| Pure natural language | Free-text workflow description in PLAN.md prose | Not machine-parseable; coordinator cannot extract dispatch parameters reliably |
| NOF hybrid | Structured Markdown with parseable code blocks | Author-friendly; machine-extractable; version-controlled alongside PLAN.md |

NOF is the answer because both the coordinator-tier author and the haiku-coder executor must
work with the same artifact. The coordinator reads the workflow description to decide dispatch
order; the runner parses the `workload` dicts to synthesize subagent prompts. A single
human-readable file satisfies both consumers without a code-gen step.

### 1.4 Motivating use cases

Three starter workflows ship with Cascade v0.3.4 and serve as the reference implementations
for this spec. Each one motivates a different capability of the cascade dialect.

**Use case 1: Tier-batch dispatch** (`tier-batch-dispatch.nof.md`)

Problem: A cascade plan contains a mix of haiku-coder and sonnet-coder tasks. The coordinator
dispatches them in parallel batches. Some tasks fail verification. The workflow needs to retry
only the failed tier (preferring the cheaper Haiku tier first) without re-running the successes.

NOF features used: `routing: dynamic`, cycle-back with per-tier targeting, `cost_ceiling_usd`
abort guard, `tasks_failed` accumulator to track retry state across cycles.

**Use case 2: Plan review pipeline** (`stage-3-5-plan-review.nof.md`)

Problem: Cascade's Stage 3.5 review process is a multi-step sequential pipeline (plan author →
Opus reviewer → curator) that the coordinator currently runs manually. Codifying it as a NOF
workflow makes the review process repeatable, cost-bounded, and cycle-back-capable when the
curator judges the plan insufficiently reviewed.

NOF features used: `routing: sequential`, `cycle_max: 1` single-shot cycle-back, `cost_usd_so_far`
abort guard, `decisions_log` to record curation-quality judgments.

**Use case 3: Dimension scoring** (`dimension-scoring.nof.md`)

Problem: Scoring 115 KG nodes in batches of 15 across 7-10 cycles requires a self-terminating
loop with a compliance gate. The workflow should abort if format compliance drops below 0.95
(protecting the canonical JSONL from corrupt writes) and emit a checkpoint after every batch.

NOF features used: `routing: dynamic`, `cycle_max: 10` deep cycle, compound AND predicate in
cycle-back rule, `format_compliance_rate` abort guard, checkpoint after each writer node.

**Integration with cascade-plan**

NOF workflows integrate into the cascade planning process in two ways:

1. **PLAN.md frontmatter declaration** — a PLAN.md file can declare default workflow files in
   its frontmatter via a `workflows` list. The cascade-plan skill (Stage 4) reads this and
   dispatches via `cascade-workflow` instead of the direct task loop when matched.

2. **`--workflow=NAME` flag override** — the runner (`scripts/cascade_workflow.py`) and the
   in-session skill both accept a `--workflow=NAME` flag. This lets the coordinator override
   the default workflow at dispatch time without editing the PLAN.md.

Example PLAN.md frontmatter declaring a workflow:

```yaml
---
format: cascade-plan/0.1
name: v0.3.4 detailed plan
workflows:
  - tier-batch-dispatch
  - dimension-scoring
created: "2026-05-14"
---
```

---

## 2. Format Version

### 2.1 Version string

Every `.nof.md` file declares its format version in the YAML frontmatter via the `format`
field. The version string follows `MAJOR.MINOR` semantics prefixed with `nof/`:

```
format: nof/1.0
```

### 2.2 MAJOR.MINOR semantics

| Component | Change meaning |
|-----------|----------------|
| **MAJOR** | Breaking change to the format contract. A `nof/2.0` file may not parse correctly under a `nof/1.x` parser. Cascade will ship a migration guide when MAJOR increments. |
| **MINOR** | Backward-compatible addition. A `nof/1.1` file can be parsed by a `nof/1.0`-aware parser; unknown fields introduced in MINOR are silently ignored (treated as optional metadata). |

**Parser behavior on unknown MINOR:**

When the parser encounters `format: nof/1.1` but knows only `nof/1.0`:
1. Issue a `ParserWarning` (logged to stderr, not a fatal error).
2. Parse the file using the `nof/1.0` grammar.
3. Silently ignore any frontmatter fields not recognized by the `nof/1.0` schema.
4. Silently ignore any section headers not recognized by the `nof/1.0` topology.
5. Proceed normally with the recognized content.

A `nof/2.x` file encountered by a `nof/1.x` parser MUST raise `UnsupportedFormatVersion`
(fatal error, no fallback parsing).

### 2.3 Version table

| Version string | Status | Cascade release | Notes |
|----------------|--------|-----------------|-------|
| `nof/1.0` | **Current** | v0.3.4 | This spec. Cascade dialect ships here. |
| `nof/1.1` | Reserved | v0.5.0 (planned) | Cross-orchestrator interchange; `meta-dialect` support; `--compile` transpile mode. Not implemented in v0.3.4. |
| `nof/2.0` | Unplanned | TBD | Reserved for future breaking changes. |

### 2.4 Dialect field and versioning

The `dialect` field is separate from `format`. It identifies the profile in use:

| Dialect value | Owner | Notes |
|--------------|-------|-------|
| `cascade` | This spec | Cascade v0.3.4+ |
| `nlke` | gemini-sdk NOF-FORMAT-SPEC | Gemini-sdk authoring environment |
| `meta` | Reserved | nof/1.1 cross-orchestrator mode |

A file with `format: nof/1.0` and `dialect: cascade` is fully described by this document.
A file with `format: nof/1.0` and `dialect: nlke` is fully described by the gemini-sdk spec.
Mixing `format: nof/1.0` with `dialect: meta` is invalid in v0.3.4 and MUST raise
`InvalidDialectForVersion`.

---

## 3. Frontmatter Schema

The YAML frontmatter block (delimited by `---` at the start of the file) carries all
workflow-level metadata. The cascade dialect defines a closed set of recognized fields.
Unrecognized fields in the frontmatter MUST be treated as fatal parse errors (cascade dialect
is strict; this differs from the MINOR-version leniency above, which applies to unrecognized
*section headers*, not frontmatter fields).

### 3.1 Field reference table

| Field | Type | Required | Default | Notes |
|-------|------|----------|---------|-------|
| `format` | `string` | YES | — | `"nof/1.0"` for v0.3.4; see §2 |
| `dialect` | `string` | YES | — | `"cascade"` for this spec |
| `name` | `string` | YES | — | Human-readable workflow name; shown in runner log headers |
| `description` | `string` | YES | — | One-line summary; appears in `--list` output |
| `agents` | `list[string]` | YES | — | Ordered agent identifier keys; must match node function names in `## Agent Nodes` |
| `state_schema` | `string` | YES | — | Python class name of the TypedDict state class declared in `## State Schema`; parser validates the class exists |
| `routing` | `enum` | YES | — | `sequential` or `dynamic`; `hierarchical` reserved (raises `NotImplementedError` in v0.3.4) |
| `cost_estimate` | `string` | YES | — | Per-workflow cost estimate (e.g., `"$0.04"`). String, not float — intentionally human-readable. Used for pre-run budget sanity checks, not enforcement (enforcement is via `cost_ceiling_usd`). |
| `created` | `ISO date string` | YES | — | Creation date in `"YYYY-MM-DD"` format |
| `cycle_max` | `int` | no | `1` | Global ceiling on cycle-back depth across all rules. Per-rule `(max N cycles)` MAY specify lower but CANNOT exceed `cycle_max`. See §3.3. |
| `cost_ceiling_usd` | `float` | no | — | Workflow-level cost abort threshold in USD. When `cost_usd_so_far` exceeds this value, the runner aborts and returns partial results. If absent, no hard cost abort (relying on the routing rule form instead). |
| `tags` | `list[string]` | no | `[]` | Searchable labels; no semantic meaning to the runner |

### 3.2 Per-field semantics

**`format`**

Must be a string matching the pattern `nof/MAJOR.MINOR`. The v0.3.4 parser accepts `nof/1.0`
and emits a warning (not error) for `nof/1.1`. Any other value raises `UnsupportedFormatVersion`.

**`dialect`**

Must be `"cascade"` for this spec. The value is case-sensitive. `"Cascade"` or `"CASCADE"`
are invalid and raise `InvalidDialect`.

**`name`**

Free-form string. Shown in runner log headers and `--list` output. No length limit enforced,
but convention is under 60 characters for readability in terminal output.

**`description`**

Free-form string. One sentence strongly preferred. Not parsed beyond display; no semantic
constraints.

**`agents`**

A YAML list of string keys. Each key maps to a function `run_<key>` in the `## Agent Nodes`
code block. The parser validates that every key in `agents` has a corresponding `def run_<key>`
in the Agent Nodes block. Missing functions raise `MissingAgentNode`. Extra functions in the
Agent Nodes block that are NOT in `agents` raise `OrphanAgentNode`.

The ordering of `agents` defines the default traversal order in `routing: sequential` mode.
In `routing: dynamic` mode, the routing rules control traversal and `agents` is used for
validation only (all listed agents must be reachable from at least one rule).

Example: if `agents` lists `[batch_partitioner, haiku_dimension_reasoner, format_validator, jsonl_writer]`,
the Agent Nodes block must define exactly:

```python
def run_batch_partitioner(state): ...
def run_haiku_dimension_reasoner(state): ...
def run_format_validator(state): ...
def run_jsonl_writer(state): ...
```

**`state_schema`**

The string name of the TypedDict class declared in `## State Schema`. The parser validates
that the class declaration uses `TypedDict` as its base and that all five required
cascade-dialect accumulator fields are present (see §4 — G1b). The parser does NOT import or
execute the state schema; it validates structural presence via AST parsing.

**`routing`**

One of three values:

- `sequential` — agents run in the order listed in `agents`. Routing rules may skip or
  abort but the default progression is linear.
- `dynamic` — routing rules fully control traversal. No default order after the first node.
  The routing rules MUST define a terminal condition or the runner raises `NoTerminalCondition`
  at parse time.
- `hierarchical` — reserved. Parser MUST raise `NotImplementedError` with message:
  `"routing: hierarchical is reserved and not implemented in nof/1.0 cascade dialect.
  Planned for nof/1.1. Use sequential or dynamic."`. Do not silently ignore or substitute
  another mode.

**`cost_estimate`**

A human-readable string estimate for the full workflow run at nominal load. Examples:
`"$0.04"`, `"$0.52"`, `"≈ $0.08"`. The runner logs this value at workflow start for
reference; it is not used computationally. This is a **per-workflow** field — it represents
the cost for one end-to-end run of this specific workflow, not an aggregate across releases
or plans. (Per Stage 2 decision #2: `cost_estimate` is per-workflow only.)

**`cost_ceiling_usd`**

A float threshold in USD. The runner checks `state["cost_usd_so_far"] > cost_ceiling_usd`
at the end of every agent node. If the condition is true, the runner aborts the workflow and
returns partial results, regardless of any other routing rules. This is belt-and-suspenders
on top of an explicit abort routing rule (which is the preferred pattern — having both is
recommended for any workflow where cost overrun is a concern).

Rationale for keeping both: the routing rule form (`If cost_usd_so_far > X then abort`) is
explicit and shows up in the `## Routing Rules` section for human reviewers. The
`cost_ceiling_usd` field is the machine-enforced hard stop that fires even if the routing rule
is accidentally omitted or malformed.

**`cycle_max`**

An integer ≥ 1. The global ceiling on cycle-back depth. Semantics:

- If `cycle_max: 3` and a routing rule says `(max 2 cycles)`, the effective limit for that
  rule is 2 (the lower value wins).
- If `cycle_max: 3` and a routing rule says `(max 4 cycles)`, the parser raises
  `CycleMaxExceeded` at parse time (the rule's per-cycle count may never exceed `cycle_max`).
- If `cycle_max` is absent, it defaults to 1. This means cycle-back rules without an explicit
  `(max N cycles)` clause default to at most 1 cycle.
- If both `cycle_max` and `(max N cycles)` are absent, the default is 1 cycle.

See §3.3 for worked examples.

### 3.3 `cycle_max` and per-rule `(max N cycles)` — worked examples

**Example A: lower per-rule wins**

```yaml
---
format: nof/1.0
dialect: cascade
name: Example A
...
cycle_max: 3
---
```

```markdown
## Routing Rules

- **Cycle-back** if `len(tasks_failed) > 0`: re-run from `haiku_batch` (max 2 cycles)
```

Effective cycle limit for this rule: **2** (the per-rule `max 2 cycles` is lower than
`cycle_max: 3`, so 2 wins). The global ceiling is 3 but this particular rule stops at 2.
The global ceiling would matter if a second rule in the same workflow said `(max 3 cycles)`.

**Example B: per-rule cannot exceed cycle_max (parse-time error)**

```yaml
---
cycle_max: 3
---
```

```markdown
## Routing Rules

- **Cycle-back** if `len(errors) > 0`: re-run from `plan_author` (max 4 cycles)
```

Parse result: `CycleMaxExceeded` — the rule's `max 4 cycles` exceeds `cycle_max: 3`. Fix:
either raise `cycle_max` to 4 or lower the rule's per-rule limit to ≤ 3.

**Example C: both absent → default 1 cycle**

```yaml
---
# No cycle_max field
---
```

```markdown
## Routing Rules

- **Cycle-back** if `curation_quality == "insufficient"`: re-run from `plan_author`
```

Parser infers `cycle_max: 1` (default). The rule has no explicit `(max N cycles)` clause.
Effective limit: 1 cycle. This is deliberate for the `stage-3-5-plan-review.nof.md` pattern:
a single re-write attempt is allowed, then the workflow surfaces partial results to the user.

**Example D: cycle_max with a multi-rule workflow**

```yaml
---
cycle_max: 3
---
```

```markdown
## Routing Rules

- **Cycle-back** if `len(tasks_failed) > 0 AND len(tasks_failed) < 5`: re-run from `haiku_batch` (max 2 cycles)
- **Cycle-back** if `len(nodes_remaining) > 0`: re-run from `batch_partitioner` (max 3 cycles)
- **If** `cost_usd_so_far > 0.10` **then** abort pipeline, return partial results
```

Rule 1 effective limit: 2 (per-rule `max 2 cycles` < `cycle_max: 3`).
Rule 2 effective limit: 3 (per-rule `max 3 cycles` == `cycle_max: 3`, allowed — equal is fine).
Rule 3 is an abort rule, not a cycle-back; `cycle_max` does not apply.

**Example E: cycle_max: 10 (dimension-scoring pattern)**

```yaml
---
cycle_max: 10
cost_ceiling_usd: 0.70
---
```

```markdown
## Routing Rules

- **Cycle-back** if `len(nodes_remaining) > 0 AND format_compliance_rate >= 0.95`: re-run from `batch_partitioner` (max 10 cycles)
- **If** `format_compliance_rate < 0.95` **then** abort pipeline, return partial results with priority `high`
- **If** `cost_usd_so_far > 0.70` **then** abort pipeline, return partial results
```

This is the dimension-scoring pattern: 115 nodes at 15/batch needs 8 cycles minimum, with 2
slack cycles for any retry batches. The cycle-back rule's `max 10 cycles` equals `cycle_max: 10`
(allowed). Two abort guards prevent cost overrun and format degradation from completing even if
cycles remain.

### 3.4 Worked examples — complete frontmatter blocks

**Example: minimal sequential workflow**

```yaml
---
format: nof/1.0
dialect: cascade
name: Hello World Pipeline
description: Minimal sequential two-agent workflow for spec testing
agents:
  - agent_a
  - agent_b
state_schema: HelloWorldState
routing: sequential
cost_estimate: "$0.01"
created: "2026-05-14"
---
```

**Example: dynamic workflow with all optional fields**

```yaml
---
format: nof/1.0
dialect: cascade
name: Tier-Batch Dispatch
description: Parallel haiku-coder + sonnet-coder batch dispatch with verifier and cycle-back on failure
agents:
  - haiku_batch
  - sonnet_batch
  - verifier
state_schema: TierBatchState
routing: dynamic
cost_estimate: "$0.04"
cycle_max: 2
cost_ceiling_usd: 0.10
created: "2026-05-14"
tags: [batch, dispatch, parallel, cycle-back]
---
```

**Example: deep cycle workflow**

```yaml
---
format: nof/1.0
dialect: cascade
name: Dimension Scoring (Haiku)
description: Batched 70-dim KG-node scoring via haiku-dimension-reasoner with per-batch format validation and cycle-until-complete
agents:
  - batch_partitioner
  - haiku_dimension_reasoner
  - format_validator
  - jsonl_writer
state_schema: DimensionScoringState
routing: dynamic
cost_estimate: "$0.52"
cycle_max: 10
cost_ceiling_usd: 0.70
created: "2026-05-14"
tags: [dimension-scoring, haiku, kg, named-attributes]
---
```

**Example: invalid — hierarchical routing (parser must raise NotImplementedError)**

```yaml
---
format: nof/1.0
dialect: cascade
name: Invalid Workflow
description: Uses unsupported routing mode
agents:
  - root_agent
  - child_agent_a
  - child_agent_b
state_schema: HierarchicalState
routing: hierarchical   # <-- INVALID in nof/1.0 cascade dialect
cost_estimate: "$0.05"
created: "2026-05-14"
---
```

Parser output:
```
NotImplementedError: routing: hierarchical is reserved and not implemented in nof/1.0
cascade dialect. Planned for nof/1.1. Use sequential or dynamic.
```

---

## 4. State Schema Conventions

### 4.1 TypedDict Base Pattern

Every cascade-dialect workflow declares a `state_schema` field in its frontmatter. The value is
a Python class name — specifically, a `TypedDict` subclass. The runner uses this class at
load time for structural validation and at runtime to type-check accumulator updates.

**Naming convention:** The class name matches the `state_schema` frontmatter value verbatim,
suffixed with `State` by convention (though the suffix is not enforced by the parser). For a
workflow named `Tier-Batch Dispatch` with `state_schema: TierBatchState`, the class must be
defined (or importable) as `TierBatchState`.

**Minimal conformant pattern:**

```python
from typing import TypedDict, Annotated
import operator

class MyWorkflowState(TypedDict):
    """One-line description of this workflow's state."""

    # ── Inputs (provided in initial_state by caller; overwritten, not accumulated) ──
    input_field: str
    another_input: int

    # ── Required cascade-dialect accumulators ──
    tasks_completed: Annotated[list[str], operator.add]
    tasks_failed:    Annotated[list[dict], operator.add]
    cost_usd_so_far: Annotated[float, operator.add]
    errors:          Annotated[list[str], operator.add]
    decisions_log:   Annotated[list[dict], operator.add]
```

**Rules:**
1. The class must subclass `TypedDict` directly. Subclassing another `TypedDict` subclass is
   permitted for shared-input patterns but must not re-declare the five required accumulators
   with different reducer annotations.
2. The five required accumulators must appear with exactly the types and reducers shown above.
   Changing the reducer (e.g., to `max`) or the type (e.g., to `list[Any]`) is a dialect
   violation and the validator raises at load time.
3. Workflow-specific fields may appear in any order relative to the required accumulators, but
   the canonical style (enforced by linting in v0.3.5+) is: inputs first, workflow-specific
   accumulators second, required accumulators last.
4. Type annotations on workflow-specific fields are informational for v0.3.4. In v0.3.5 the
   runner will enforce type-match on scalar assignments.
5. The class docstring is required. One line, describing the workflow's purpose, not the class
   mechanics.

**Class location in the `.nof.md` file:**

The `TypedDict` class appears in the `## State Schema` section of the workflow file, inside a
fenced Python code block. The `## Agent Nodes` section references it via `state: ClassName`
type annotations on each `def run_<agent>(state)` function. See §4.6 for complete examples.

---

### 4.2 `Annotated[type, reducer]` Semantics

The `Annotated` wrapper is Python's standard mechanism for attaching metadata to a type without
changing the type itself. In the cascade dialect, `Annotated` is used to attach a **reducer
function** to a field that grows across multiple agent-node updates.

**When to use `Annotated[T, reducer]`:**

Use `Annotated` when:
- The field is a list that agents **append to** over the course of the workflow (e.g.,
  `tasks_completed`, `errors`).
- The field is a scalar that agents **add to** over the course of the workflow (e.g.,
  `cost_usd_so_far`).

Do NOT use `Annotated` when:
- The field is overwritten by each agent node (e.g., `plan_content`, `current_batch`,
  `format_compliance_rate`, `curation_quality`). These are last-write-wins scalars.
- The field is an input provided by the caller that no agent node modifies (e.g., `plan_path`,
  `batch_size`, `concurrency_cap`).

**Overwrite semantics (no `Annotated`):**

When an agent node returns `{"field": new_value}` and `field` has a plain type annotation (no
`Annotated`), the runner replaces the prior value. Two agent nodes writing the same overwrite
field in the same step: whichever update is applied last wins (undefined order for parallel
dispatch — avoid this pattern for scalar outputs from parallel nodes).

**Accumulate semantics (`Annotated[list[X], operator.add]`):**

When an agent node returns `{"field": [item_a, item_b]}` and `field` has
`Annotated[list[X], operator.add]`, the runner extends the prior list:
`new_state["field"] = prior + [item_a, item_b]`.

This is safe for parallel dispatch: the runner collects all parallel-node updates, then
applies them in sequence using the reducer. The order of accumulation for parallel nodes is
deterministic within a single workflow step (haiku batch before sonnet batch in
`tier-batch-dispatch.nof.md`, per topology order).

**Accumulate semantics (`Annotated[float, operator.add]`):**

When an agent node returns `{"cost_usd_so_far": 0.04}` and the field has
`Annotated[float, operator.add]`, the runner adds: `new_state["cost_usd_so_far"] = prior + 0.04`.

This is the special-case scalar accumulator. It uses the same `operator.add` annotation as
list fields, but the runner detects the base type (`float` vs `list[...]`) and dispatches
to arithmetic addition rather than list concatenation. See §5.2 for the detection logic.

**Import requirement:**

Every state schema that uses `Annotated` reducers must import `operator` from the standard
library. The cascade validator raises `MissingImport` at load time if `Annotated` is used with
`operator.add` but `import operator` is absent from the `## State Schema` block.

---

### 4.3 Required Cascade-Dialect Accumulators (5 Fields)

These five fields are **mandatory** in every cascade-dialect state schema. Their type contracts
are locked per Opus review S4 of the master roadmap. Parsers must reject schemas that:
- Omit any of the five fields.
- Declare any of the five fields with a different type or reducer.
- Include additional keys in the dict schemas for `tasks_failed` or `decisions_log`.

| Field | Full type annotation | Reducer | Schema lock |
|---|---|---|---|
| `tasks_completed` | `Annotated[list[str], operator.add]` | list append | Flat strings: task/node IDs that finished cleanly. |
| `tasks_failed` | `Annotated[list[dict], operator.add]` | list append | `{id: str, error: str, retry_count: int}` — exactly these three keys; parsers REJECT extras. |
| `cost_usd_so_far` | `Annotated[float, operator.add]` | float addition | Scalar; NOT a list. Running total across all agent-node calls. |
| `errors` | `Annotated[list[str], operator.add]` | list append | Flat strings only. Structured error data (with IDs, retry counts) goes in `tasks_failed`. |
| `decisions_log` | `Annotated[list[dict], operator.add]` | list append | `{ts: str (ISO 8601), rule: str, outcome: str}` — exactly these three keys; parsers REJECT extras. |

**Field semantics in detail:**

**`tasks_completed`**

A list of string identifiers for tasks or nodes that completed without error. The exact format
of the ID is workflow-specific (e.g., `"G1a"`, `"sample_node_1"`, `"Z2"`), but must be a
plain string — no dicts, no tuples. Agent nodes append to this field by returning
`{"tasks_completed": ["id_a", "id_b"]}` from a successful run. The verifier node (when
present) is the canonical source of truth for what counts as "completed"; a node that ran but
failed validation should not add its ID here.

**`tasks_failed`**

A list of dicts, each with exactly three keys:
- `id` (`str`): the task/node identifier that failed.
- `error` (`str`): a human-readable error description. May include exception class and message.
- `retry_count` (`int`): how many times this task has been attempted. Starts at 0 on first
  failure; each cycle-back that retries the task increments this value.

No additional keys are permitted. The parsers enforce this at load time via the schema
validator (§5.4). Agent nodes must not include extra keys like `traceback`, `timestamp`, or
`severity` — such information belongs in `errors` (for flat messages) or in a workflow-specific
accumulator field.

**`cost_usd_so_far`**

A running float total of all model API costs incurred by the workflow. Each agent-node call
that invokes a subagent returns a `cost_usd_so_far` delta (the cost of that single call).
The reducer adds all deltas cumulatively. The workflow's routing rules typically reference
this field for cost-ceiling abort conditions (e.g., `cost_usd_so_far > 0.10`).

Inline nodes (nodes that run in the runner without dispatching a subagent) contribute `0.0` to
`cost_usd_so_far` by convention. They may omit the field from their return dict entirely;
the runner treats missing fields as "no update".

Initial value in `initial_state`: always `0.0`.

**`errors`**

A flat list of strings. Purpose: lightweight error signaling for conditions that do not
warrant a full `tasks_failed` entry — e.g., a transient network timeout on a non-critical
node, a validation warning that doesn't block progress, or a coordinator-level warning
generated by the runner itself.

Routing rules can inspect this field with length predicates (`len(errors) > 3`) or membership
predicates (`"timeout" in errors`). Because the field is a flat list of strings, membership
predicates match exact string values; substring matching is not supported in v0.3.4.

Structured error data (with IDs, retry counts, categories) goes in `tasks_failed`. The two
fields have complementary roles: `errors` for lightweight warnings, `tasks_failed` for
actionable per-task failures that the cycle-back mechanism may retry.

**`decisions_log`**

A log of routing rule firings. Each entry records when a routing rule was evaluated and what
the runner decided. Exactly three keys per entry:
- `ts` (`str`, ISO 8601): timestamp of the rule evaluation (e.g., `"2026-05-14T10:32:07Z"`).
- `rule` (`str`): the routing rule text (verbatim from the `## Routing Rules` bullet, or a
  short identifier like `"cycle-back: haiku_batch"`).
- `outcome` (`str`): what the runner did (e.g., `"cycle-back initiated"`, `"abort triggered"`,
  `"route to verifier"`, `"checkpoint written"`).

No additional keys. The log is append-only; entries are never modified once written.

---

### 4.4 Contrast with nof/1.0 Base (nlke Dialect)

The cascade dialect replaces the state-schema accumulator set that the nlke dialect (used in
gemini-sdk workflows) established. Understanding the difference clarifies why cascade-dialect
workflows are not directly interchangeable with nlke-dialect workflows at the state level.

**nlke-dialect accumulator fields (gemini-sdk):**

| Field | Type | Role |
|---|---|---|
| `recommendations` | `list[dict]` | Per-node recommendations from Gemini agents |
| `rules_applied` | `list[str]` | Named rules that fired during the run |
| `meta_insights` | `list[dict]` | Cross-node synthesis observations |
| `errors` | `list[str]` | Flat error messages (shared name with cascade, same semantics) |

**cascade-dialect replaces this with:**

| Field | Type | Role |
|---|---|---|
| `tasks_completed` | `list[str]` | Completed task IDs (dispatch-centric, not content-centric) |
| `tasks_failed` | `list[dict]` | Structured failure records for cycle-back retry |
| `cost_usd_so_far` | `float` | Running cost accumulator (absent from nlke dialect) |
| `errors` | `list[str]` | Flat error messages (same as nlke) |
| `decisions_log` | `list[dict]` | Routing decision audit log (absent from nlke dialect) |

**Trade-off: cleaner surface vs. backwards compatibility.**

The cascade-dialect accumulator set was designed from scratch for the cascade dispatch
environment, where:
1. Cost tracking is a first-class concern (every workflow has a `cost_ceiling_usd` abort rule).
2. Cycle-back retry requires structured per-task failure records with retry counts.
3. Routing rule audit is valuable for debugging non-deterministic dispatch sequences.

The nlke-dialect fields (`recommendations`, `rules_applied`, `meta_insights`) are
content-centric: they record what the agents *said*, not what the runner *decided*. In the
Gemini pipeline that nlke serves, the content of agent outputs is the primary artifact;
dispatch decisions are secondary.

Cascade chose cleaner over compatible. A cascade workflow cannot be directly run by the gemini-
sdk nlke runner (and vice versa) because the required accumulator fields differ. Cross-dialect
interchange is deferred to the `nof/1.1` `meta-dialect` planned for v0.5.0, which will define
a minimal common state schema that both dialects can project into.

**Migration path (cascade to nlke or vice versa in v0.5.0):**

The cross-orchestrator interchange plan is:
1. Both dialects agree on a minimal common schema (likely `errors` only, since it is shared).
2. Dialect-specific fields are tagged `dialect: cascade` or `dialect: nlke` in the schema.
3. The meta-dialect runner applies projection functions when handing a workflow off to the
   other environment.

This is forward-compat information only. In v0.3.4, cascade-dialect workflows are
cascade-only; nlke-dialect workflows are gemini-sdk-only.

---

### 4.5 Initial-State Construction Pattern

Every workflow file includes an `## Execution` section with a Python code block defining
`initial_state`. This block serves two purposes:
1. **Documentation:** shows exactly what the caller must provide to start the workflow.
2. **Runner input:** the `scripts/cascade_workflow.py` CLI reads this block and uses it as the
   default initial state when no `--state` flag is passed.

**Required pattern:**

```python
initial_state: <WorkflowState> = {
    # ── Workflow-specific inputs ──
    "input_field_a": <literal value>,
    "input_field_b": <literal value>,

    # ── Required cascade-dialect accumulators (always initialized empty/zero) ──
    "tasks_completed": [],
    "tasks_failed": [],
    "cost_usd_so_far": 0.0,
    "errors": [],
    "decisions_log": [],
}
```

**Invariants:**
- The five required accumulators are **always** initialized to empty list `[]` or `0.0`.
  Never initialize them with pre-populated data — the caller's job is to provide inputs, not
  pre-fill accumulator history.
- All workflow-specific input fields must be present in `initial_state`. Optional fields that
  the workflow can derive internally (e.g., `current_batch` in the dimension-scoring workflow)
  are initialized to their "empty" value (`[]`, `""`, `0`, etc.) rather than omitted.
- The type annotation `initial_state: <WorkflowState>` is required (not just `initial_state =
  {...}`). This lets the runner validate the dict against the `TypedDict` schema at load time.
- No runtime calls are permitted in the literal dict. Values must be literal Python primitives
  (strings, ints, floats, lists, dicts, booleans). Exception: the dimension-scoring workflow
  uses `load_missing_node_ids(...)` in an example comment, but the runner parses the literal
  values, not the call expression.

**Overriding initial state at runtime:**

The CLI supports `--state=path/to/state.json` to inject a caller-provided initial state.
This is the pattern for resuming from a checkpoint (see §5.5). The JSON file must be a valid
serialization of the `TypedDict` schema; the runner validates it against the schema before
starting the workflow.

---

### 4.6 Worked Examples

Three complete state schemas from the v0.3.4 starter workflow library. Each is shown verbatim
from the `.nof.md` file at `plans/v0.3.4/workflows/`, with annotations explaining the design
choices.

---

#### Example 1: TierBatchState (tier-batch-dispatch.nof.md) — Dynamic Routing

This workflow uses **dynamic routing** with parallel dispatch. Two batch nodes (haiku and
sonnet) run concurrently; a verifier node checks results; the cycle-back rule fires on
`tasks_failed`.

```python
from typing import TypedDict, Annotated
import operator

class TierBatchState(TypedDict):
    """Shared state for the tier-batch-dispatch workflow."""

    # ── Inputs (provided by caller in initial state) ──
    haiku_tasks: list[dict]    # [{id: str, prompt: str, verify_cmd: str}, ...]
    sonnet_tasks: list[dict]   # same shape
    concurrency_cap: int       # default 4

    # ── Required cascade-dialect accumulators ──
    tasks_completed: Annotated[list[str], operator.add]      # IDs that passed verification
    tasks_failed: Annotated[list[dict], operator.add]        # [{id: str, error: str, retry_count: int}, ...]
    cost_usd_so_far: Annotated[float, operator.add]          # running total via add reducer
    errors: Annotated[list[str], operator.add]               # flat error messages
    decisions_log: Annotated[list[dict], operator.add]       # [{ts: ISO, rule: str, outcome: str}, ...]
```

**Design notes for TierBatchState:**
- No workflow-specific accumulator fields beyond the required five. The inputs (`haiku_tasks`,
  `sonnet_tasks`, `concurrency_cap`) are fixed at the start and never modified by agent nodes.
- `tasks_completed` accumulates IDs across both the haiku batch and the sonnet batch. Because
  both are parallel nodes, the runner applies their `tasks_completed` deltas sequentially after
  both complete, in topology order (haiku before sonnet).
- `tasks_failed` uses the locked dict schema. The verifier node populates this; the cycle-back
  rule checks `len(tasks_failed) > 0`.
- No workflow-specific scalar fields that overwrite: this is the simplest possible state
  schema for a dispatch workflow.

**Initial state:**
```python
initial_state: TierBatchState = {
    "haiku_tasks": [
        {"id": "Z1", "prompt": "Author CHANGELOG entry...", "verify_cmd": "grep -q '0.3.4' CHANGELOG.md"},
        {"id": "Z2", "prompt": "Update CLAUDE.md...", "verify_cmd": "grep -q 'haiku-dimension-reasoner' CLAUDE.md"},
    ],
    "sonnet_tasks": [
        {"id": "G1a", "prompt": "Author NOF spec §1-3...", "verify_cmd": "test -f docs/NOF-CASCADE-DIALECT.md"},
    ],
    "concurrency_cap": 4,
    "tasks_completed": [],
    "tasks_failed": [],
    "cost_usd_so_far": 0.0,
    "errors": [],
    "decisions_log": [],
}
```

---

#### Example 2: PlanReviewState (stage-3-5-plan-review.nof.md) — Sequential Routing

This workflow uses **sequential routing** with a cycle-back that triggers a plan re-write.
It demonstrates the pattern where some fields are workflow-specific accumulators (not just
inputs) and some are overwrite scalars produced by agent nodes.

```python
from typing import TypedDict, Annotated
import operator

class PlanReviewState(TypedDict):
    """Shared state for the Stage 3.5 plan-review workflow."""

    # ── Inputs ──
    plan_path: str            # absolute path to the plan file under review
    coordinator: str          # "opus" | "sonnet" — default "opus"; informs curator tier choice

    # ── Workflow-specific (accumulators where relevant) ──
    plan_content: str         # loaded from plan_path; overwritten if re-written via cycle-back
    review_findings: Annotated[list[dict], operator.add]    # raw reviewer output: [{category, severity, description, location}, ...]
    must_have: list[dict]                                   # curated tier (overwrite, not accumulator)
    should_have: list[dict]
    good_to_have: list[dict]
    curation_quality: str                                   # "sufficient" | "insufficient" — output of curator

    # ── Required cascade-dialect accumulators ──
    tasks_completed: Annotated[list[str], operator.add]
    tasks_failed: Annotated[list[dict], operator.add]
    cost_usd_so_far: Annotated[float, operator.add]
    errors: Annotated[list[str], operator.add]
    decisions_log: Annotated[list[dict], operator.add]
```

**Design notes for PlanReviewState:**
- `plan_content` is an overwrite scalar even though it can change across cycles. The
  `plan_author` node always returns the full current content of the plan; the runner overwrites
  rather than accumulates. This is correct: the workflow needs the latest plan content, not a
  history of all drafts.
- `review_findings` is a workflow-specific accumulator (separate from the required five). It
  uses `operator.add` because on a cycle-back, the second pass of `opus_reviewer` appends its
  findings to the first pass's findings. The curator then works with the full union of all
  findings across all review passes.
- `must_have`, `should_have`, `good_to_have` are overwrite lists (not `Annotated`). The
  curator node replaces these wholesale each time it runs. If the workflow cycles back, the
  second curator pass re-categorizes all findings from scratch.
- `curation_quality` is an overwrite scalar: a routing predicate checks its value directly.
  Using an accumulator here would be wrong — the predicate needs the latest value, not a list
  of historical values.
- `review_findings` is NOT in the required five — it has dict items with shape
  `{category, severity, description, location}`, which is workflow-specific. Do not confuse
  it with `tasks_failed` (which has the locked `{id, error, retry_count}` shape).

**Initial state:**
```python
initial_state: PlanReviewState = {
    "plan_path": "plans/v0.3.4/PLAN.md",
    "coordinator": "opus",
    "plan_content": "",
    "review_findings": [],
    "must_have": [],
    "should_have": [],
    "good_to_have": [],
    "curation_quality": "",
    "tasks_completed": [],
    "tasks_failed": [],
    "cost_usd_so_far": 0.0,
    "errors": [],
    "decisions_log": [],
}
```

---

#### Example 3: DimensionScoringState (dimension-scoring.nof.md) — Dynamic with Checkpoint

This workflow uses **dynamic routing** with a cycle-until-done pattern (10 cycles maximum).
It demonstrates the richest state schema of the three starters: two workflow-specific
accumulator fields, several overwrite scalars that change every cycle, and a
checkpoint-heavy routing rule set.

```python
from typing import TypedDict, Annotated
import operator

class DimensionScoringState(TypedDict):
    """Shared state for the dimension-scoring workflow."""

    # ── Inputs ──
    node_ids: list[str]               # all node_ids to score (e.g., 115 for H3)
    nodes_remaining: list[str]        # decremented each cycle (overwrite, not accumulator)
    batch_size: int                   # default 15
    output_path: str                  # staging file: mcps/claude_kg_truth/dimension_scores.haiku.jsonl

    # ── Workflow-specific ──
    current_batch: list[str]          # set by batch_partitioner each cycle (overwrite)
    batches_completed: Annotated[list[dict], operator.add]   # [{batch_num, node_count, compliance_rate, cost_usd}, ...]
    format_compliance_rate: float     # running cumulative across batches (overwrite, computed)

    # ── Required cascade-dialect accumulators ──
    tasks_completed: Annotated[list[str], operator.add]
    tasks_failed: Annotated[list[dict], operator.add]
    cost_usd_so_far: Annotated[float, operator.add]
    errors: Annotated[list[str], operator.add]
    decisions_log: Annotated[list[dict], operator.add]
```

**Design notes for DimensionScoringState:**
- `nodes_remaining` is an **overwrite list** despite shrinking each cycle. The
  `batch_partitioner` node returns the updated (smaller) list as a full replacement; the runner
  overwrites. If `nodes_remaining` were an accumulator, it could only grow — the wrong
  semantics for a "decrement-until-empty" pattern.
- `current_batch` is an overwrite scalar (a list, but replaced wholesale each cycle). The
  batch_partitioner selects the next K nodes and overwrites `current_batch` entirely.
- `batches_completed` is a workflow-specific accumulator: a dict entry is appended for each
  completed batch, recording compliance metrics. The routing rules and abort conditions
  reference `format_compliance_rate` (a running scalar) rather than iterating `batches_completed`.
- `format_compliance_rate` is an overwrite scalar computed fresh each cycle from all prior
  batches. It is NOT an accumulator because accumulating floats with `operator.add` would sum
  the rates rather than average them — wrong semantics. The `format_validator` node recomputes
  the running average and overwrites.
- The 10-cycle maximum (`cycle_max: 10`) is driven by math: 115 nodes ÷ 15 per batch = 8
  cycles minimum, plus 2 slack for retry batches. The `decisions_log` accumulator records
  every cycle-back decision, making it easy to audit how many actual cycles ran at the end.

**Initial states (two variants):**
```python
# Full H3 run (115 nodes):
initial_state: DimensionScoringState = {
    "node_ids": load_missing_node_ids("mcps/claude_kg_truth/missing_nodes_remaining.txt"),
    "nodes_remaining": load_missing_node_ids("mcps/claude_kg_truth/missing_nodes_remaining.txt"),
    "batch_size": 15,
    "output_path": "mcps/claude_kg_truth/dimension_scores.haiku.jsonl",
    "current_batch": [],
    "batches_completed": [],
    "format_compliance_rate": 1.0,
    "tasks_completed": [],
    "tasks_failed": [],
    "cost_usd_so_far": 0.0,
    "errors": [],
    "decisions_log": [],
}

# G8 e2e test (3 nodes):
g8_initial_state: DimensionScoringState = {
    "node_ids": ["sample_node_1", "sample_node_2", "sample_node_3"],
    "nodes_remaining": ["sample_node_1", "sample_node_2", "sample_node_3"],
    "batch_size": 3,
    "output_path": "logs/g8_e2e_output.jsonl",
    "current_batch": [],
    "batches_completed": [],
    "format_compliance_rate": 1.0,
    "tasks_completed": [],
    "tasks_failed": [],
    "cost_usd_so_far": 0.0,
    "errors": [],
    "decisions_log": [],
}
```

---

#### Cross-example patterns summary

| Pattern | TierBatchState | PlanReviewState | DimensionScoringState |
|---|---|---|---|
| Routing mode | dynamic | sequential | dynamic |
| Has cycle-back | yes (haiku_batch) | yes (plan_author) | yes (batch_partitioner) |
| Workflow-specific accumulators | none | `review_findings` | `batches_completed` |
| Overwrite scalars from agent nodes | none | `plan_content`, `curation_quality` | `current_batch`, `nodes_remaining`, `format_compliance_rate` |
| Checkpoint rule | after verifier | after opus_reviewer | after jsonl_writer |
| `cycle_max` | 2 | 1 | 10 |

---

## 5. Accumulator Reducer Semantics

### 5.1 Reducer Function Contract

A **reducer** in the cascade dialect is a binary function that takes a prior state value and
an update value, and produces a new state value:

```
reducer(prior_value: T, update_value: T) -> T
```

The runner calls the reducer when an agent node returns a state-update dict whose key
corresponds to an `Annotated[T, reducer]` field. The reducer is responsible for merging the
update into the prior value.

**Required properties:**

1. **Associativity** (for parallel dispatch correctness): the order in which updates from
   parallel nodes are applied must not change the final result. For list concatenation
   (`operator.add` on `list[X]`), associativity holds: `(a + b) + c == a + (b + c)`.
   For float addition (`operator.add` on `float`), associativity holds within IEEE 754
   limits. Reducers that are NOT associative (e.g., `max`, `min` without a commutative
   property, or custom functions) are unsafe for parallel-dispatch fields and must only be
   used on fields updated by a single agent node per step.

2. **No side effects**: the reducer function must be pure. It must not write to the
   filesystem, emit log lines, or call external APIs. The runner may call the reducer
   multiple times during state reconciliation.

3. **Type stability**: `reducer(T, T) -> T`. The output type must match the input type.
   `operator.add` satisfies this for both `list[X]` (returns `list[X]`) and `float`
   (returns `float`).

**Signature in `Annotated`:**

```python
Annotated[list[str], operator.add]
#         ^^^^^^^^   ^^^^^^^^^^^^
#         base type  reducer function (callable, not a string name)
```

The reducer is passed as a callable, not a string. This means it must be importable at the
point of schema definition. The cascade dialect standardizes on stdlib-only reducers
(`operator.add`) in v0.3.4 to avoid import ambiguity.

**Missing-update semantics:**

When an agent node returns a state-update dict that does NOT include a key for an `Annotated`
field, the runner leaves the prior value unchanged. This is equivalent to the node returning
`{"field": []}` (empty delta for list fields) or `{"field": 0.0}` (zero delta for float
fields). The reducer is never called with a missing update — the prior value passes through
as-is.

---

### 5.2 Built-in Reducers Used by the Cascade Dialect

The cascade dialect uses exactly one reducer in v0.3.4: `operator.add`. It is applied in two
distinct modes depending on the annotated base type.

**Mode 1: List concatenation (`operator.add` on `list[X]`)**

```python
import operator
prior    = ["task_a", "task_b"]
update   = ["task_c"]
new_val  = operator.add(prior, update)   # ["task_a", "task_b", "task_c"]
```

Python's `operator.add` on two lists is equivalent to `prior + update`. The items from
`update` are appended to the end of `prior`. Item order within `update` is preserved; the
order relative to items from other parallel nodes depends on topology order.

Used for: `tasks_completed`, `tasks_failed`, `errors`, `decisions_log`, and any
workflow-specific list accumulators (e.g., `review_findings`, `batches_completed`).

**Mode 2: Float addition (`operator.add` on `float`) — SPECIAL CASE**

```python
import operator
prior    = 0.04
update   = 0.02
new_val  = operator.add(prior, update)   # 0.06
```

Python's `operator.add` on two floats is arithmetic addition. This is the same stdlib
function as Mode 1 (`operator.add`) but with a different base type. The runner detects the
base type from the `Annotated` annotation and dispatches accordingly:

```python
# Runner detection pseudocode (simplified)
import typing, operator as op

def apply_reducer(annotated_type, reducer, prior, update):
    args = typing.get_args(annotated_type)  # (base_type, reducer)
    base_type = args[0]
    if base_type is float or base_type == float:
        # Scalar accumulation: prior and update must both be float
        return reducer(prior, update)
    elif hasattr(base_type, "__origin__") and base_type.__origin__ is list:
        # List accumulation: prior and update must both be list
        return reducer(prior, update)
    else:
        raise TypeError(f"Unsupported base type for operator.add reducer: {base_type}")
```

The key insight: both modes call `operator.add(prior, update)` — the same Python expression.
The type detection is a correctness check (ensuring the caller didn't accidentally return a
list update for a float field or vice versa), not a dispatch to different math. Python's
`operator.add` already handles both correctly.

Used for: `cost_usd_so_far` only, in v0.3.4.

**Forward-compat: `max` and `latest` reducers (not implemented in v0.3.4)**

The following reducer patterns are documented here for forward compatibility with v0.3.5+.
They are NOT recognized by the v0.3.4 validator and will raise `UnknownReducer` if used:

- **`operator.max` / ceiling accumulation**: for a field that should hold the maximum value
  seen across all updates (e.g., `peak_memory_mb: Annotated[int, max]`). Use case: tracking
  the worst-case resource usage across parallel nodes.

- **`latest` / last-write-wins accumulation**: for a field that should hold the most recently
  written value across all parallel updates, where the runner orders writes by topology
  sequence. Use case: a `last_activity_ts` timestamp field updated by every node.

Both are noted here so that workflow authors do not attempt to work around their absence with
overwrite scalars in patterns where accumulation is the correct semantic.

---

### 5.3 When State-Update Dicts Merge vs. Overwrite vs. Accumulate

When an agent node returns a dict from its `run_<agent>` function, the runner merges that
dict into the current state. The merge strategy for each key depends on whether the field is
annotated with a reducer:

**Pattern 1: Overwrite (scalar field, no `Annotated`)**

```python
# Field declaration:
curation_quality: str   # no Annotated — plain type

# Agent node return:
return {"curation_quality": "insufficient"}

# Runner behavior:
new_state["curation_quality"] = "insufficient"
# Prior value is discarded.
```

Use this pattern when the field represents the **current** value of something that agents
replace entirely: `plan_content`, `current_batch`, `nodes_remaining`, `curation_quality`,
`format_compliance_rate`. Parallel safety: avoid having two parallel nodes write the same
overwrite field — last-writer-wins, and the order is undefined.

**Pattern 2: Accumulate — list append (`Annotated[list[X], operator.add]`)**

```python
# Field declaration:
tasks_completed: Annotated[list[str], operator.add]

# Agent node return:
return {"tasks_completed": ["task_g1a", "task_g1b"]}

# Runner behavior:
new_state["tasks_completed"] = operator.add(
    prior_state["tasks_completed"],  # ["task_z1"]
    ["task_g1a", "task_g1b"],        # delta from this node
)
# Result: ["task_z1", "task_g1a", "task_g1b"]
# Prior value is preserved and extended.
```

Use this pattern when the field is a **growing history** that every agent node adds to:
`tasks_completed`, `tasks_failed`, `errors`, `decisions_log`, `review_findings`,
`batches_completed`. Safe for parallel dispatch because `operator.add` on lists is
associative.

**Pattern 3: Accumulate — scalar addition (`Annotated[float, operator.add]`)**

```python
# Field declaration:
cost_usd_so_far: Annotated[float, operator.add]

# Agent node return:
return {"cost_usd_so_far": 0.038}

# Runner behavior:
new_state["cost_usd_so_far"] = operator.add(
    prior_state["cost_usd_so_far"],  # 0.012
    0.038,                           # delta from this node
)
# Result: 0.05
# Prior value is preserved and added to.
```

Use this pattern only for `cost_usd_so_far` in v0.3.4. The delta returned by the agent node
is the cost of the single subagent call it made, not the running total. The runner accumulates
the running total. Agent nodes must NOT return the running total themselves (i.e., do not
return `{"cost_usd_so_far": prior + 0.038}` — the runner does the accumulation).

**Pattern 4: Field absent from return dict**

```python
# Agent node return (no cost_usd_so_far key):
return {"tasks_completed": ["task_z3"]}

# Runner behavior:
# cost_usd_so_far unchanged — prior value passes through.
# tasks_completed accumulated normally.
```

This is correct for inline nodes (batch_partitioner, format_validator) that do not call
subagents and incur no API cost. The runner does not require every field to be present in
every return dict. Absent fields are treated as "no update".

**Validation rules the runner enforces:**

| Violation | Runner response |
|---|---|
| Agent returns a float for an `Annotated[list[str], operator.add]` field | `TypeError` at merge time |
| Agent returns a list for `cost_usd_so_far` | `TypeError` at merge time |
| Agent returns a dict with extra keys not in the state schema | `UnknownField` warning (not error) in v0.3.4; error in v0.3.5 |
| Agent returns `tasks_failed` entry with extra keys (e.g., `traceback`) | `SchemaViolation` at merge time |
| Agent returns `decisions_log` entry with extra keys | `SchemaViolation` at merge time |

---

### 5.4 Validator Pseudocode

The following Python (~75 lines) is a **runnable** validator that checks a cascade-dialect
state schema at workflow-load time. It imports and inspects the `TypedDict` class, verifies
all five required accumulators are present with the correct types and reducers, and validates
that the locked dict schemas for `tasks_failed` and `decisions_log` are not violated by
sample entries.

```python
"""
cascade_schema_validator.py — validate a cascade-dialect state schema at load time.
Runnable: python cascade_schema_validator.py <path_to_nof_md_file>
"""
from __future__ import annotations

import inspect
import operator
import typing
from typing import Annotated, get_args, get_origin, get_type_hints


# ── Constants ──────────────────────────────────────────────────────────────────

REQUIRED_ACCUMULATORS: dict[str, tuple] = {
    # field_name -> (expected_base_type_check, expected_reducer, schema_lock_keys_or_None)
    "tasks_completed":  (list,  operator.add,  None),
    "tasks_failed":     (list,  operator.add,  {"id", "error", "retry_count"}),
    "cost_usd_so_far":  (float, operator.add,  None),
    "errors":           (list,  operator.add,  None),
    "decisions_log":    (list,  operator.add,  {"ts", "rule", "outcome"}),
}


class SchemaValidationError(Exception):
    """Raised when a cascade-dialect state schema violates a dialect constraint."""


def _get_annotated_args(hint):
    """Return (base_type, reducer) if hint is Annotated[T, reducer], else None."""
    if get_origin(hint) is Annotated:
        args = get_args(hint)
        if len(args) >= 2:
            return args[0], args[1]
    return None


def _base_type_matches(base_type, expected_kind):
    """Check that base_type is list (for expected_kind=list) or float (for float)."""
    if expected_kind is list:
        origin = get_origin(base_type)
        return origin is list
    if expected_kind is float:
        return base_type is float
    return False


def validate_schema(state_class: type) -> None:
    """
    Validate that state_class is a cascade-dialect-conformant TypedDict subclass.

    Raises SchemaValidationError on any violation. Returns None on success.
    """
    if not inspect.isclass(state_class):
        raise SchemaValidationError(
            f"{state_class!r} is not a class — expected a TypedDict subclass."
        )
    if not issubclass(state_class, dict):
        raise SchemaValidationError(
            f"{state_class.__name__} is not a TypedDict subclass (must subclass dict)."
        )

    hints = get_type_hints(state_class, include_extras=True)

    for field_name, (expected_kind, expected_reducer, locked_keys) in REQUIRED_ACCUMULATORS.items():

        # 1. Field must be present.
        if field_name not in hints:
            raise SchemaValidationError(
                f"Required accumulator '{field_name}' is missing from {state_class.__name__}."
            )

        hint = hints[field_name]

        # 2. Field must be Annotated (not a plain type).
        annotated = _get_annotated_args(hint)
        if annotated is None:
            raise SchemaValidationError(
                f"Field '{field_name}' must be Annotated[..., operator.add] but has "
                f"plain type annotation: {hint}. Wrap it in Annotated."
            )

        base_type, reducer = annotated

        # 3. Reducer must be operator.add.
        if reducer is not operator.add:
            raise SchemaValidationError(
                f"Field '{field_name}' has reducer {reducer!r} but cascade-dialect "
                f"requires operator.add. Wrong reducer or forward-compat reducer used in v0.3.4."
            )

        # 4. Base type must match the expected kind (list or float).
        if not _base_type_matches(base_type, expected_kind):
            raise SchemaValidationError(
                f"Field '{field_name}': expected base type {expected_kind.__name__} "
                f"but got {base_type}."
            )


def validate_entry(field_name: str, entry: dict) -> None:
    """
    Validate a single dict entry against the locked schema for tasks_failed or decisions_log.

    Raises SchemaValidationError if extra keys are present or required keys are missing.
    """
    _, _, locked_keys = REQUIRED_ACCUMULATORS.get(field_name, (None, None, None))
    if locked_keys is None:
        return  # no schema lock for this field

    entry_keys = set(entry.keys())
    missing = locked_keys - entry_keys
    extra   = entry_keys - locked_keys

    if missing:
        raise SchemaValidationError(
            f"Entry for '{field_name}' is missing required keys: {sorted(missing)}. "
            f"Entry: {entry}"
        )
    if extra:
        raise SchemaValidationError(
            f"Entry for '{field_name}' contains extra keys: {sorted(extra)}. "
            f"Locked schema is {sorted(locked_keys)} — no additional keys permitted. "
            f"Entry: {entry}"
        )


def validate_accumulator_update(field_name: str, update_value) -> None:
    """
    Validate the type of a value being accumulated into a field.

    Catches: agent returns list for cost_usd_so_far, float for a list field, etc.
    """
    _, expected_kind, _ = REQUIRED_ACCUMULATORS.get(field_name, (None, None, None))
    if expected_kind is None:
        return  # not a required accumulator — no type check here

    if expected_kind is list and not isinstance(update_value, list):
        raise TypeError(
            f"Field '{field_name}' expects a list update but got {type(update_value).__name__}."
        )
    if expected_kind is float and not isinstance(update_value, (int, float)):
        raise TypeError(
            f"Field '{field_name}' expects a float update but got {type(update_value).__name__}."
        )

    # If it's a list field with a schema lock, validate each entry.
    if expected_kind is list:
        _, _, locked_keys = REQUIRED_ACCUMULATORS[field_name]
        if locked_keys is not None:
            for entry in update_value:
                validate_entry(field_name, entry)
```

**Usage example:**

```python
from cascade_schema_validator import validate_schema, validate_accumulator_update
from typing import TypedDict, Annotated
import operator

class TierBatchState(TypedDict):
    haiku_tasks: list[dict]
    sonnet_tasks: list[dict]
    concurrency_cap: int
    tasks_completed: Annotated[list[str], operator.add]
    tasks_failed: Annotated[list[dict], operator.add]
    cost_usd_so_far: Annotated[float, operator.add]
    errors: Annotated[list[str], operator.add]
    decisions_log: Annotated[list[dict], operator.add]

validate_schema(TierBatchState)  # passes silently

# Validate a tasks_failed update before merging:
validate_accumulator_update("tasks_failed", [
    {"id": "G1a", "error": "timeout", "retry_count": 1}
])  # passes

# This would raise SchemaValidationError (extra key):
validate_accumulator_update("tasks_failed", [
    {"id": "G1a", "error": "timeout", "retry_count": 1, "traceback": "..."}
])
```

**What the validator catches:**

| Violation class | Caught by |
|---|---|
| Missing required accumulator field | `validate_schema` → `SchemaValidationError` |
| Field not wrapped in `Annotated` | `validate_schema` → `SchemaValidationError` |
| Wrong reducer (not `operator.add`) | `validate_schema` → `SchemaValidationError` |
| Wrong base type (e.g., `str` instead of `float` for `cost_usd_so_far`) | `validate_schema` → `SchemaValidationError` |
| `tasks_failed` entry with extra keys | `validate_accumulator_update` → `SchemaValidationError` |
| `decisions_log` entry with extra keys | `validate_accumulator_update` → `SchemaValidationError` |
| Locked-field entry missing required keys | `validate_accumulator_update` → `SchemaValidationError` |
| Agent returns wrong type for accumulator update | `validate_accumulator_update` → `TypeError` |

**What the validator does NOT catch (v0.3.4 scope):**

- Violations in workflow-specific fields (only required accumulators are validated).
- Missing `import operator` in the `.nof.md` State Schema block (caught at import time, not
  by this validator).
- Duplicate field names in the TypedDict (Python raises `TypeError` at class definition time).
- Forward-compat reducers (`max`, `latest`) — they raise `SchemaValidationError` with a
  message indicating v0.3.5+ is required.

---

### 5.5 Migration Patterns

State schemas evolve as workflows mature. The cascade dialect enforces strict type contracts
on the five required accumulators, which means schema migrations must be managed carefully to
avoid breaking in-flight or checkpointed workflows. The following patterns cover the common
migration scenarios.

**Scenario 1: Adding a new workflow-specific field**

The simplest migration. New fields added to the TypedDict do not affect existing checkpointed
state, because the runner applies backwards-fill defaults at load time.

```python
# v1 schema:
class WorkflowState(TypedDict):
    node_ids: list[str]
    tasks_completed: Annotated[list[str], operator.add]
    tasks_failed: Annotated[list[dict], operator.add]
    cost_usd_so_far: Annotated[float, operator.add]
    errors: Annotated[list[str], operator.add]
    decisions_log: Annotated[list[dict], operator.add]

# v2 schema adds a new workflow-specific accumulator:
class WorkflowState(TypedDict):
    node_ids: list[str]
    nodes_processed: Annotated[list[str], operator.add]  # NEW
    tasks_completed: Annotated[list[str], operator.add]
    tasks_failed: Annotated[list[dict], operator.add]
    cost_usd_so_far: Annotated[float, operator.add]
    errors: Annotated[list[str], operator.add]
    decisions_log: Annotated[list[dict], operator.add]
```

**Runner behavior on loading a v1 checkpoint with a v2 schema:**

```python
# Runner applies backwards-fill for missing fields:
def load_checkpoint_with_backfill(checkpoint: dict, schema: type) -> dict:
    hints = get_type_hints(schema, include_extras=True)
    for field, hint in hints.items():
        if field not in checkpoint:
            annotated = _get_annotated_args(hint)
            if annotated is not None:
                base_type, _ = annotated
                origin = get_origin(base_type)
                if origin is list:
                    checkpoint[field] = []          # backwards-fill list accumulators with []
                elif base_type is float:
                    checkpoint[field] = 0.0         # backwards-fill float accumulators with 0.0
            else:
                checkpoint[field] = None            # backwards-fill scalar fields with None
    return checkpoint
```

This is safe because accumulated fields start empty; the workflow resumes from checkpoint as
if the new field had been present and empty all along.

**Scenario 2: Renaming a field — dual-write for one release cycle**

Renaming a field breaks checkpointed state because the old key is no longer recognized.
The safe pattern is dual-write for one release:

```python
# v1 → v2: renaming workflow_errors to processing_errors

# v2 schema (dual-write release):
class WorkflowState(TypedDict):
    workflow_errors: Annotated[list[str], operator.add]    # OLD — still present, deprecated
    processing_errors: Annotated[list[str], operator.add]  # NEW — same semantics
    # ... other fields ...
```

Agent nodes in v2 write to both fields:
```python
def run_some_agent(state: WorkflowState) -> dict:
    errors_delta = ["some error message"]
    return {
        "workflow_errors": errors_delta,       # deprecated — keep writing for checkpoint compat
        "processing_errors": errors_delta,     # new field — readers migrate to this
    }
```

After one release cycle (all checkpoints have been flushed or replayed):
```python
# v3 schema (removes old field):
class WorkflowState(TypedDict):
    processing_errors: Annotated[list[str], operator.add]  # only the new name
    # workflow_errors dropped
```

**Scenario 3: Changing a reducer — requires new MAJOR version**

Changing the reducer for an existing field (e.g., from `operator.add` to `max`) is a
**breaking schema change** and requires a new MAJOR version of the workflow. This is not
a migration pattern — it is a constraint:

- A checkpointed state accumulated via `operator.add` contains a running total (for floats)
  or a growing list (for lists). Reinterpreting that data under a `max` reducer is semantically
  incorrect.
- The v0.3.4 validator rejects any reducer other than `operator.add` for the five required
  accumulators. Changing these is explicitly forbidden at the dialect level.
- For workflow-specific fields, changing the reducer is permitted only if the new MAJOR version
  explicitly documents that checkpoints from the prior major version are incompatible and must
  be discarded.

```python
# FORBIDDEN mid-version: do not do this
# Old:
field_a: Annotated[list[str], operator.add]
# New (same version):
field_a: Annotated[list[str], max]    # SchemaValidationError at load time
```

If a `max` or `latest` reducer is genuinely needed for a new field in a future release,
add a new field with the new name and reducer — do not change the existing field.

**Scenario 4: Removing a field — deprecate only (stop writing; never drop)**

Removing a field from an in-use schema breaks any checkpointed workflow that has accumulated
data in that field. The cascade dialect's policy:

- **Required accumulators (`tasks_completed`, `tasks_failed`, `cost_usd_so_far`, `errors`,
  `decisions_log`):** These MUST NOT be removed from any cascade-dialect schema, in any
  version. They are part of the dialect contract.

- **Workflow-specific fields:** May be deprecated (stop writing to the field; leave it in the
  schema) but must not be removed until all checkpoints from the version that used the field
  have been flushed. The recommended approach:
  1. Stop writing to the field in agent nodes (it accumulates no new data).
  2. Leave the field in the schema (so checkpointed state deserializes cleanly).
  3. After all in-flight workflows complete, remove the field in a new MAJOR version with an
     explicit "checkpoint incompatibility" note in the workflow changelog.

**Scenario 5: Evolving the locked dict schema (`tasks_failed`, `decisions_log`)**

The `tasks_failed` and `decisions_log` locked schemas (`{id, error, retry_count}` and `{ts,
rule, outcome}` respectively) are frozen at the dialect level through nof/1.0. If a workflow
author needs additional fields in these dicts:

- **Do not add keys to the locked schemas.** The parser rejects entries with extra keys.
- **Instead, add a parallel accumulator field** that carries the extended data with the same
  task IDs as cross-reference keys:

```python
# Correct pattern: parallel accumulator carries extended data
class ExtendedWorkflowState(TypedDict):
    tasks_failed: Annotated[list[dict], operator.add]     # locked: {id, error, retry_count}
    tasks_failed_detail: Annotated[list[dict], operator.add]   # NEW: {id, traceback, severity}
    # ... required accumulators ...
```

The `id` field in both accumulators serves as the join key. Consumers that need the extended
data join `tasks_failed` and `tasks_failed_detail` on `id`.

This pattern is verbose but preserves the locked schema invariant and allows the validator to
enforce it without special-casing per-workflow overrides.

---

## 6. Routing Rules Grammar

### 6.1 Overview

The `## Routing Rules` section contains a Markdown bulleted list. Each bullet is one routing
rule. The cascade dialect parser reads these bullets and compiles them into a routing table
that the runner evaluates after each agent node completes.

Rules are evaluated in the order they appear in the list. The first rule whose predicate
evaluates to `true` fires; subsequent rules in the list are not evaluated for that step. This
makes rule ordering significant — put abort rules before cycle-back rules when both could
trigger on the same state (or use predicate specificity to avoid ambiguity).

### 6.2 Grammar (abbreviated EBNF)

```ebnf
rule           = conditional | cycleback | abort | checkpoint

conditional    = "**If**" predicate "**then**" action [priority]

cycleback      = "**Cycle-back**" "if" predicate ":" "re-run from" agent-key
                 "(max" INT "cycles)"

abort          = "**If**" predicate "**then**"
                 "abort pipeline, return partial results" [priority]

checkpoint     = "**Checkpoint**" "after" agent-key ":"
                 "persist state to" path

action         = "route to" agent-key
               | "skip" agent-key "," "route directly to" agent-key

predicate      = scalar-compare
               | list-length
               | membership
               | last-element
               | compound-and
               | compound-or
               | equality

scalar-compare = field-ref COMPARE-OP FLOAT
COMPARE-OP     = ">" | "<" | ">=" | "<=" | "!="

list-length    = "len(" field-ref ")" COMPARE-OP INT

membership     = QUOTED-STRING "in" field-ref

last-element   = field-ref "[-1]." IDENTIFIER "contains" QUOTED-STRING
               | field-ref "[-1]." IDENTIFIER COMPARE-OP VALUE

equality       = field-ref "==" QUOTED-STRING
               | field-ref "==" INT
               | field-ref "==" FLOAT

compound-and   = predicate "AND" predicate
compound-or    = predicate "OR" predicate

agent-key      = "`" IDENTIFIER "`"
field-ref      = IDENTIFIER                    (* state field name, no brackets *)
priority       = "with priority" ("high" | "normal" | "low")
path           = FILENAME-STRING               (* no quotes required in markdown *)
FLOAT          = ["-"] DIGIT+ ["." DIGIT+]
INT            = DIGIT+
QUOTED-STRING  = "\"" ... "\""
IDENTIFIER     = LETTER (LETTER | DIGIT | "_")*
```

**Note on compound predicates:** The grammar allows `A AND B` and `A OR B` but NOT `A AND B AND C`
or `A OR B OR C` (no chained compounds beyond two terms). This is intentional: complex
multi-condition predicates must be decomposed into multiple rules or simplified. The parser
raises `PredicateToComplex` on three or more terms chained with AND/OR.

### 6.3 Predicate forms — reference table

The five supported predicate forms (from the master plan locked decision):

| Form | Syntax | Example |
|------|--------|---------|
| Scalar comparison | `<field> OP <float>` | `cost_usd_so_far > 5.0` |
| List length | `len(<field>) OP <int>` | `len(errors) > 3` |
| Membership | `"<string>" in <field>` | `"timeout" in errors` |
| Last-element field | `<field>[-1].<attr> contains "<string>"` | `tasks_failed[-1].error contains "schema"` |
| Boolean compound | `<pred> AND <pred>` or `<pred> OR <pred>` | `len(nodes_remaining) > 0 AND format_compliance_rate >= 0.95` |

Equality (`==`) on a field against a string or number is a sixth form supported by the parser
(needed for `curation_quality == "insufficient"` pattern from the plan review workflow).

### 6.4 Scalar comparison — worked examples and anti-examples

**Worked example 1: cost ceiling abort**

```markdown
## Routing Rules

- **If** `cost_usd_so_far > 0.10` **then** abort pipeline, return partial results
```

Fires when the running cost accumulator exceeds $0.10. This is the standard cost guard pattern;
pair it with `cost_ceiling_usd: 0.10` in frontmatter for belt-and-suspenders.

**Worked example 2: cost threshold with priority**

```markdown
## Routing Rules

- **If** `cost_usd_so_far > 0.30` **then** abort pipeline, return partial results with priority `high`
```

The `with priority high` annotation surfaces the abort as a high-priority event in the runner
log and in the partial results returned to the caller. Use `high` when cost overrun requires
immediate human attention (e.g., a $0.30 ceiling for an Opus-reviewer workflow is a serious
budget signal).

**Worked example 3: conditional routing on a non-accumulator float**

```markdown
## Routing Rules

- **If** `format_compliance_rate < 0.95` **then** abort pipeline, return partial results with priority `high`
```

`format_compliance_rate` is a workflow-specific field (not a required accumulator). Scalar
comparison works on any float field in the state schema, not just the built-ins. The parser
validates the field name against the declared state schema.

**Worked example 4: routing to a different agent based on a float**

```markdown
## Routing Rules

- **If** `format_compliance_rate >= 0.95` **then** route to `jsonl_writer`
```

Conditional routing (not abort) — sends flow to a specific agent when the compliance gate
passes. This form uses the `action = "route to" agent-key` production.

**Worked example 5: skip-and-route**

```markdown
## Routing Rules

- **If** `format_compliance_rate >= 1.0` **then** skip `format_validator`, route directly to `jsonl_writer`
```

When all items in a batch are perfectly compliant, skip the validator for that cycle. The
`skip` action must name an agent in the `agents` list.

**Anti-example 1: invalid operator**

```markdown
- **If** `cost_usd_so_far === 0.0` **then** route to `batch_partitioner`
```

Rejected. `===` is not a valid `COMPARE-OP`. Use `==` for equality or `<= 0.0` for
"zero or below". Parse error: `InvalidOperator: "===" is not a recognized comparison operator.
Supported: >, <, >=, <=, !=, ==`.

**Anti-example 2: string value on the right of a scalar compare**

```markdown
- **If** `curation_quality > "sufficient"` **then** abort pipeline, return partial results
```

Rejected. Scalar comparison (`>`, `<`, `>=`, `<=`, `!=`) requires a numeric right-hand side.
String comparison must use the equality form (`==`). Parse error: `TypeMismatch: scalar
comparison operator > requires a numeric RHS. Use == for string equality.`

**Anti-example 3: arithmetic in predicate**

```markdown
- **If** `cost_usd_so_far + 0.05 > 0.30` **then** abort pipeline, return partial results
```

Rejected. The predicate grammar does not support arithmetic expressions. Only field references
are allowed on the left-hand side. If you need a buffer, set `cost_ceiling_usd` lower in
frontmatter. Parse error: `InvalidPredicate: arithmetic expressions are not supported in
predicates. Reference a state field directly.`

### 6.5 List length — worked examples and anti-examples

**Worked example 1: cycle-back trigger on non-empty failed list**

```markdown
## Routing Rules

- **Cycle-back** if `len(tasks_failed) > 0`: re-run from `haiku_batch` (max 2 cycles)
```

The canonical tier-batch retry pattern. When any tasks failed, cycle back to the cheaper
haiku-batch tier first. The `(max 2 cycles)` clause caps the retry depth below the
`cycle_max: 2` ceiling (equal, so both 2 — allowed).

**Worked example 2: abort on excessive errors**

```markdown
## Routing Rules

- **If** `len(errors) > 5` **then** abort pipeline, return partial results with priority `high`
```

Error accumulator has grown beyond a reasonable threshold. Five errors suggests systemic
failure (not transient), so abort rather than cycle. Adjust the threshold based on workflow
size — a 115-node workflow might tolerate more errors than a 3-node test run.

**Worked example 3: cycle-back only while nodes remain (cycle-until-done)**

```markdown
## Routing Rules

- **Cycle-back** if `len(nodes_remaining) > 0`: re-run from `batch_partitioner` (max 10 cycles)
```

The dimension-scoring "cycle until done" pattern. Each cycle removes a batch of nodes from
`nodes_remaining`. When the list is empty, this predicate evaluates false, and the workflow
proceeds to normal termination.

**Worked example 4: skip a node when list is empty**

```markdown
## Routing Rules

- **If** `len(tasks_failed) == 0` **then** skip `retry_handler`, route directly to `reporter`
```

When no tasks failed, skip the retry handler entirely and go directly to the report-generation
node. This avoids dispatching a subagent that would have nothing to do.

**Worked example 5: conditional routing based on completed count**

```markdown
## Routing Rules

- **If** `len(tasks_completed) >= 10` **then** route to `checkpoint_writer`
```

Route to a checkpoint agent every time 10 or more tasks have accumulated in `tasks_completed`.
This is a milestone-based checkpoint pattern (as opposed to the `Checkpoint` rule form which
is agent-boundary based).

**Anti-example 1: len() on a non-list field**

```markdown
- **If** `len(cost_usd_so_far) > 3` **then** abort pipeline, return partial results
```

Rejected. `cost_usd_so_far` is a `float`, not a `list`. `len()` is only valid on list-typed
state fields. Parse error: `TypeMismatch: len() requires a list field. cost_usd_so_far is
declared as float in TierBatchState.`

**Anti-example 2: len() with a float threshold**

```markdown
- **If** `len(errors) > 2.5` **then** abort pipeline, return partial results
```

Rejected. List length is always an integer; comparing to a float `2.5` is meaningless. Use
an integer threshold. Parse error: `TypeMismatch: len() comparison requires an integer RHS.
Got float 2.5.`

**Anti-example 3: nested len()**

```markdown
- **If** `len(len(errors)) > 0` **then** abort pipeline, return partial results
```

Rejected. `len()` does not compose. Parse error: `InvalidPredicate: nested len() calls are
not supported. Use len(<field>) directly.`

**Edge case 1: empty list**

When `state["errors"]` is `[]` (the initial value for all cascade-dialect workflows):

- `len(errors) > 0` evaluates to `False` (0 is not > 0)
- `len(errors) == 0` evaluates to `True`
- `len(errors) > 5` evaluates to `False`

An empty list never triggers `> 0` cycle-back rules. This is the desired initialization
behavior: all cycle-back and abort guards based on list length are dormant at cycle 0.

**Edge case 2: len() on tasks_failed with retry_count filter**

The `len(tasks_failed) > 0` predicate fires on ANY failure regardless of `retry_count`.
There is no built-in syntax for `len(tasks_failed WHERE retry_count < 2)`. If you need to
distinguish fresh failures from exhausted retries, use the routing rule cascade pattern:
check `tasks_failed[-1].retry_count` with the last-element form and decompose into two rules.

### 6.6 Membership — worked examples and anti-examples

**Worked example 1: error string check**

```markdown
## Routing Rules

- **If** `"timeout" in errors` **then** route to `retry_handler`
```

Routes to the retry handler when the string `"timeout"` appears anywhere in the `errors`
list. This is an exact string membership check (not substring). The string `"network timeout"`
would NOT match `"timeout" in errors` because membership tests list elements, not substrings.

**Worked example 2: abort on schema error**

```markdown
## Routing Rules

- **If** `"schema_validation_failed" in errors` **then** abort pipeline, return partial results with priority `high`
```

Schema validation failures are not recoverable by retry. Surface immediately as a high-priority
abort so the human can fix the workflow definition before re-running.

**Worked example 3: membership on tasks_completed**

```markdown
## Routing Rules

- **If** `"G1a" in tasks_completed` **then** skip `spec_author`, route directly to `spec_reviewer`
```

Useful when a workflow is invoked incrementally and a task may already be complete from a
prior run. Check `tasks_completed` membership before dispatching the agent again.

**Worked example 4: membership on tasks list (workflow-specific field)**

```markdown
## Routing Rules

- **If** `"haiku_batch" in active_batches` **then** route to `haiku_batch`
```

Membership works on any `list[str]` field in the state schema, not just the required
accumulators. `active_batches` is a workflow-specific field declared in the state TypedDict.

**Worked example 5: check for sentinel value**

```markdown
## Routing Rules

- **If** `"ABORT_REQUESTED" in decisions_log` **then** abort pipeline, return partial results
```

Note: `decisions_log` is `list[dict]`, not `list[str]`. This rule will NEVER match because
membership tests a string against a list of dicts. The predicate will not raise an error at
parse time (the type check is a warning, not fatal) but will always evaluate false at runtime.
This is a known footgun — see the edge cases below.

**Anti-example 1: membership with dict value**

```markdown
- **If** `{"id": "G1a", "error": "missing file"} in tasks_failed` **then** route to `retry_handler`
```

Rejected. The right-hand side of membership must be a field reference, and the left-hand side
must be a quoted string. Dict literals are not supported in predicates. Parse error:
`InvalidPredicate: dict literals are not supported in membership predicates. Use
tasks_failed[-1].id to check the most recent failure's identifier.`

**Anti-example 2: membership with variable (non-literal)**

```markdown
- **If** `last_error_code in errors` **then** abort pipeline, return partial results
```

Rejected. The left-hand side of membership must be a quoted string literal, not a field
reference. Membership is always `"literal" in field`, never `field in field`. Parse error:
`InvalidPredicate: membership LHS must be a quoted string literal. Got unquoted identifier
last_error_code. Did you mean "last_error_code" in errors?`

**Anti-example 3: membership on a non-list field**

```markdown
- **If** `"usd" in cost_usd_so_far` **then** abort pipeline, return partial results
```

Rejected. `cost_usd_so_far` is a `float`, not a list or string. Parse error: `TypeMismatch:
membership "in" operator requires a list field on the right side. cost_usd_so_far is float.`

**Edge case 1: membership on list[dict] fields**

`tasks_failed` and `decisions_log` are `list[dict]`, not `list[str]`. The membership predicate
`"string" in tasks_failed` tests whether the string `"string"` is an element of the list.
Since the list contains dicts, this predicate will always evaluate to `False` at runtime.
The parser issues a `TypeWarning` when membership LHS is a string and RHS is a `list[dict]`
field: `TypeWarning: "string" in tasks_failed: tasks_failed is list[dict]; string membership
will always be False. Use tasks_failed[-1].error contains "string" instead.`

**Edge case 2: case sensitivity**

Membership is case-sensitive. `"Timeout"` does not match `"timeout"`. Error strings written
to the `errors` accumulator should be lowercased by convention to avoid case-mismatch bugs.

**Edge case 3: membership on empty list**

`"timeout" in errors` when `errors == []` evaluates to `False`. This is correct Python
semantics and the expected behavior — the rule does not fire at workflow start before any
errors have accumulated.

### 6.7 Last-element field — worked examples and anti-examples

**Worked example 1: route based on most recent error type**

```markdown
## Routing Rules

- **If** `tasks_failed[-1].error contains "schema"` **then** abort pipeline, return partial results with priority `high`
```

Schema errors are not retriable. If the most recent failure's `error` field contains the
substring `"schema"`, abort immediately rather than consuming cycle budget on futile retries.
Note: `contains` in this form is a SUBSTRING check (not a list membership check). The dot
notation `tasks_failed[-1].error` accesses the `error` key of the last element of `tasks_failed`.

**Worked example 2: cycle-back based on retry count**

```markdown
## Routing Rules

- **If** `tasks_failed[-1].retry_count < 2` **then** route to `haiku_batch`
```

If the most recently failed task has been retried fewer than 2 times, send it back to the
haiku batch for another attempt. Once `retry_count` reaches 2, this predicate is false,
and the task falls through to a different rule (e.g., an abort or a sonnet-batch escalation).

**Worked example 3: escalation pattern**

```markdown
## Routing Rules

- **If** `tasks_failed[-1].retry_count >= 2` **then** route to `sonnet_batch`
```

Complements example 2: tasks that have exhausted haiku retries escalate to the more powerful
(and more expensive) sonnet-batch agent for a final attempt before abort.

**Worked example 4: check decision log for re-run marker**

```markdown
## Routing Rules

- **If** `decisions_log[-1].outcome contains "cycle-back"` **then** route to `verifier`
```

The decisions log records each routing decision with its outcome. When the last recorded
decision was a cycle-back, route to the verifier to re-check the current state before
continuing normal flow.

**Worked example 5: check most recent task ID**

```markdown
## Routing Rules

- **If** `tasks_failed[-1].id contains "haiku"` **then** route to `sonnet_batch`
```

If the most recently failed task's ID contains the string "haiku" (e.g., "haiku_task_3"),
escalate directly to the sonnet batch. This allows tier-specific routing without a separate
state field tracking which tier failed.

**Anti-example 1: invalid field access on non-list**

```markdown
- **If** `cost_usd_so_far[-1].value contains "high"` **then** abort pipeline, return partial results
```

Rejected. `cost_usd_so_far` is a `float`, not a list. Last-element access `[-1]` is only
valid on list-typed fields. Parse error: `TypeMismatch: [-1] index access requires a list
field. cost_usd_so_far is float.`

**Anti-example 2: invalid dict key — not in locked schema**

```markdown
- **If** `tasks_failed[-1].notes contains "transient"` **then** route to `haiku_batch`
```

Rejected. The `tasks_failed` element schema is locked to `{id: str, error: str, retry_count: int}`.
The field `notes` does not exist. Parse error: `UnknownDictField: tasks_failed elements have
locked schema {id, error, retry_count}. Field "notes" is not recognized. No additional keys
are permitted.`

**Anti-example 3: chained dot access (not supported)**

```markdown
- **If** `tasks_failed[-1].metadata.cause contains "timeout"` **then** route to `retry_handler`
```

Rejected. Only one level of dot access is supported. `[-1].metadata.cause` is a second-level
access and is not in the grammar. Parse error: `InvalidPredicate: chained attribute access is
not supported. Only one level of dot access is allowed: field[-1].attr.`

**Edge case 1: last-element access on empty list**

When `tasks_failed == []` (the initial state), `tasks_failed[-1].error contains "schema"`
raises an `IndexError` at runtime if not guarded. The cascade runner handles this by treating
last-element predicates on empty lists as `False` (no element to inspect = predicate cannot
fire). This matches the expected initialization behavior.

**Edge case 2: contains vs. == for last-element string fields**

The `contains` operator is a substring check. `tasks_failed[-1].error contains "schema"`
matches both `"schema_validation_failed"` and `"unknown schema error"`. If you need an exact
match on the error string, use the equality form:

```markdown
- **If** `tasks_failed[-1].error == "schema_validation_failed"` **then** abort pipeline, return partial results
```

The `==` form on a last-element field uses exact string equality.

**Edge case 3: last-element on decisions_log**

`decisions_log` elements have the locked schema `{ts: str, rule: str, outcome: str}`. Valid
last-element predicates include:
- `decisions_log[-1].outcome contains "abort"` — substring check on outcome
- `decisions_log[-1].rule == "cost_ceiling"` — exact match on rule name

Invalid: `decisions_log[-1].ts > "2026-05-14"` (string comparison with `>` is not supported).

### 6.8 Boolean compound — worked examples and anti-examples

**Worked example 1: AND — cycle-back with compliance gate**

```markdown
## Routing Rules

- **Cycle-back** if `len(nodes_remaining) > 0 AND format_compliance_rate >= 0.95`: re-run from `batch_partitioner` (max 10 cycles)
```

The canonical dimension-scoring compound predicate. Both conditions must be true to cycle
back. If either is false (no nodes left, or compliance dropped), the cycle-back does not fire.
The abort rules for `format_compliance_rate < 0.95` and `cost_usd_so_far > 0.70` are
separate rules evaluated after this one.

**Worked example 2: AND — retry only if within limits**

```markdown
## Routing Rules

- **Cycle-back** if `len(tasks_failed) > 0 AND len(tasks_failed) < 5`: re-run from `haiku_batch` (max 2 cycles)
```

Cycle back only when there are failures but not catastrophically many (fewer than 5). If 5 or
more tasks failed, fall through to an abort rule. This bounded-retry pattern prevents runaway
retries on systemic failures.

**Worked example 3: OR — multi-condition abort**

```markdown
## Routing Rules

- **If** `len(errors) > 5 OR cost_usd_so_far > 0.50` **then** abort pipeline, return partial results with priority `high`
```

Abort if either the error count is excessive OR the cost ceiling is exceeded. Using OR here
lets you express a compound abort guard in a single rule rather than two separate abort rules.

**Worked example 4: AND — conditional route with cost awareness**

```markdown
## Routing Rules

- **If** `len(tasks_completed) >= 50 AND cost_usd_so_far < 0.40` **then** route to `checkpoint_writer`
```

Route to a checkpoint writer when significant progress has been made AND cost is still within
comfortable range. If cost is already high (`>= 0.40`) when 50 tasks complete, skip the
checkpoint and proceed directly (the default traversal continues).

**Worked example 5: OR — alternative failure routes**

```markdown
## Routing Rules

- **If** `"timeout" in errors OR "rate_limit" in errors` **then** route to `backoff_handler`
```

Route to a backoff handler on any of two error types using OR. This avoids duplicating the
route-to rule for each error string. Both membership predicates must reference the same field
type for compound predicates to be valid.

**Anti-example 1: three-way AND (exceeds compound limit)**

```markdown
- **If** `len(tasks_failed) > 0 AND cost_usd_so_far < 0.30 AND len(nodes_remaining) > 5` **then** route to `haiku_batch`
```

Rejected. The grammar allows at most two terms in a compound predicate (one `AND` or `OR`).
Three-way chains are not supported. Parse error: `PredicateTooComplex: compound predicates
support at most two terms (one AND/OR). Got three terms. Decompose into multiple rules or
simplify the predicate.`

**Anti-example 2: mixed AND/OR without parentheses**

```markdown
- **If** `len(errors) > 3 AND cost_usd_so_far > 0.20 OR len(tasks_failed) > 0` **then** abort pipeline, return partial results
```

Rejected. Mixing AND and OR in a single rule is not supported (ambiguous without parentheses,
and parentheses are not in the grammar). Parse error: `InvalidPredicate: cannot mix AND and OR
in a single compound predicate. Split into separate rules or use only AND or only OR.`

**Anti-example 3: compound where one term is a last-element predicate**

```markdown
- **If** `tasks_failed[-1].error contains "schema" AND len(errors) > 2` **then** abort pipeline, return partial results
```

This is NOT rejected — it is valid. The grammar allows compound predicates combining any two
supported predicate forms, including last-element predicates. However, the empty-list edge
case applies: when `tasks_failed` is empty, `tasks_failed[-1].error contains "schema"` returns
`False`, making the AND compound `False` regardless of the second term (short-circuit). The
abort does not fire on the initial empty state.

**Edge case 1: short-circuit evaluation**

The cascade runner evaluates compound predicates with left-to-right short-circuit semantics:
- `A AND B`: if `A` is `False`, `B` is NOT evaluated. Matters when `B` has an empty-list
  guard — the order of terms in `AND` predicates is significant.
- `A OR B`: if `A` is `True`, `B` is NOT evaluated.

Convention: in `AND` predicates, put the cheaper or "safer" check first. In the cycle-back
pattern `len(nodes_remaining) > 0 AND format_compliance_rate >= 0.95`, the length check is
first (cheap, pure list check) and the float comparison is second.

**Edge case 2: compound with a NaN float**

If `format_compliance_rate` somehow becomes `NaN` (not a number — impossible in correct
implementations but defensible to handle), comparisons like `>= 0.95` return `False` in
Python's IEEE 754 semantics. A NaN compliance rate causes the cycle-back predicate to
evaluate `False`, which means the workflow terminates rather than cycling. This is the
safer failure mode (halt rather than loop). Document this behavior in verification test
comments.

**Edge case 3: missing field reference at runtime**

If a predicate references a field not declared in the state schema, the parser raises
`UnknownStateField` at parse time (not runtime). Example: `len(batch_queue) > 0` when
`batch_queue` is not in the TypedDict raises `UnknownStateField: batch_queue not declared
in DimensionScoringState`. This is a parse-time error because the parser validates all field
references against the declared state schema before the first node runs.

### 6.9 Equality predicate — worked examples

The equality form (`==`) is required for string fields that are not lists (e.g., a
workflow-specific string status field like `curation_quality`).

**Worked example 1: string field equality — cycle-back**

```markdown
## Routing Rules

- **Cycle-back** if `curation_quality == "insufficient"`: re-run from `plan_author` (max 1 cycle)
```

The plan-review workflow's single-shot cycle-back. When the curator judges the curation
insufficient, re-run from the plan author exactly once. The `(max 1 cycle)` clause matches
`cycle_max: 1` in the frontmatter.

**Worked example 2: string field equality — conditional route**

```markdown
## Routing Rules

- **If** `curation_quality == "sufficient"` **then** route to `surface_to_user`
```

Complement of example 1 — when curation quality is sufficient, proceed to surfacing results.

**Worked example 3: integer equality**

```markdown
## Routing Rules

- **If** `len(tasks_completed) == 0` **then** route to `init_handler`
```

Note: this is not technically the equality predicate form — it's `len()` with `==`. The
parser accepts `==` as a valid `COMPARE-OP` in the list-length form. This routes to an init
handler when no tasks have completed yet (e.g., to populate initial state before normal flow).

### 6.10 Checkpoint and abort — worked examples

**Checkpoint rule examples**

```markdown
## Routing Rules

- **Checkpoint** after `verifier`: persist state to `logs/cascade_workflow_state_tier_batch_dispatch.json`
- **Checkpoint** after `jsonl_writer`: persist state to `logs/cascade_workflow_state_dimension_scoring.json`
- **Checkpoint** after `opus_reviewer`: persist state to `logs/cascade_workflow_state_stage_3_5_plan_review.json`
```

Checkpoint rules are not conditional — they fire unconditionally after the named agent node
completes. The state is serialized to the specified path as JSON. The path must be writable
by the runner process. Convention: `logs/cascade_workflow_state_<workflow-name-slugified>.json`.

**Abort rule examples**

```markdown
## Routing Rules

- **If** `cost_usd_so_far > 0.70` **then** abort pipeline, return partial results
- **If** `format_compliance_rate < 0.95` **then** abort pipeline, return partial results with priority `high`
- **If** `len(errors) > 5` **then** abort pipeline, return partial results with priority `high`
```

Abort rules return the current state to the caller with a `status: "aborted"` field added.
The `with priority high` annotation marks the abort as requiring immediate human review.
Without `with priority`, the default priority is `normal`.

### 6.11 Forbidden predicates and rationale

**Forbidden: arbitrary Python `eval`**

The cascade dialect explicitly prohibits predicates that require Python `eval` or `exec` for
evaluation. This exclusion covers:

- Lambda expressions: `lambda s: s["cost_usd_so_far"] * 1.1 > 0.30`
- Method calls: `tasks_failed.count(lambda t: t["retry_count"] > 0) > 2`
- Comprehensions: `any(t["error"] == "timeout" for t in tasks_failed)`
- `eval`-string predicates: passing a Python expression string to be evaluated at runtime

**Rationale:**

1. **Security:** `eval` on attacker-controlled strings is a code-injection vector. Since
   `.nof.md` files are committed to version control and potentially authored by LLM subagents,
   allowing `eval` would permit arbitrary code execution during workflow parsing.

2. **Auditability:** A human reviewer reading the `## Routing Rules` section should be able
   to understand every routing decision without reading source code. Arbitrary Python
   expressions break this property.

3. **Determinism:** The enumerated predicate forms produce deterministic, testable behavior.
   The parser can validate them structurally; a test suite can exercise every predicate form
   without mock injection.

4. **Safe alternatives exist:** The five supported forms cover the known cascade dialect use
   cases. If a use case requires a more complex predicate, the recommended pattern is:
   - Add a computed field to the state schema that the agent node calculates explicitly
   - Reference that computed field with a simple scalar comparison predicate

   Example: instead of `any(t["retry_count"] > 2 for t in tasks_failed)`, add an
   `exhausted_retries` field to the state schema, have the verifier node set it to `True`
   when the condition holds, and write `exhausted_retries == True` as the routing rule.

**Parse-time enforcement:** The cascade dialect parser enumerates all supported predicate
forms. Any predicate that does not match one of the enumerated forms raises
`ForbiddenPredicate` at parse time with the message:
`"ForbiddenPredicate: the predicate form '<text>' is not in the enumerated safe set.
Arbitrary Python eval is not permitted. See NOF Cascade-Dialect Spec §6.11 for
supported forms and alternatives."`

---

## 7. Topology Mermaid Conventions (cascade-dialect)

Every cascade-dialect workflow MUST include a `## Topology` section containing a fenced
Mermaid `graph TD` block. The block serves two consumers simultaneously:

1. **Human readers** — GitHub renders the block as a flowchart. The topology is the first
   structural artifact a reviewer examines to understand the workflow's shape and tier mix.
2. **Runner tooling** — `scripts/cascade_workflow.py` does NOT parse the Mermaid block for
   dispatch; dispatch targets are extracted from the `## Agent Nodes` code blocks. The topology
   is documentation. Its value is a readable summary, not machine-executable metadata.

Because the Mermaid block is documentation rather than control logic, topology mistakes do not
cause silent runtime failures — they cause reviewer confusion. This makes visual correctness a
quality concern, not a safety concern. The conventions below enforce consistency so readers can
develop rapid pattern-recognition across all cascade workflow files.

---

### 7.1 Node naming

Node identifiers in the Mermaid block MUST use short, machine-readable identifiers in square
brackets that correspond exactly to the agent_key labels used in the `agents:` frontmatter list
and in the `def run_<agent_key_with_underscores>(state)` function names of the
`## Agent Nodes` block.

**Contract:** the Mermaid node identifier (short alias) maps one-to-one to an agent_key.
Hyphens in agent_keys are replaced with underscores in both the Mermaid alias and the Python
function name; both transformations must be consistent.

**Node label format:** `[<mermaid_alias>[<display_label>]]`

Most nodes use a single identifier for both alias and display:

```
BP[batch_partitioner]
HDR[haiku_dimension_reasoner]
V[verifier]
```

When a display label benefits from more context (e.g., to show tier multiplicity), use a
longer display label while keeping the alias short:

```
HB[haiku-coder × N]
SB[sonnet-coder × M]
```

The rule for alias-to-agent_key resolution is: lowercase, underscore-separated, matching the
frontmatter `agents:` list entry. If the frontmatter lists `haiku_dimension_reasoner`, the
Mermaid alias is `HDR` (or any uppercase abbreviation chosen by the author), the display label
is `haiku_dimension_reasoner` (or a human-readable expansion), and the Python function is
`run_haiku_dimension_reasoner`.

**Forbidden:** spaces or hyphens in Mermaid node aliases (Mermaid parser chokes on them).
Use underscores or camelCase abbreviations for multi-word aliases.

---

### 7.2 Terminal nodes

Every cascade-dialect topology MUST have exactly one `START` node and exactly one `END` node.
Both use the double-parenthesis (stadium/rounded) notation to visually distinguish them from
agent nodes.

```
START((Start))
END((End))
```

`START` is always the source node — the entry edge leaves from `START` to the first agent node.
`END` is always the terminal sink — every path through the workflow eventually reaches `END`.
`END` may have multiple incoming edges (e.g., from both the conditional-satisfied branch and
the cycle-exhaustion branch).

Terminal nodes are NOT listed in the `agents:` frontmatter and do NOT have corresponding
`def run_*` functions. They are topology bookmarks only.

**Required edges:**

```
START((Start)) --> <first_agent_node>
<last_agent_node> --> END((End))
```

If the workflow has a conditional route to `END` (e.g., when curation is sufficient), both the
conditional and the unconditional-after-max-cycles paths must converge at `END`:

```
C -.->|curation_quality == insufficient| PA
C --> END((End))
```

---

### 7.3 Parallel batches via subgraphs

When the cascade workflow dispatches agent nodes in parallel (fan-out), the topology MUST
represent the parallel group using a Mermaid `subgraph` block. The cascade-dialect uses the
term **"batches"** for parallel groups, not "crews" — "crews" is the nlke-dialect term and
the two are NOT interchangeable.

**Semantic distinction:**
- **cascade batches** — tier-homogeneous groups. All tasks in a batch go to the same subagent
  type (all `haiku-coder`, or all `sonnet-coder`). The runner can apply consistent caching and
  concurrency decisions across a batch because all calls have the same capability profile.
- **nlke crews** — tier-heterogeneous groups where different agents in the same crew may have
  different capabilities and call different underlying models. The nlke dialect coordinates them
  via crew-level state sharing.

The distinction matters for documentation: a reader encountering "crew" in a cascade-dialect
workflow should flag it as a terminology error, because it implies heterogeneous dispatch that
the cascade runner does not currently support at the batch level.

**Subgraph syntax:**

```
subgraph <alias>[<display_label>]
    <node_definition>
end
```

Standard cascade-dialect subgraph naming convention:

```
subgraph haiku_batch_group[haiku_batch — parallel dispatch]
    HB[haiku-coder × N]
end

subgraph sonnet_batch_group[sonnet_batch — parallel dispatch]
    SB[sonnet-coder × M]
end
```

The display label format is `<agent_key> — parallel dispatch`. The alias is
`<agent_key>_group`.

**Fan-out arrow:** use the `==>` parallel fan-out arrow (see §7.4) to connect the split node
into each subgraph's internal node:

```
SPLIT ==> HB
SPLIT ==> SB
```

The `==>` visually communicates that both paths fire concurrently, not sequentially. This
distinction is load-bearing for human readers interpreting the workflow cost model: parallel
paths share elapsed time, not cost, so seeing `==>` tells the reviewer that the wall-clock
cost is bounded by the slower batch, not the sum.

---

### 7.4 Arrow styles

The cascade-dialect uses four distinct arrow styles. Each has a specific semantic that must be
honored — using the wrong arrow is a documentation error that misleads reviewers about flow
and cost structure.

| Arrow | Meaning | When to use |
|-------|---------|-------------|
| `-->` | Sequential dependency | Node B starts only after Node A completes |
| `-.->` | Conditional / optional edge | Cycle-back or skip — fires only when a routing predicate is satisfied |
| `==>` | Parallel fan-out | Fan-out to multiple nodes that fire concurrently |
| `--text-->` | Labeled edge | Any edge where the data or condition being passed needs to be explicit |

**Labeled edge syntax** (for `--text-->` and `-.->` with labels):

```
V -.->|tasks_failed non-empty| HB
C -.->|curation_quality == insufficient| PA
JW -.->|nodes_remaining non-empty| BP
```

Labels on conditional edges SHOULD echo the routing-rule predicate language from
`## Routing Rules` so a reader can correlate the visual edge to the rule text without
cross-referencing both sections manually. When the predicate is long, use a compressed form
that captures the decision (e.g., `nodes_remaining non-empty` rather than
`len(nodes_remaining) > 0 AND format_compliance_rate >= 0.95`).

**Sequential vs. conditional convergence:** when two paths (normal flow and cycle-back)
converge at the same node, use sequential `-->` for the normal path and `-.->` for the
cycle-back:

```
C -.->|curation_quality == insufficient| PA
C --> END((End))
```

This correctly communicates that `END` is the happy-path terminus, and the dotted edge is the
exceptional case.

**Parallel convergence:** when parallel batches both converge at a downstream node, use
sequential `-->` for both (the sequencing happens after both complete):

```
HB --> V[verifier]
SB --> V
```

`==>` is for fan-OUT only. Fan-IN uses `-->`.

---

### 7.5 Style classes by tier (REQUIRED cascade-dialect block)

Every cascade-dialect topology MUST include a `classDef` block that assigns tier colors to
node types, followed by `class` lines that apply the styles. This block is REQUIRED — not
optional — because it makes the tier composition of a workflow immediately visible without
reading the frontmatter.

**Standard tier colors (use hex codes verbatim — no substitutions):**

```
classDef opus fill:#7c3aed,stroke:#5b21b6,color:#fff
classDef sonnet fill:#2563eb,stroke:#1d4ed8,color:#fff
classDef haiku fill:#059669,stroke:#047857,color:#fff
classDef inline fill:#7280a4,stroke:#5a6378,color:#fff
```

| Class name | Fill | Stroke | Text | Tier meaning |
|------------|------|--------|------|--------------|
| `opus` | `#7c3aed` (violet) | `#5b21b6` | white | Opus 4.7 — coordinator-tier inline, or cascade-plan-reviewer subagent |
| `sonnet` | `#2563eb` (blue) | `#1d4ed8` | white | Sonnet 4.6 — sonnet-coder subagent |
| `haiku` | `#059669` (green) | `#047857` | white | Haiku 4.5 — haiku-coder, haiku-dimension-reasoner, haiku-scout |
| `inline` | `#7280a4` (slate) | `#5a6378` | white | Runs inline in coordinator session — no subagent dispatch |

**Application:** list all node aliases that belong to each tier in a `class` line:

```
class HB haiku
class SB sonnet
class SPLIT,V inline
```

Multiple nodes can share a single `class` line (comma-separated). `START` and `END` terminal
nodes are NOT styled — they inherit Mermaid default styling.

**The `inline` class** applies to nodes whose `def run_*` workload dict has no `subagent_type`
key, or whose runner comment says "Inline — no subagent dispatch." Inline nodes run inside the
coordinator session (or the runner process) without spawning a subagent. Examples: `verifier`,
`batch_partitioner`, `format_validator`, `jsonl_writer` in the starter workflows.

**Tier assignment precision:** every agent node in the topology MUST appear in exactly one
`class` statement. A node without a style assignment is a documentation error that a reviewer
should flag for correction.

---

### 7.6 Conditional branches

Conditional branches are represented as dotted arrows (`-.->`) with labels derived from the
routing-rule predicate. The routing rule in `## Routing Rules` and the dotted-arrow label in
`## Topology` must be semantically equivalent, though the label may use a compressed form.

**Cycle-back pattern:** the most common conditional branch is a cycle-back — a dotted arrow
pointing back to an earlier node in the graph. Cycle-backs create cycles in the Mermaid
diagram; Mermaid renders these correctly as back-edges without needing special syntax.

```
V -.->|tasks_failed non-empty| HB
```

This is a cycle-back from the verifier to the haiku_batch node, firing when `tasks_failed` is
non-empty. The corresponding routing rule is:

```
- **Cycle-back** if `len(tasks_failed) > 0`: re-run from `haiku_batch` (max 2 cycles)
```

**Skip pattern:** when a routing rule skips an agent node and routes directly to a later one,
show a dotted arrow bypassing the intermediate node:

```
A --> B
A -.->|condition| C
B --> C
```

The `A -.-> C` edge and the `A --> B --> C` path are alternatives. When `condition` is
satisfied, B is bypassed.

**State-based routing:** the labels on conditional arrows MUST reference state field names
(not free-text descriptions). This keeps the topology readable in conjunction with the
`## State Schema` section. A reviewer can look up the field definition in the schema and
understand the condition's meaning without reading the full routing-rules grammar.

**Examples from starter workflows:**

```
V -.->|tasks_failed non-empty| HB          # tier-batch-dispatch: cycle-back to haiku_batch
C -.->|curation_quality == insufficient| PA # stage-3-5-plan-review: cycle-back to plan_author
JW -.->|nodes_remaining non-empty| BP      # dimension-scoring: cycle-until-done
```

The three examples illustrate the range of cycle-back triggers:
- `tasks_failed non-empty` — list accumulator non-empty (list-length predicate)
- `curation_quality == insufficient` — string-field equality predicate
- `nodes_remaining non-empty` — overwrite field non-empty (different from accumulator — this
  field shrinks each cycle, driving termination)

---

### 7.7 Worked examples — starter workflow topologies

The three starter workflows ship with Cascade v0.3.4 as reference implementations. Their
Mermaid blocks are reproduced verbatim below, with annotations explaining the pattern each
demonstrates.

---

#### 7.7.1 Tier-batch dispatch — parallel fan-out with cycle-back

**Pattern:** two parallel batches, one verifier, one cycle-back on failure.
**Routing mode:** `dynamic`
**Key features:** `==>` fan-out, subgraph parallel batches, single cycle-back targeting the
haiku batch (cheaper-first retry), verifier runs inline.

```mermaid
graph TD
    START((Start)) --> SPLIT[batch_split]

    subgraph haiku_batch_group[haiku_batch — parallel dispatch]
        HB[haiku-coder × N]
    end

    subgraph sonnet_batch_group[sonnet_batch — parallel dispatch]
        SB[sonnet-coder × M]
    end

    SPLIT ==> HB
    SPLIT ==> SB
    HB --> V[verifier]
    SB --> V
    V -.->|tasks_failed non-empty| HB
    V --> END((End))

    classDef haiku fill:#059669,stroke:#047857,color:#fff
    classDef sonnet fill:#2563eb,stroke:#1d4ed8,color:#fff
    classDef inline fill:#7280a4,stroke:#5a6378,color:#fff

    class HB haiku
    class SB sonnet
    class SPLIT,V inline
```

**Annotation:**

- `SPLIT[batch_split]` is the fan-out controller, styled `inline` — it runs in the coordinator
  session and divides the task list into tier-homogeneous batches before dispatching.
- `==>` arrows from SPLIT to both `HB` and `SB` indicate concurrent dispatch. Both batches
  start immediately after SPLIT completes; elapsed time is the max of the two batch durations,
  not their sum.
- `HB --> V` and `SB --> V` use sequential `-->` because the verifier waits for BOTH batches
  to complete before running (fan-in). The sequential arrows correctly imply "after" semantics
  in the convergence sense.
- `V -.->|tasks_failed non-empty| HB` is the cycle-back. The dotted arrow and its label echo
  the routing rule `Cycle-back if len(tasks_failed) > 0: re-run from haiku_batch`. The
  cycle-back targets only `HB` (haiku batch), not `SB` — the haiku batch is retried first
  because Haiku calls cost ~6× less than Sonnet calls.
- `V --> END((End))` is the happy-path terminus. After a clean verification, the workflow
  exits.
- The `classDef` block uses all three standard dispatch tiers (haiku, sonnet, inline). The
  `opus` class is defined in the full tier block but not applied here because no node in this
  workflow runs at Opus tier.

---

#### 7.7.2 Stage 3.5 plan review — sequential pipeline with single-shot cycle-back

**Pattern:** linear sequential pipeline, Opus-tier nodes, single-shot cycle-back on
curation insufficiency.
**Routing mode:** `sequential`
**Key features:** Opus nodes styled correctly, `cycle_max: 1` single-shot cycle-back, no
parallel dispatch, curator is the decision node.

```mermaid
graph TD
    START((Start)) --> PA[plan_author]
    PA --> OR[opus_reviewer]
    OR --> C[curator]
    C -.->|curation_quality == insufficient| PA
    C --> END((End))

    classDef opus fill:#7c3aed,stroke:#5b21b6,color:#fff
    classDef sonnet fill:#2563eb,stroke:#1d4ed8,color:#fff

    class PA,C opus
    class OR opus
```

**Annotation:**

- The pipeline is strictly sequential: `START → PA → OR → C → END`. Each node waits for its
  predecessor.
- All three agent nodes use the `opus` class (violet, `#7c3aed`). The coordinator (Opus 4.7
  default) runs `plan_author` and `curator` inline; `opus_reviewer` dispatches to the
  `cascade:cascade-plan-reviewer` subagent (also Opus 4.7). The color correctly signals to a
  reviewer that this workflow is Opus-heavy and therefore cost-elevated.
- `C -.->|curation_quality == insufficient| PA` creates the cycle-back. The label echoes the
  routing rule exactly: `Cycle-back if curation_quality == "insufficient": re-run from
  plan_author (max 1 cycle)`. The dotted style distinguishes the exceptional path from the
  normal `C --> END` path.
- `C --> END((End))` is the normal terminus. When `curation_quality == "sufficient"`, the
  workflow exits cleanly.
- Note: the `classDef sonnet` line is included in the block even though no node uses it. This
  is a style deviation from the strict "only define used classes" rule — the starter workflow
  keeps it for copy-paste convenience. Either approach is valid; the REQUIRED constraint is
  that every node that IS used appears in a `class` statement.

---

#### 7.7.3 Dimension scoring — cycle-until-done with inline control nodes

**Pattern:** batch-processing loop — inline partitioner, haiku subagent, inline validators,
repeat until exhausted.
**Routing mode:** `dynamic`
**Key features:** cycle-until-done (NOT cycle-back-on-failure), inline-heavy design, single
haiku subagent node, `nodes_remaining` drives loop termination.

```mermaid
graph TD
    START((Start)) --> BP[batch_partitioner]
    BP --> HDR[haiku_dimension_reasoner]
    HDR --> FV[format_validator]
    FV --> JW[jsonl_writer]
    JW -.->|nodes_remaining non-empty| BP
    JW --> END((End))

    classDef haiku fill:#059669,stroke:#047857,color:#fff
    classDef inline fill:#7280a4,stroke:#5a6378,color:#fff

    class HDR haiku
    class BP,FV,JW inline
```

**Annotation:**

- Three of the four agent nodes (`BP`, `FV`, `JW`) are `inline` — they run inside the runner
  process, not as subagent dispatches. Only `HDR` dispatches to a subagent
  (`haiku-toolkit:haiku-dimension-reasoner`). This design keeps per-cycle coordination cost low:
  the only subagent call is the scoring step.
- `JW -.->|nodes_remaining non-empty| BP` is the cycle-until-done edge. Unlike the
  tier-batch-dispatch cycle-back (which fires on failure), this cycle-back fires on normal
  progress — as long as there are nodes left to score. This is the correct shape for a
  "process-all" loop.
- The loop self-terminates: when `nodes_remaining` becomes empty after `jsonl_writer` runs,
  the routing rule `Cycle-back if len(nodes_remaining) > 0 AND ...` evaluates false, and the
  normal `JW --> END` edge fires.
- `classDef opus` and `classDef sonnet` are omitted here because no nodes use those tiers. The
  REQUIRED constraint is that the standard tier classes are defined for all tiers that appear
  in the workflow; tiers not present in the workflow may be omitted from the `classDef` block.
  (The "SHOULD include" wording in the tier-color spec means it is best practice to include all
  four definitions for copy-paste safety; the strict minimum is "at least the tiers that appear".)

---

### 7.8 Mermaid block checklist

A cascade-dialect `## Topology` Mermaid block is well-formed when all of the following hold:

| Check | Rule |
|-------|------|
| Has `START((Start))` | Exactly one terminal source node |
| Has `END((End))` | Exactly one terminal sink node |
| `START` connects to exactly one node | No fan-out from START |
| Every path reaches `END` | No dead-end nodes |
| Parallel fan-out uses `==>` | Sequential `-->` not used for parallel dispatch |
| Parallel fan-in uses `-->` | `==>` not used for fan-in convergence |
| Conditional edges use `-.->` with label | Dotted, never solid, for optional paths |
| `classDef` block present | At least the tiers used in the workflow |
| Every agent node has a `class` assignment | No unstyled agent nodes |
| Mermaid aliases use valid identifiers | No spaces or hyphens in aliases |
| Labels echo routing-rule predicates | Compressible, but semantically equivalent |

---

## 8. Workload-Dict Parser Specification

The hybrid-mode runner (`scripts/cascade_workflow.py`) extracts dispatch parameters from each
`def run_<agent_key>(state)` function in the `## Agent Nodes` block using a 5-step pipeline
described in this section. This section is the implementation contract for G2 — the parser
author should not need to invent any semantics beyond what is specified here.

**Why AST instead of regex:** early prototypes of the parser used regex to find the
`workload = {…}` assignment. Regex-based extraction fails reliably in four cases that appear
in the real starter workflows:

1. **Nested dicts:** `{"dimensions": {"score_floor": 0, "scale": 10}}` — a regex that matches
   on brace-depth can work for trivial cases but fails on any nesting beyond one level because
   brace-counting requires a state machine (which is a restricted form of a parser, not a regex).
2. **Multi-line workloads:** the `haiku_dimension_reasoner` workload spans 7 lines. A `.`
   pattern with re.DOTALL captures greedily and picks up the next function's body. Named
   anchors (`def run_`) can bound the match, but they require lookaheads that become
   unmaintainable at scale.
3. **Triple-quoted strings in comments:** if a docstring uses `"""..."""` inside the function
   body, regex must track string delimiters to avoid false positives — at that point the regex
   has become an ad-hoc parser with no guarantees.
4. **`state["field"]` references:** regex can find them but cannot evaluate them against the
   live state dict without building a second substitution pass — which requires knowing the
   exact AST structure anyway.

The Python `ast` module parses the function body into a validated tree with known node types.
The parser can walk the tree deterministically, reject forbidden constructs at known node types,
and extract the dict literal in O(n) in the size of the function body. This is the correct
tool.

**The function body beyond `workload = {…}` is documentation.** Comments, trailing code, and
docstrings after the workload assignment are read by human reviewers. The runner captures them
as the "guidance" section of the synthesized subagent prompt. They are never evaluated.

---

### 8.1 Parser contract overview

The parser operates in two phases:

**Phase 1 — Parse-time (static, file-load):** The parser reads the `.nof.md` file, locates
the `## Agent Nodes` fenced code block, extracts Python source text, identifies function
definitions, and for each function:
- validates the function signature matches the expected pattern
- locates the `workload = <dict>` assignment
- validates the dict literal against the AST node-type whitelist
- validates the `subagent_type` value against the subagent registry (if present)
- captures function docstring + trailing comments as guidance text

Any violation at parse-time raises a `NOFParseError` immediately. The runner aborts before
dispatch.

**Phase 2 — Dispatch-time (dynamic, per-cycle):** When the runner is about to dispatch a
node, it:
- resolves `state["<field>"]` references against the current state dict
- synthesizes the subagent prompt
- dispatches to the named subagent via the Agent tool wrapper

Any violation at dispatch-time raises a `NOFRuntimeError` with the node name and state
context. The runner applies the failure mode from `## Routing Rules` (accumulate to
`tasks_failed`, continue or abort per policy).

The `NOFParseResult` data structure (specified in §8.9) carries all parse-time outputs in a
form that the dispatch-time phase can consume without re-parsing the file.

---

### 8.2 Step 1 — Function discovery

**Goal:** identify all agent node functions in the `## Agent Nodes` block and validate their
signatures.

**Input:** the raw text content of the `## Agent Nodes` fenced code block (language identifier
`python`).

**Procedure:**

1. Extract the code block content between the opening ` ```python ` fence and the closing
   ` ``` ` fence. If no such block exists, raise:
   `NOFParseError: workflow "<name>" has no ## Agent Nodes python code block.`

2. Apply `ast.parse()` to the code block content. If `ast.parse()` raises `SyntaxError`,
   raise:
   `NOFParseError: ## Agent Nodes block is not valid Python. SyntaxError: <message>.`

3. Walk the top-level nodes of the parsed AST. For each `ast.FunctionDef` or
   `ast.AsyncFunctionDef`, extract:
   - `node.name` — the function name (e.g., `run_haiku_dimension_reasoner`)
   - `node.lineno` — source line number (for error messages)
   - `node.args` — argument list (for signature validation)

4. Validate the function name pattern: must match `^run_[a-z][a-z0-9_]*$`. Functions that
   do not match this pattern are not agent nodes and are silently ignored (they may be helpers
   defined in the block). Functions that match the pattern but fail subsequent validation raise
   `NOFParseError`.

5. Validate the function signature: the first argument MUST be named `state`. The type
   annotation is optional but if present, MUST be an `ast.Name` node (a simple class
   reference, not a subscript or union). The return annotation is optional but if present,
   MUST be `ast.Name` with id `dict`. Violations raise:
   `NOFParseError: function "run_X" has invalid signature. Expected: run_X(state[: TypeName]) -> dict:.`

6. **agent_key resolution:** strip the `run_` prefix from the function name and replace
   underscores with hyphens to recover the agent_key as it appears in the `agents:` frontmatter
   list. Example: `run_haiku_dimension_reasoner` → `haiku-dimension-reasoner`.

   Validate that the resolved agent_key appears in the `agents:` frontmatter list. If not,
   raise:
   `NOFParseError: function "run_X" resolves to agent_key "Y" which is not in the agents: frontmatter list.`

**Output:** a list of `AgentNodeDef` records, one per discovered function, in source order.

```python
@dataclass
class AgentNodeDef:
    function_name: str     # e.g., "run_haiku_dimension_reasoner"
    agent_key: str         # e.g., "haiku-dimension-reasoner"
    lineno: int            # line number in the code block
    ast_node: ast.FunctionDef
    raw_source: str        # verbatim function body text (for §8.9 forward-compat)
```

---

### 8.3 Step 2 — Workload extraction

**Goal:** locate the `workload = <dict_literal>` assignment in the function body and extract
the dict literal as an AST node.

**Why AST-level extraction:** the dict may be multi-line, may contain nested dicts, and may
contain `state["<field>"]` subscript references. String-based extraction cannot reliably
handle these cases (see §8 preamble for the four failure modes).

**Procedure:**

1. Walk the `ast.FunctionDef.body` list. Search for an `ast.Assign` node where:
   - `len(node.targets) == 1`
   - `node.targets[0]` is an `ast.Name` node with `id == "workload"`
   - `node.value` is an `ast.Dict` node (or an `ast.Constant` equal to `None` — see note)

   If no such assignment exists, raise:
   `NOFParseError: function "run_X" has no "workload = ..." assignment (line <L>).`

   If multiple such assignments exist (e.g., a conditional re-assignment), raise:
   `NOFParseError: function "run_X" has multiple "workload = ..." assignments. Only one is permitted.`

2. Validate the dict literal recursively against the AST node-type whitelist. Walk all
   keys and values of the `ast.Dict` and apply the following rules:

**AST node-type ALLOWLIST for dict keys and values:**

| AST node type | Allowed construct | Notes |
|---------------|-------------------|-------|
| `ast.Constant` | String, int, float, bool, None literals | `"text"`, `15`, `0.95`, `True`, `None` |
| `ast.Dict` | Nested dict literal | `{"key": "val"}` |
| `ast.List` | List literal | `["a", "b"]` (elements must also pass allowlist) |
| `ast.Tuple` | Tuple literal | `("a", "b")` (elements must also pass allowlist) |
| `ast.Subscript` | `state["<field>"]` reference | See §8.4; ONLY allowed when `ast.Subscript.value` is `ast.Name` with `id == "state"` |

**AST node types that are FORBIDDEN in workload dicts:**

| AST node type | Forbidden construct | Parse error message |
|---------------|---------------------|---------------------|
| `ast.JoinedStr` | f-string: `f"...{expr}..."` | `NOFParseError: f-string in workload dict at key/value "<repr>" is forbidden. Use state["<field>"] subscript references instead.` |
| `ast.Call` | Function call: `func(args)` | `NOFParseError: function call "<repr>" in workload dict is forbidden. Calls are not evaluated at dispatch time.` |
| `ast.Lambda` | Lambda: `lambda x: ...` | `NOFParseError: lambda in workload dict is forbidden. Use a state field reference.` |
| `ast.ListComp`, `ast.SetComp`, `ast.DictComp`, `ast.GeneratorExp` | Comprehension | `NOFParseError: comprehension in workload dict is forbidden. Materialize in a prior node or state field.` |
| `ast.IfExp` | Ternary: `a if cond else b` | `NOFParseError: ternary expression in workload dict is forbidden. Route via Routing Rules instead.` |
| `ast.BinOp` | Arithmetic: `a + b`, `a * b`, etc. | `NOFParseError: binary operator "<op>" in workload dict is forbidden. Pre-compute in state.` |
| `ast.Name` (non-state) | Name reference other than `state` | `NOFParseError: name reference "<name>" in workload dict is forbidden. Only "state" is allowed as a name.` |

**F-string rationale (critical):** f-strings (`ast.JoinedStr`) are the most tempting
forbidden construct because they feel like natural string interpolation. They are forbidden
because:
1. f-strings require expression evaluation at the point of string construction. The parser
   cannot evaluate them at parse-time (it doesn't have the runtime state).
2. The intended pattern — substituting state values into strings — is already handled by
   `state["<field>"]` subscript references. The resolved value is a Python object (string,
   int, list) that `json.dumps` serializes at dispatch time.
3. f-strings suggest the author expects expression evaluation inside the workload block. The
   hybrid-C semantics (decision #7) explicitly prohibit this: the workload block is data, not
   code.

**Output:** the `ast.Dict` AST node representing the workload literal, plus the line number of
the `workload = ...` assignment.

---

### 8.4 Step 3 — State reference resolution

**Goal:** substitute `state["<field>"]` references in the workload dict with values from the
live runtime state dict.

**Trigger:** this step runs at dispatch-time (Phase 2), not parse-time. The AST node extracted
in §8.3 is stored in the `NOFParseResult` and re-evaluated at dispatch time against the live
state.

**Procedure:**

1. Walk the `ast.Dict` node recursively. For each `ast.Subscript` node encountered:

   a. Confirm `ast.Subscript.value` is `ast.Name` with `id == "state"`. (This was validated at
      parse-time in §8.3, so this is a defense-in-depth check.)

   b. Confirm `ast.Subscript.slice` is `ast.Constant` with a string value. If not, raise:
      `NOFRuntimeError (workflow=<name>, node=<key>, line=<L>): state subscript key must be a string literal. Found: <repr>.`

   c. Extract the field name: `field = ast.Subscript.slice.value` (a string).

   d. Look up `state[field]` in the live state dict. If `field` is not in the state dict,
      raise:
      ```
      NOFRuntimeError (workflow=<name>, node=<key>, line=<L>): state field "<field>" not found at dispatch time.
      Available fields: [field1, field2, ...]
      ```
      The "Available fields" list is sorted alphabetically. This error message must include all
      available fields so a debugging human can immediately identify the typo or missing
      initialization.

   e. Substitute the `ast.Subscript` node with the resolved Python value.

2. After all substitutions, materialize the resolved AST dict into a Python dict:
   - `ast.Constant` → Python literal value
   - `ast.Dict` → Python dict (recursive)
   - `ast.List` → Python list (recursive)
   - `ast.Tuple` → Python tuple (recursive)
   - Substituted state values → already Python objects (pass through)

**Output:** a Python dict `resolved_workload` with all state references substituted by their
runtime values.

---

### 8.5 Step 4 — Subagent prompt synthesis

**Goal:** combine the resolved workload, the agent role prompt, and the function's guidance
text into the subagent prompt string.

**Prompt formula:**

```python
prompt = (
    f"{agent_role_prompt}\n\n"
    f"Workload:\n{json.dumps(resolved_workload, indent=2)}\n\n"
    f"Guidance:\n{guidance_text}"
)
```

Where:

- **`agent_role_prompt`** — the subagent's system-level role description, looked up from the
  subagent registry by `agent_key`. The registry maps agent_keys to their SKILL.md or
  agent-definition file paths; the runner reads and caches these at startup. Example: for
  `haiku-toolkit:haiku-dimension-reasoner`, the role prompt is the content of
  `plugins/haiku-toolkit/agents/haiku-dimension-reasoner.md`.

- **`resolved_workload`** — the Python dict produced by §8.4, serialized to JSON with
  `indent=2`. The 2-space indent makes the workload human-readable in the prompt, which
  matters because the subagent reads the prompt, and a readable workload reduces parsing errors.

- **`guidance_text`** — the concatenation of:
  1. The function docstring (if present), extracted via `ast.get_docstring(ast_node)`.
  2. Any comment block that appears AFTER the `workload = {...}` assignment in the function
     body, extracted from the raw source text using the line number of the workload assignment
     as the start boundary.

  The guidance text is read by the subagent as additional context. It typically explains
  return expectations, side effects, and postcondition documentation. This is the mechanism by
  which the "documentation beyond the workload block" (§8.8) reaches the subagent at runtime.

**Guidance text extraction:** extract comment lines from the raw function source starting at
the line immediately after the closing `}` of the `workload = {...}` assignment. A comment
line is any line whose first non-whitespace character is `#`. Trailing empty lines are stripped.

**Prompt injection safety:** the `agent_role_prompt` is read from a trusted file path
controlled by the repository. The `resolved_workload` is a JSON-serialized dict with no
string-interpolation risk (f-strings are forbidden in the workload block). The `guidance_text`
is extracted from the `.nof.md` file, which is version-controlled. None of these sources are
user-supplied at runtime. The runner does NOT perform any additional escaping or sanitization
of the prompt components.

---

### 8.6 Step 5 — Dispatch

**Goal:** send the synthesized prompt to the correct subagent via the cascade Agent tool
wrapper and collect the response.

**Subagent registry:**

The cascade subagent registry maps `subagent_type` values (as they appear in the workload
dict) to the dispatch mechanism:

| Registry key | Dispatch target | Notes |
|---|---|---|
| `haiku-toolkit:haiku-coder` | `plugins/haiku-toolkit/agents/haiku-coder.md` | Haiku 4.5; task executor |
| `haiku-toolkit:haiku-scout` | `plugins/haiku-toolkit/agents/haiku-scout.md` | Haiku 4.5; read-only analysis |
| `haiku-toolkit:haiku-dimension-reasoner` | `plugins/haiku-toolkit/agents/haiku-dimension-reasoner.md` | Haiku 4.5; v0.3.4 H1 |
| `cascade:sonnet-coder` | `.cascade/agents/sonnet-coder.md` | Sonnet 4.6; implementation |
| `cascade:cascade-coordinator` | `.cascade/agents/cascade-coordinator.md` | Opus 4.7 inline; orchestration |
| `cascade:cascade-plan-reviewer` | `.cascade/agents/cascade-plan-reviewer.md` | Opus 4.7; plan review |
| `cascade:sonnet-delegate` | `.cascade/agents/sonnet-delegate.md` | Sonnet 4.6; delegate tasks |
| `opus-inline` | (coordinator session; no dispatch) | Special — see below |

**The `opus-inline` special key:**

When a node's workload contains `"subagent_type": "opus-inline"` (or when no `subagent_type`
key is present and the node is classified as `inline` in the topology), the runner executes
the node in the coordinator session directly rather than spawning a subagent. The prompt is
still synthesized per §8.5, but it is passed as a continuation of the coordinator's existing
conversation rather than a new Agent tool call.

**Dispatch procedure:**

1. Look up `subagent_type` from the resolved workload dict.
   - If `subagent_type` is absent and the function has no `subagent_type` key anywhere in the
     workload at parse-time, classify the node as `inline`.
   - If `subagent_type` is present but not in the registry, raise at PARSE TIME:
     `NOFParseError: unknown subagent_key "<value>" in function "run_X". Registry has: [key1, key2, ...]`
     (This is a parse-time error because the registry keys are static — the runner can validate
     at load time without needing the runtime state.)

2. For non-inline nodes: invoke the Agent tool with:
   - `agent_definition_path` = the path from the registry
   - `prompt` = the synthesized prompt from §8.5
   - `timeout` = per the subagent tier default (haiku: 120s, sonnet: 300s, opus: 600s)

3. Collect the agent response. Parse the response as a Python dict (JSON). Merge the returned
   dict into the workflow state using the accumulator reducers from §5.

4. Append a `decisions_log` entry:
   ```python
   {"ts": "<ISO 8601>", "rule": f"dispatch:{agent_key}", "outcome": "ok" | "error"}
   ```

5. If the Agent tool raises an exception or times out:
   - Append to `tasks_failed`: `{"id": agent_key, "error": str(exception), "retry_count": N}`
   - Append to `errors`: a flat string summary
   - Apply routing rules from `## Routing Rules` to determine whether to retry, abort, or
     continue.

---

### 8.7 Failure mode table

The parser distinguishes between **parse errors** (static, at file-load) and **runtime errors**
(dynamic, at dispatch time). Parse errors abort immediately without any dispatch. Runtime
errors apply the workflow's routing rules.

| Mode | Error class | Trigger | Message format | Example |
|------|-------------|---------|----------------|---------|
| (a) Missing workload assignment | `NOFParseError` | `workload = ...` not found in function body | `NOFParseError: function "run_X" has no "workload = ..." assignment (line <L>).` | Author wrote the function but forgot the `workload =` line |
| (b) Workload not a dict literal | `NOFParseError` | `workload =` found but RHS is not `ast.Dict` | `NOFParseError: function "run_X" workload value must be a dict literal; found AST node type <type> at line <L>.` | `workload = build_workload(state)` — call in RHS |
| (c) State field not found | `NOFRuntimeError` | `state["<field>"]` references a key absent from live state | `NOFRuntimeError (workflow=<name>, node=<key>, line=<L>): state field "<field>" not found at dispatch time. Available fields: [...]` | `state["current_batch"]` referenced but `current_batch` not in initial state |
| (d) Unknown subagent key | `NOFParseError` | `subagent_type` value not in registry | `NOFParseError: unknown subagent_key "<value>" in function "run_X". Registry has: [haiku-toolkit:haiku-coder, cascade:sonnet-coder, ...]` | Typo: `"haiku-toolkit:haiku-coderr"` |

**Mode (a) — worked example:**

```python
# INCORRECT — will raise NOFParseError
def run_haiku_batch(state: TierBatchState) -> dict:
    tasks = state["haiku_tasks"]
    # Author forgot to define workload
    # NOFParseError: function "run_haiku_batch" has no "workload = ..." assignment (line 88).
```

**Mode (b) — worked example:**

```python
# INCORRECT — will raise NOFParseError
def run_haiku_batch(state: TierBatchState) -> dict:
    workload = build_dispatch_workload(state["haiku_tasks"])
    # NOFParseError: function "run_haiku_batch" workload value must be a dict literal;
    # found AST node type ast.Call at line 89.
```

**Mode (c) — worked example:**

```python
# Workload parsed cleanly; error fires at dispatch time when state is live
def run_batch_partitioner(state: DimensionScoringState) -> dict:
    workload = {
        "nodes_remaining": state["nods_remaining"],  # typo
        "batch_size": state["batch_size"],
    }
# NOFRuntimeError (workflow=dimension-scoring, node=batch_partitioner, line=89):
# state field "nods_remaining" not found at dispatch time.
# Available fields: [batch_size, batches_completed, cost_usd_so_far, current_batch,
#   decisions_log, errors, format_compliance_rate, node_ids, nodes_remaining,
#   output_path, tasks_completed, tasks_failed]
```

**Mode (d) — worked example:**

```python
# INCORRECT — will raise NOFParseError at file-load
def run_haiku_batch(state: TierBatchState) -> dict:
    workload = {
        "tasks": state["haiku_tasks"],
        "subagent_type": "haiku-toolkit:haiku-coderr",  # typo
    }
# NOFParseError: unknown subagent_key "haiku-toolkit:haiku-coderr" in function "run_haiku_batch".
# Registry has: [haiku-toolkit:haiku-coder, haiku-toolkit:haiku-scout,
#   haiku-toolkit:haiku-dimension-reasoner, cascade:sonnet-coder,
#   cascade:cascade-coordinator, cascade:cascade-plan-reviewer,
#   cascade:sonnet-delegate, opus-inline]
```

---

### 8.8 Hybrid-runtime semantics

**Decision #7 from the master plan:** the Python blocks in `## Agent Nodes` are "hybrid C"
— machine-readable pseudocode where the runner extracts `workload` dicts and synthesizes
subagent prompts, but the Python is never evaluated at runtime.

This section defines what "hybrid C" means concretely for the function body layout.

**Function body structure:**

```python
def run_<agent_key>(state: <WorkflowState>) -> dict:
    """Optional docstring — becomes part of guidance_text."""
    workload = {
        # key: value pairs (allowlist only — see §8.3)
        "key": state["field"],          # state reference — resolved at dispatch time
        "literal_key": "literal_value", # constant — passed through unchanged
    }
    # Comment block after workload assignment.
    # These comments become part of guidance_text and are dispatched to the subagent.
    # They document return expectations, side effects, and postconditions.
    # The runner reads but does not evaluate them.
    # Any trailing code after the comment block is also captured as documentation.
    pass  # trailing pass is valid; ignored by runner
```

**The three zones in a hybrid-C function:**

| Zone | Content | Runner treatment |
|------|---------|-----------------|
| Docstring (optional) | String literal immediately after `def` line | Included in `guidance_text`; sent to subagent |
| Workload assignment | `workload = { ... }` dict literal | Parsed, state-references resolved, JSON-serialized into prompt |
| Trailing body | Comments, `pass`, and any code after the workload | Included in `guidance_text`; sent to subagent; never executed |

**Why trailing code is permitted:** some authors may write `return` statements or variable
assignments after the workload block as pseudocode annotations of what the node is expected
to return. These are documentation, not instructions to the runner. The runner ignores them.
The guidance_text sent to the subagent includes them, which means a well-written trailing
block can describe return expectations that the subagent will honor.

**What the subagent does with guidance_text:** the subagent reads the `Guidance:` section of
its synthesized prompt as supplementary context. The subagent is expected to return a JSON
dict that merges into the workflow state. The guidance section tells the subagent:
- what accumulator fields to populate (e.g., `tasks_completed delta`, `cost_usd_so_far delta`)
- what state fields to overwrite (e.g., `current_batch (overwrite)`)
- any side effects expected (e.g., file writes, JSONL appends)

This is the mechanism by which the hybrid pseudocode "documents" the dispatch contract: the
human reads the comment block as documentation; the subagent reads the same text as guidance.
Both consumers are served by a single artifact.

**The "hybrid" in "hybrid C"** refers to the dual role: the `workload` assignment is machine-
read; everything else is human-read and subagent-read. The "C" distinguishes this from
"hybrid A" (pure natural language) and "hybrid B" (fully evaluated Python), both of which
were considered and rejected. See master plan locked decision #7.

---

### 8.9 Forward-compatibility for v0.5 `--compile` mode

**Opus review finding C7:** the NOF spec must document how the parser output preserves the
original function body unmodified so that v0.5's `--compile` mode can read it and emit literal
Python without re-parsing the `.nof.md` file.

**`NOFParseResult` data structure:**

```python
@dataclass
class NOFParseResult:
    """Full parse output for a single .nof.md file."""
    workflow_name: str
    frontmatter: dict                      # parsed YAML frontmatter
    state_schema_source: str               # raw text of the ## State Schema python block
    routing_rules_source: str              # raw text of the ## Routing Rules section
    agent_nodes: list[AgentNodeParseResult]

@dataclass
class AgentNodeParseResult:
    agent_key: str                         # e.g., "haiku-dimension-reasoner"
    function_name: str                     # e.g., "run_haiku_dimension_reasoner"
    lineno: int                            # line number in the code block
    workload_ast: ast.Dict                 # the parsed dict literal (unresolved)
    guidance_text: str                     # docstring + trailing comments
    raw_source: str                        # VERBATIM function body text, byte-exact from source
    subagent_type: str | None              # extracted from workload at parse time, or None if inline
```

**`raw_source` contract:**

The `raw_source` field contains the verbatim text of the function, extracted by slicing the
original source string using the line numbers from the AST. It is byte-exact: no
normalization, no tab expansion, no trailing-whitespace stripping. The only transformation
permitted is stripping the common leading indentation (i.e., `textwrap.dedent`), so that
`raw_source` parses cleanly as a standalone function definition.

This field exists SOLELY for v0.5 `--compile` mode. The v0.3.4 runner does not consume it
beyond storing it. v0.5 Track T reads `raw_source` from the `NOFParseResult` and emits it as
literal Python in the compiled workflow module, with the runner substituting real Python
dispatch calls for the `workload = {...}` block and the comment-based guidance.

**Preservation guarantee:** the parser MUST NOT modify or canonicalize the raw source. If a
future linter normalizes the `.nof.md` file (e.g., sorts dict keys, rewraps comments), the
`raw_source` field will reflect the normalized version — which is acceptable, because the
linter's output is the new canonical form. The parser is not responsible for preserving
pre-lint formatting.

---

### 8.10 Worked example — full parse trace

This section traces the complete 5-step parse pipeline for the `run_haiku_dimension_reasoner`
function from `dimension-scoring.nof.md`. One thoroughly annotated example is more useful than
three thin examples, so this section does not repeat the trace for the other starter workflows.

**Source input (verbatim from `dimension-scoring.nof.md`):**

```python
def run_haiku_dimension_reasoner(state: DimensionScoringState) -> dict:
    workload = {
        "nodes": state["current_batch"],
        "dimensions": 70,
        "output_format": "dict_then_jsonl",
        "staging_path": state["output_path"],
        "provider": "haiku",
        "model": "claude-haiku-4-5",
    }
    # Dispatched to haiku-toolkit:haiku-dimension-reasoner subagent.
    # The subagent writes a per-batch Python file (logs/scratch/batch_<N>_haiku.py)
    # AND appends to the staging JSONL at output_path with provider/model/scored_at columns.
    # Returns: tasks_completed delta (per-node IDs), cost_usd_so_far delta, errors delta.
```

---

**Step 1 — Function discovery:**

```
function_name:  "run_haiku_dimension_reasoner"
agent_key:      "haiku-dimension-reasoner"  (strip "run_", underscores → hyphens)
lineno:         95  (in the ## Agent Nodes code block)
signature:      state: DimensionScoringState -> dict  ✓ valid
frontmatter check: "haiku_dimension_reasoner" in agents: list → resolved to "haiku-dimension-reasoner" ✓
```

---

**Step 2 — Workload extraction:**

AST walk of `ast.FunctionDef.body`:

```
ast.Assign [line 96]
  targets[0]: ast.Name(id="workload")          ✓ target is "workload"
  value: ast.Dict                               ✓ value is dict literal
    keys:
      [0] ast.Constant(value="nodes")           ✓ string literal key
      [1] ast.Constant(value="dimensions")      ✓ string literal key
      [2] ast.Constant(value="output_format")   ✓ string literal key
      [3] ast.Constant(value="staging_path")    ✓ string literal key
      [4] ast.Constant(value="provider")        ✓ string literal key
      [5] ast.Constant(value="model")           ✓ string literal key
    values:
      [0] ast.Subscript(                        ✓ state reference
            value=ast.Name(id="state"),
            slice=ast.Constant(value="current_batch"))
      [1] ast.Constant(value=70)               ✓ int literal
      [2] ast.Constant(value="dict_then_jsonl") ✓ string literal
      [3] ast.Subscript(                        ✓ state reference
            value=ast.Name(id="state"),
            slice=ast.Constant(value="output_path"))
      [4] ast.Constant(value="haiku")           ✓ string literal
      [5] ast.Constant(value="claude-haiku-4-5") ✓ string literal

No forbidden AST node types detected. Workload extraction: ✓
```

---

**Step 3 — State reference resolution:**

Dispatch-time state (cycle 1, after `run_batch_partitioner` has set `current_batch`):

```python
state = {
    "node_ids": ["node_001", "node_002", ..., "node_115"],
    "nodes_remaining": ["node_016", ..., "node_115"],  # first 15 have been processed
    "batch_size": 15,
    "output_path": "mcps/claude_kg_truth/dimension_scores.haiku.jsonl",
    "current_batch": ["node_001", "node_002", ..., "node_015"],  # set by batch_partitioner
    "batches_completed": [{"batch_num": 0, "node_count": 15, "compliance_rate": 1.0, "cost_usd": 0.03}],
    "format_compliance_rate": 1.0,
    "tasks_completed": ["node_001", ..., "node_015"],
    "tasks_failed": [],
    "cost_usd_so_far": 0.03,
    "errors": [],
    "decisions_log": [{"ts": "2026-05-14T10:00:00Z", "rule": "dispatch:batch_partitioner", "outcome": "ok"}],
}
```

Resolution of `state["current_batch"]`:
```
field: "current_batch"  → state["current_batch"] = ["node_001", ..., "node_015"]  ✓
```

Resolution of `state["output_path"]`:
```
field: "output_path"  → state["output_path"] = "mcps/claude_kg_truth/dimension_scores.haiku.jsonl"  ✓
```

Resolved workload dict:

```python
resolved_workload = {
    "nodes": ["node_001", "node_002", "node_003", "node_004", "node_005",
              "node_006", "node_007", "node_008", "node_009", "node_010",
              "node_011", "node_012", "node_013", "node_014", "node_015"],
    "dimensions": 70,
    "output_format": "dict_then_jsonl",
    "staging_path": "mcps/claude_kg_truth/dimension_scores.haiku.jsonl",
    "provider": "haiku",
    "model": "claude-haiku-4-5",
}
```

---

**Step 4 — Subagent prompt synthesis:**

```python
agent_role_prompt = open("plugins/haiku-toolkit/agents/haiku-dimension-reasoner.md").read()

guidance_text = """
Dispatched to haiku-toolkit:haiku-dimension-reasoner subagent.
The subagent writes a per-batch Python file (logs/scratch/batch_<N>_haiku.py)
AND appends to the staging JSONL at output_path with provider/model/scored_at columns.
Returns: tasks_completed delta (per-node IDs), cost_usd_so_far delta, errors delta.
""".strip()

prompt = (
    f"{agent_role_prompt}\n\n"
    f"Workload:\n{json.dumps(resolved_workload, indent=2)}\n\n"
    f"Guidance:\n{guidance_text}"
)
```

Serialized workload section of the prompt (excerpt):

```
Workload:
{
  "nodes": [
    "node_001",
    "node_002",
    ...
    "node_015"
  ],
  "dimensions": 70,
  "output_format": "dict_then_jsonl",
  "staging_path": "mcps/claude_kg_truth/dimension_scores.haiku.jsonl",
  "provider": "haiku",
  "model": "claude-haiku-4-5"
}

Guidance:
Dispatched to haiku-toolkit:haiku-dimension-reasoner subagent.
The subagent writes a per-batch Python file (logs/scratch/batch_<N>_haiku.py)
AND appends to the staging JSONL at output_path with provider/model/scored_at columns.
Returns: tasks_completed delta (per-node IDs), cost_usd_so_far delta, errors delta.
```

---

**Step 5 — Dispatch:**

```python
subagent_type = resolved_workload.get("subagent_type")
# "subagent_type" is NOT in this workload dict.
# Lookup: no explicit subagent_type key → check topology styling.
# haiku_dimension_reasoner is styled `haiku` in the Mermaid classDef.
# Runner infers subagent_type from topology class: "haiku-toolkit:haiku-dimension-reasoner"
# (registry key matching the agent_key).

# Dispatch:
response = agent_tool.call(
    agent_definition_path="plugins/haiku-toolkit/agents/haiku-dimension-reasoner.md",
    prompt=prompt,
    timeout=120,  # haiku tier default
)

# Collect response (example):
response_dict = {
    "tasks_completed": ["node_001", "node_002", ..., "node_015"],
    "cost_usd_so_far": 0.03,
    "errors": [],
}

# Merge via accumulator reducers:
state["tasks_completed"] = state["tasks_completed"] + response_dict["tasks_completed"]
state["cost_usd_so_far"] = state["cost_usd_so_far"] + response_dict["cost_usd_so_far"]
state["errors"] = state["errors"] + response_dict["errors"]

# Log to decisions_log:
state["decisions_log"].append({
    "ts": "2026-05-14T10:02:35Z",
    "rule": "dispatch:haiku-dimension-reasoner",
    "outcome": "ok",
})
```

**Note on subagent_type inference:** the worked example shows that `subagent_type` is absent
from the workload dict for `run_haiku_dimension_reasoner`. The runner infers the dispatch
target from the topology's `class HDR haiku` styling combined with the agent_key. The explicit
`"subagent_type"` key in the workload dict is an OPTIONAL override; when absent, the runner
uses the agent_key-to-registry mapping directly. Both patterns are valid:
- Explicit: `"subagent_type": "haiku-toolkit:haiku-dimension-reasoner"` in the workload dict
- Implicit: agent_key `haiku-dimension-reasoner` → registry lookup → same result

The explicit form is preferred for clarity when the workload is read in isolation (e.g., in a
subagent prompt). The implicit form is acceptable when the agent_key is unambiguous and the
topology styling makes the tier obvious.

---

### 8.11 Implementation checklist for G2

G2 authors `scripts/cascade_workflow.py`. The following checklist confirms that the parser
spec in §8 is implementation-ready without additional semantic invention:

| Deliverable | Spec section | Status |
|-------------|-------------|--------|
| `NOFParseResult` and `AgentNodeParseResult` dataclass definitions | §8.9 | Specified — field names, types, and contracts locked |
| Function discovery regex pattern | §8.2 | `^run_[a-z][a-z0-9_]*$` — locked |
| agent_key resolution (strip prefix, underscores→hyphens) | §8.2 step 6 | Locked |
| Workload extraction: `ast.Assign` → `ast.Dict` | §8.3 step 1 | Locked |
| Workload allowlist: 5 node types | §8.3 step 2 table | Locked — no invention needed |
| Workload forbidden list: 7 node types + error messages | §8.3 step 2 table | Locked verbatim |
| State reference resolution: `ast.Subscript(Name("state"), Constant(str))` | §8.4 | Locked |
| `NOFRuntimeError` message format for missing field | §8.4 step 1d | Locked verbatim |
| Prompt formula: `agent_role_prompt + Workload + Guidance` | §8.5 | Locked |
| Guidance text extraction: docstring + post-workload comments | §8.5 | Locked |
| Subagent registry table (8 entries) | §8.6 | Locked |
| `opus-inline` special dispatch behavior | §8.6 | Locked |
| Parse error messages for all 4 failure modes | §8.7 | Locked verbatim |
| `raw_source` field: verbatim, `textwrap.dedent`, no normalization | §8.9 | Locked |
| Subagent_type inference when key absent from workload | §8.10 note | Specified — agent_key→registry fallback |
