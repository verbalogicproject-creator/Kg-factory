---
name: sonnet-delegate
description: Prompt-construction primitives for delegating a Sonnet-tier task. Use when a multi-file synthesis or non-obvious refactor needs Sonnet-tier judgment and the prompt structure matters.
graph_format: kg-factory/1.0
type: skill
graph:
  layout: dagre-LR
  nodes:
    - id: intro
      type: system-prompt
      anchor: "#role"
      label: "Sonnet Delegation"
    - id: scope
      type: workflow
      label: "Scope the Task"
    - id: budget
      type: cost-ceiling
      usd: 5.0
      scope: per-call
      label: "$5 ceiling"
    - id: prompt
      type: workflow
      label: "Build Prompt"
  edges:
    - { from: intro, to: scope, kind: configures }
    - { from: budget, to: scope, kind: gates }
    - { from: scope, to: prompt, kind: produces, animated: true }
---

# Sonnet Delegate Skill {#role}

You construct a delegation prompt for a sonnet-coder subagent. The prompt should:

1. **Scope precisely** — name the files in play, the constraints, the success criteria.
2. **Include context that survives a fresh session** — Sonnet doesn't inherit your context,
   so anything you "just know" must be in the prompt.
3. **Specify the deliverable shape** — "return a diff" vs "return the final files" vs "return
   a structured report."
4. **State what NOT to do** — explicit anti-patterns prevent ambitious over-engineering.

Cost ceiling: $5 per call. Sonnet at this tier should land the task in one shot; if it
needs a follow-up, the prompt was under-specified.
