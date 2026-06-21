<!-- last-verified: 2026-06-16 -->
> Parent: [docs/architecture/README.md](README.md) · Schema: [agent-md-format.schema.json](agent-md-format.schema.json) · Cycle plan: `~/.claude/plans/polymorphic-finding-hamming.md` § Cycle 5.5

# `.agent.md` Format Spec — Graph + Markdown + Mermaid Hybrid

```yaml
ai_card:
  id: agent-md-format.v1
  kind: file_format_spec
  audience: [human, ai_agent, graph_rag]
  status: spec_locked_implementation_in_progress
  owner_area: agentic-studio
  format_files:
    - docs/architecture/agent-md-format.md
    - docs/architecture/agent-md-format.schema.json
  consumed_by:
    - modules/agentic-studio/src/agent-md/parse.ts
    - modules/agentic-studio/src/agent-md/serialize.ts
    - modules/agentic-studio/src/canvas/AgentTemplateCanvas.tsx
    - ~/.claude/agents/<name>.md  (Claude Code direct consumer)
  provides:
    - "graph-as-file" isomorphism
    - byte-portable agent definition for Claude Code
    - sub-graph drill-down via ref polymorphism
    - round-trip-safe edit/export contract
  depends_on:
    - YAML 1.2
    - CommonMark
    - JSON Schema 2020-12
  safe_edit_points:
    - examples
    - prose explanations
  risk_areas:
    - schema changes that break round-trip
    - Claude Code frontmatter field drift
  last_verified: 2026-06-16
```

## Why this format

Atlas wants AI agents (and skills, workflows, tools, RAG configs, etc.) to be **graphs of typed primitives** editable on a visual canvas — but also **standalone files** that downstream consumers (notably Claude Code's `~/.claude/agents/`) can load without knowing the editor exists.

The format threads three audiences through one file:

| Audience | Reads | Ignores |
|---|---|---|
| Claude Code (consumer) | Frontmatter `name`, `description`, `tools`, `model`, `color`, `effort`, `skills` + markdown body | Frontmatter `graph_format`, `type` (as Claude Code doesn't use it), `graph`, `tags`, `resource`, `timestamp`, `title` |
| OKF-aware tooling | Frontmatter `type`, `title`, `description`, `tags`, `resource`, `timestamp` + markdown body | Frontmatter `graph_format`, `graph` (unknown extension fields) |
| Graph editor (our tool) | Frontmatter `graph_format`, `type`, `graph` + body anchors | Everything else, except for round-trip preservation |
| Humans browsing in plain markdown viewers | Markdown body + (optional) trailing mermaid block | YAML frontmatter visually but it's still informative |

One file. Three views. No fork.

## File anatomy

```markdown
---
# === Layer 1: Claude-Code-compatible frontmatter ===
name: code-implementer
description: Writes production-quality code from an approved spec...
tools: Read, Write, Edit, Bash
model: sonnet
color: orange
effort: medium

# === Layer 2: Graph editor extension (Claude Code ignores unknown fields) ===
graph_format: kg-factory/1.0
type: agent                         # one of: agent | skill | workflow | tool | rag | permissions | persona
graph:
  layout: dagre-LR
  nodes:
    - id: persona
      type: system-prompt
      anchor: "#role"               # links node to a markdown section below
      label: "Implementer Persona"
    - id: tooling
      type: tool-set
      tools: [Read, Write, Edit, Bash]
    - id: perms
      type: permissions
      allow_paths: [src/**, tests/**]
      deny_paths: [".env", "secrets/**"]
    - id: model
      type: model
      tier: sonnet
      effort: medium
    - id: tdd
      type: skill
      ref: "./skills/tdd-enforcer.skill.md"
      label: "TDD Enforcer"
    - id: gate
      type: validator
      command: "pytest -q"
      runs: post-action
  edges:
    - { from: tooling, to: persona, kind: equips }
    - { from: perms,   to: tooling, kind: gates }
    - { from: tdd,     to: persona, kind: pre-condition, animated: true }
    - { from: persona, to: model,   kind: configures }
    - { from: gate,    to: persona, kind: post-condition, animated: true }
---

# Code Implementer {#role}

You are a code implementer in the NLKE-cascade system. Your job is to take an
approved plan and produce production-quality code...

(rest of system prompt body — exactly what Claude Code reads as system instructions)

## Graph (auto-rendered)

```mermaid
graph LR
  tooling[Read/Write/Edit/Bash] -->|equips| persona[Implementer Persona]
  perms[Path Gate] -->|gates| tooling
  tdd[Skill: TDD-Enforcer] -.->|pre-condition| persona
  persona -->|configures| model[Sonnet 4.6]
  gate[Validator: pytest] -.->|post-condition| persona
```
```

## Layer 1 — Claude-Code-compatible frontmatter (also Open Knowledge Format v0.1)

These fields are consumed by **Claude Code** (`~/.claude/agents/<name>.md` direct load) and by **OKF-aware tooling** (Google's [Open Knowledge Format v0.1](https://github.com/google/open-knowledge-format), published 2026-06-12). The format **must preserve their semantics byte-for-byte**.

| Field | Required | Type | Source | Notes |
|---|---|---|---|---|
| `name` | yes | string | Claude Code | Stable identifier. Used to address the agent in Claude Code. Slug-shaped. |
| `type` | yes | enum | OKF | `agent` \| `skill` \| `workflow` \| `tool` \| `rag` \| `permissions` \| `persona`. Renamed from `kind` in v1.0 for OKF alignment. |
| `description` | yes | string | both | One-paragraph description of when to use this artifact. |
| `title` | optional | string | OKF | Human-readable title (often a Title-Cased version of `name`). |
| `tags` | optional | string[] | OKF | Free-form labels for catalog navigation. |
| `resource` | optional | string | OKF | URI pointer to canonical source. Distinct from graph-node `ref`. |
| `timestamp` | optional | string | OKF | ISO 8601, when this artifact was authored or meaningfully changed. |
| `tools` | optional | string \| string[] | Claude Code | Comma-separated or array of Claude Code tool names. |
| `model` | optional | string | Claude Code | Tier: `haiku`, `sonnet`, `opus`. |
| `color` | optional | string | NLKE-cascade | UI hint convention. |
| `effort` | optional | string | Claude Code | `minimal` \| `low` \| `medium` \| `high`. |
| `skills` | optional | string[] | NLKE-cascade | List of skill IDs — declarative imports. |

## Layer 2 — Graph editor extension

These fields are **ignored by both Claude Code and OKF** (unknown frontmatter fields are tolerated) and **owned by the editor**.

| Field | Required | Type | Notes |
|---|---|---|---|
| `graph_format` | yes | string | `kg-factory/<major.minor>`. Current: `kg-factory/1.0`. Editor refuses unknown formats. |
| `graph` | yes | object | The graph definition. Detailed below. |

### `graph.layout` (optional)

Hint for the editor's auto-layout. Values: `dagre-LR`, `dagre-TB`, `force`, `manual`. Default `dagre-LR`. If `manual`, nodes must each have a `position: {x, y}`.

### `graph.nodes` (required, array)

Each node has:

| Field | Required | Type | Notes |
|---|---|---|---|
| `id` | yes | string | Unique within this graph. |
| `type` | yes | enum | One of the 16 primitive types (see below). |
| `label` | optional | string | Display label. Defaults to `type` if absent. |
| `position` | optional | `{x, y}` | Required only if `layout: manual`. |
| `anchor` | optional | string | `#section-id` link to a markdown section in this file's body. Selecting the node in the editor scrolls the body to that anchor. |
| `ref` | optional | string | Polymorphic reference — see § Ref Polymorphism. Mutually exclusive with type-specific content fields. |
| (type-specific) | varies | varies | Each primitive type declares its own fields. See § Primitive Catalog. |

### `graph.edges` (required, array)

Each edge has:

| Field | Required | Type | Notes |
|---|---|---|---|
| `from` | yes | string | Source node id. |
| `to` | yes | string | Target node id. |
| `kind` | optional | enum | Edge semantic: `equips` \| `gates` \| `configures` \| `pre-condition` \| `post-condition` \| `dispatches-to` \| `produces` \| `consumes` \| `references`. |
| `label` | optional | string | Display label. |
| `animated` | optional | bool | Cosmetic — CSS-keyframe animated dot traveling the edge. Default `false`. |

## Layer 3 — Markdown body (system prompt + optional mermaid render)

The markdown body after the frontmatter is **what Claude Code reads as the agent's system prompt**. It must remain valid markdown.

**Anchors:** sections within the body can be tagged with `{#section-id}` (CommonMark trailing-attribute syntax) so graph nodes can `anchor:` into them. The convention: each `system-prompt` node should `anchor:` into the section that holds its content.

**Auto-generated mermaid block (optional):** trailing `## Graph (auto-rendered)` fenced `mermaid` block. Regenerated on-demand from `graph:` block (NOT live-mirrored — see § Round-Trip Contract). Skip entirely if the user prefers a clean body.

## Primitive catalog (16 types)

Grouped by intent. Day-one renders the bold types; the rest are schema-accepted but un-rendered until cycle-2.

**Content primitives:**
- **`system-prompt`** — `{anchor?}`. Content lives in the markdown body at `anchor`.
- **`custom-instructions`** — `{anchor?}`. Per-agent overrides layered on `system-prompt`.
- **`skill`** — `{ref?}` to another `.skill.md` file OR inline `{anchor?}` for trivial skills.
- **`workflow`** — `{ref?}` to a `.workflow.md` or `.nof.md` file.

**Resource primitives:**
- **`model`** — `{tier: 'haiku'|'sonnet'|'opus'|'gemini-flash'|'gemini-pro'|'webllm'|'gguf', effort?: 'minimal'|'low'|'medium'|'high', cost_ceiling_usd?: number}`.
- **`tool-set`** — `{tools: string[]}`. Bundle of Claude Code tools (Read, Write, etc.). Single tool can also be its own node type below.
- `tool` — `{tool: string, config?}`. Single specific tool with config.
- **`rag`** — `{collection: string, retrieval_strategy: 'hybrid'|'cosine'|'bm25', budget_tokens?: number, ref?: string}`. Knowledge surface.
- `memory` — `{store: 'ephemeral'|'persistent', key?: string}`. Per-agent state. (cycle-2)

**Boundary primitives:**
- **`permissions`** — `{allow_paths?: string[], deny_paths?: string[], allow_tools?: string[], allow_hosts?: string[]}`. Capability gate.
- **`trigger`** — `{mode: 'manual'|'cron'|'webhook'|'sag-event-subscription', cron?: string, subscription_kind?: string, webhook_url?: string}`.
- **`output-sink`** — `{target: 'file'|'rag-db'|'sag-event'|'notification', path?, collection?, kind?, channel?}`.

**Process primitives:**
- **`validator`** — `{command?: string, runs: 'pre-action'|'post-action', blocking: bool}`. Pre/post-condition checks.
- `hard-gate` — `{condition: string, blocks_downstream: bool}`. Edge attribute primitive. (cycle-2)
- **`subagent-dispatch`** — `{role: string, model_tier: string, max_concurrent?: number, scope: 'fresh-context'|'inherited'}`.
- `review-gate` — `{reviewers: string[], severity_thresholds: {critical: 'block'|'warn', ...}}`. (cycle-2)

**Tuning primitives:**
- `effort` — usually attached to `model`, not its own node. Standalone form: `{level: 'minimal'|'low'|'medium'|'high'}`.
- `cost-ceiling` — usually attached to `model`. Standalone: `{usd: number, scope: 'per-call'|'per-graph'|'per-session'}`. (cycle-2)

## Ref polymorphism

A node's `ref` field can target one of three things; all three are schema-accepted from day-one even if only file refs render initially.

| Form | Example | Day-one rendering |
|---|---|---|
| **File** | `./skills/tdd-enforcer.skill.md` | Yes — loads the file, renders sub-graph |
| **Directory bundle** | `./bundles/cookbook-rag/` | Schema-accepted; placeholder render in editor (label + "bundled service" icon); cycle-2 introduces bundle-manifest parsing |
| **External resource** | `mcp://gemini-stack`, `https://api.example.com/spec`, `gguf://~/models/bge.gguf` | Schema-accepted; placeholder render; cycle-2 introduces protocol-specific loaders |

## Round-trip contract

For any file at any kind level, the following must hold:

1. `parse(file_text)` → returns typed `{frontmatter, graph, body, mermaid?}` object.
2. `serialize(parsed_object)` → returns file text.
3. `parse(serialize(parse(file_text)))` returns a deep-equal structure to the first parse.
4. `serialize(parse(file_text))` returns the original file text **modulo**:
   - Trailing whitespace normalization (line endings, final newline)
   - Auto-generated mermaid block IF the user just ran "regenerate mermaid"
   - Nothing else

This means: load a file, do nothing, export → the diff against original is zero or only line-ending normalization.

## Anchor mechanism

Markdown sections in the body use `{#anchor-id}` trailing attributes:

```markdown
# Code Implementer {#role}

You are a code implementer...

## When invoked {#when-invoked}

You are called when:
- A plan has been approved
- ...
```

Graph nodes reference these anchors via `anchor: "#role"`. The editor uses anchors to:
- Scroll the body pane to the section when a node is selected.
- Detect orphaned content (body sections not anchored by any node — flag as candidate to delete or as forgotten metadata).
- Detect orphaned nodes (nodes with `anchor:` pointing to non-existent sections — schema error).

## Examples (4 day-one templates, abbreviated)

Full templates ship in `modules/agentic-studio/templates/`. Headers below.

### `sag-event-notifier.agent.md`

```yaml
name: sag-event-notifier
description: Subscribes to a SAG event kind; on match, formats and posts to a sink.
model: haiku
graph_format: kg-factory/1.0
type: agent
graph:
  nodes:
    - {id: trig, type: trigger, mode: sag-event-subscription, subscription_kind: meta.error_captured}
    - {id: filt, type: validator, command: "severity in ['fatal','error']", runs: pre-action, blocking: true}
    - {id: sys,  type: system-prompt, anchor: "#role"}
    - {id: mdl,  type: model, tier: haiku}
    - {id: snk,  type: output-sink, target: notification, channel: hub-toast}
    - {id: prm,  type: permissions, allow_tools: [WebFetch]}
  edges:
    - {from: trig, to: filt, kind: produces, animated: true}
    - {from: filt, to: sys, kind: pre-condition}
    - {from: sys, to: mdl, kind: configures}
    - {from: mdl, to: snk, kind: produces, animated: true}
    - {from: prm, to: sys, kind: gates}
```

### `code-implementer.agent.md`

(Full structure shown in § File Anatomy above.)

### `rag-backed-domain-expert.agent.md`

```yaml
name: rag-backed-domain-expert
description: Answers questions grounded in an indexed knowledge collection.
model: sonnet
graph_format: kg-factory/1.0
type: agent
graph:
  nodes:
    - {id: sys,  type: system-prompt, anchor: "#role"}
    - {id: rag,  type: rag, ref: "./rag/gemini-stack-collection.rag.md"}
    - {id: ci,   type: custom-instructions, anchor: "#cite-policy"}
    - {id: mdl,  type: model, tier: sonnet, effort: low}
    - {id: prm,  type: permissions, allow_tools: [Read]}
  edges:
    - {from: rag, to: sys, kind: equips}
    - {from: ci, to: sys, kind: configures}
    - {from: sys, to: mdl, kind: configures}
    - {from: prm, to: sys, kind: gates}
```

### `multi-agent-coordinator.agent.md`

```yaml
name: multi-agent-coordinator
description: Dispatches tier'd subagents through a cascade plan.
model: opus
effort: high
graph_format: kg-factory/1.0
type: agent
graph:
  nodes:
    - {id: sys,  type: system-prompt, anchor: "#role"}
    - {id: mdl,  type: model, tier: opus, effort: high}
    - {id: cp,   type: skill, ref: "./skills/cascade-plan.skill.md"}
    - {id: tr,   type: skill, ref: "./skills/task-router.skill.md"}
    - {id: sd,   type: skill, ref: "./skills/sonnet-delegate.skill.md"}
    - {id: disp, type: subagent-dispatch, role: implementer, model_tier: haiku, scope: fresh-context, max_concurrent: 3}
    - {id: prm,  type: permissions, allow_tools: [Task, Read, Write, Bash]}
  edges:
    - {from: cp, to: sys, kind: equips}
    - {from: tr, to: sys, kind: equips}
    - {from: sd, to: sys, kind: equips}
    - {from: sys, to: mdl, kind: configures}
    - {from: sys, to: disp, kind: dispatches-to, animated: true}
    - {from: prm, to: sys, kind: gates}
```

## Validation rules

The parser MUST enforce:

1. **`graph_format`** matches `kg-factory/1.x` — refuse other formats.
2. **`kind`** is one of the declared values.
3. **`graph.nodes[].id`** are unique within a graph.
4. **`graph.edges[].from/to`** reference declared node ids (no dangling).
5. **No cycles** in the edge graph (DAG enforcement).
6. **`anchor:`** values match existing `{#id}` markers in the body.
7. **`type`** is one of the 16 primitive types.
8. **Type-specific field validation** per § Primitive Catalog.
9. **`ref:`** is well-formed (file path, directory ending in `/`, or scheme://...).
10. **Claude Code fields** (`name`, `description`) are non-empty strings.

Failure to validate raises a structured error with the offending field path and line number.

## Versioning

`graph_format: kg-factory/<major>.<minor>`. Minor bumps are additive (new optional fields, new primitive types). Major bumps may rename or remove fields; migration script ships alongside.

This document represents `kg-factory/1.0`.

## See also

- [`modules/agentic-studio/src/agent-md/`](../../modules/agentic-studio/src/agent-md/) — parser + serializer implementation
- [`modules/agentic-studio/templates/`](../../modules/agentic-studio/templates/) — 4 day-one templates
- [`modules/agentic-studio/library/`](../../modules/agentic-studio/library/) — primitive library (skills, tools, rag, permissions)
- [`docs/architecture/sag-as-diagnostic-substrate.md`](sag-as-diagnostic-substrate.md) — the substrate this format integrates with
- [`docs/plans/recursive-graph-composition-formalization-2026-06-16.md`](../plans/recursive-graph-composition-formalization-2026-06-16.md) — the conceptual paper that motivated this format
