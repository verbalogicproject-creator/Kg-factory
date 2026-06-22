<!-- This doc is written for an outside researcher (e.g. Perplexity Deep Research) -->
<!-- to find prior art, suggest alternatives, and identify possible simplifications. -->
<!-- It is intentionally self-contained — no project-specific context required. -->

# Recursive Graph Composition for AI Agent Design — A Formalization

> **Audience:** an outside researcher being asked to find prior art, parallel work in adjacent fields, alternative approaches I haven't considered, and places where the design might be over-engineered.
> **Date:** 2026-06-16. **Author context:** I'm building this as part of a personal full-stack project that already has working pieces; the formalization below is the design layer I want stress-tested before implementation.

## The vision in one paragraph

I want a visual editor where an **AI agent is a graph of typed nodes**, and **any node in that graph can itself be a graph** — recursively, all the way down to **atomic primitives** that are leaf markdown files. The same recursive structure applies to skills, workflows, tools, personas — anything composable. Every graph at any level is **isomorphic to a file on disk**: a graph IS a file, the file IS the source of truth, the visual canvas is one rendering of that file. The end state: a user can either compose agents top-down (start from a complete agent template, edit a sub-graph, ship a variant) or build bottom-up (assemble primitives into a sub-graph, into a skill, into an agent), with the **same primitives** reusable across all paths. Exporting any graph at any level produces a standalone file that downstream consumers (e.g. a coding assistant that expects markdown agent definitions) can load directly without knowing about the editor.

## The model — formal definitions

### Definition 1: Primitive

A **primitive** is an atomic typed unit. It has:
- A **type** drawn from a small declared taxonomy (e.g. `system-prompt`, `tool`, `model`, `permissions`, `trigger`, `output-sink`, `skill`, `workflow`, `rag`, `memory`, `validator`, `subagent-dispatch`, `effort`, `cost-ceiling`, `hard-gate`, `review-gate`).
- A **content payload** appropriate to its type (e.g. a `system-prompt` primitive contains markdown text; a `tool` primitive contains a tool identifier; a `model` primitive contains a tier name).
- A **single source file** (e.g. `tdd-enforcer.skill.md`) — the primitive's serialized form. Editing the file edits the primitive.

A primitive does *not* contain a sub-graph. It is the recursion base case.

### Definition 2: Composite (sub-graph)

A **composite** is a typed unit whose internal structure is a graph of other primitives and composites. It has:
- A **type** (same taxonomy as primitives — a composite of type `skill` is a richer skill than a primitive `skill`; both satisfy the `skill` slot in a parent graph).
- A **graph** — set of nodes + set of typed edges connecting them.
- A **single source file** — the composite's serialized form. The graph structure is encoded in the file.

Every node in a composite's graph is itself either a primitive OR another composite (whose own graph lives in its own file).

### Definition 3: Reference (the polymorphic ref)

A node in a graph is either **inlined** (its full content sits in the parent file) or **referenced** (its content lives in another file, and the parent file holds only a pointer). A reference is polymorphic — it can point to:
1. A **file** (`./skills/tdd-enforcer.skill.md`) — load that file to render the sub-graph.
2. A **directory bundle** (`./bundles/cookbook-rag/`) — load the bundle's manifest, treat the directory as a self-contained sub-system.
3. An **external resource** (`mcp://gemini-stack`, `https://api.example.com/spec`, `gguf://~/models/bge.gguf`) — load via the appropriate protocol.

All three target types must be schema-acceptable from day one even if only file refs are rendered initially. The polymorphism is what allows the system to scale from "a markdown file" to "a deployable bundled service" without changing the format.

### Definition 4: Recursion

A composite's graph contains references. Each reference resolves to another primitive or composite. Following references gives a directed acyclic graph (cycles forbidden by design — at composition time the editor must reject any ref that would close a cycle). The recursion bottoms out at primitives.

### Definition 5: Isomorphism

For any graph at any level, **there is exactly one file that represents it**, and any change to either the file or the visual canvas is reflected in the other (eventually — sync need not be live; explicit save/load is acceptable). This is a **graph ⇔ file isomorphism**.

## A concrete example (one of four day-one templates)

The **Code Implementer** agent — an agent that takes a spec and produces production code.

```
Code Implementer  (type: agent, file: code-implementer.agent.md)
├── system-prompt (primitive)    — "You are a code implementer..."
├── tool-set (primitive)         — {Read, Write, Edit, Bash}
├── permissions (primitive)      — allow: [src/**, tests/**], deny: [.env, secrets/**]
├── model (primitive)            — tier: sonnet, effort: medium
├── skill (composite ref → ./skills/tdd-enforcer.skill.md)
│   └── (drilling in opens the TDD enforcer's own graph:
│        ├── system-prompt (primitive) — "Hard rule: no production code before failing test..."
│        ├── workflow (composite)
│        │   ├── step: write-failing-test (primitive)
│        │   ├── step: verify-test-fails (primitive)
│        │   ├── step: write-minimal-impl (primitive)
│        │   └── step: verify-test-passes (primitive)
│        └── validator (primitive) — runs pytest; blocks if no test exists)
└── validator (primitive)        — command: "pytest -q", runs: post-action
```

Six nodes at the top level. One of them (`skill`) is a reference that drills into another graph with four primitives plus one composite (which itself contains four step primitives).

The user can:
- **Top-down**: open `code-implementer.agent.md` → swap the `skill` ref to point at a different skill file → save → export → use.
- **Bottom-up**: create new primitives (e.g. a custom validator) → assemble into a composite skill → ref into a new agent template.
- **Drill-and-tweak**: open the agent → double-click the `skill` node → land in `tdd-enforcer.skill.md` → edit one of its step primitives → save → the parent agent now uses the modified skill (because it refs the same file).

## The methodology — why both directions matter

**Top-down decomposition starts from working artifacts and discovers primitives empirically.** I have ~20 working agents in my existing system and want to figure out the *real* primitives by decomposing them. Forward-design from imagined primitives produces speculative architecture; backward-decomposition from real agents produces load-bearing architecture. The primitives that fall out of decomposing 10 real agents are the ones you actually need.

**Bottom-up composition validates the primitive set covers new shapes.** Once primitives are defined, building a *new* agent from scratch using only those primitives is the test. If you have to invent a new primitive type to express a real agent, your taxonomy is incomplete. If you never use one of your declared primitives in real agents, it's speculative and should be cut.

Both directions exercise the same primitive library. The library is the contract.

## The export contract

For each composite/primitive at any level, the source file must be:
- **Self-describing** — a consumer can read the file alone (without the editor, without the library, without the recursion resolved) and get useful information.
- **Standalone-loadable** — for top-level agents, the file must be loadable by an external coding-assistant tool that knows about a specific markdown+frontmatter format. The graph metadata is in unknown frontmatter fields the consumer will ignore.
- **Round-trip-safe** — load file → render in editor → no edits → export → diff against original is empty.

This implies a *layered* file format:
- **Layer 1 (standard):** the part downstream consumers care about — YAML frontmatter fields they recognize, markdown body they read verbatim.
- **Layer 2 (extension):** the part only the editor cares about — additional frontmatter keys holding the graph structure, references, layout hints.
- **Layer 3 (presentation, optional):** a derived form — e.g. a mermaid code block at the bottom of the markdown, regenerated on demand, for humans browsing the file without the editor.

Three audiences, one file, no fork.

## Open questions I want outside perspective on

These are the places I'm genuinely unsure or where prior art likely exists that I'm not seeing:

### 1. Has this exact recursion-with-file-isomorphism been done?

I know of:
- **LangGraph** (graph workflows for agents, but typically code-defined, not file-isomorphic)
- **ComfyUI** (visual node graphs for image gen — single-level, no recursive sub-graphs that I'm aware of)
- **Node-RED** (visual flows for IoT — supports subflows but not file-isomorphic in my sense)
- **n8n** (similar to Node-RED; subworkflows exist; file isomorphism is partial)
- **Smalltalk image-based development** (composability + persistence, but no file-per-graph)
- **Plan 9 / Unix "everything is a file"** (philosophical ancestor)
- **Harel statecharts** (hierarchical state machines — formal recursion model)
- **Cypher / RDF / property graphs** (data model for graphs but not the visual+file isomorphism)

**Question:** is there a project that has done recursive-graph-as-file with file-as-standalone-artifact and built an editor on top? If so, what did they learn? If not, what's the closest analog and why didn't they go further?

### 2. Where does the recursion break down in practice?

In theory the recursion is unbounded. In practice:
- Drilling 5+ levels deep is probably a sign of bad decomposition.
- Wide graphs (50+ nodes at one level) become unreadable.
- Cycles are forbidden but the user can construct near-cycles via deep refs.

**Question:** are there empirical guidelines from visual programming research about graph readability, depth limits, and complexity caps? What's the largest graph that's been shown to be human-editable in practice?

### 3. Inline vs. reference — when does each win?

A node can be inlined (full content in parent file) or referenced (`ref: ./other-file.md`). Trade-off:
- **Inline**: one file holds everything; no broken refs; cohesive editing; bigger files; harder to reuse.
- **Reference**: small files; reusable across many parents; risk of broken refs; harder to read a single agent in isolation.

**Question:** is there research on the *threshold* — when is a sub-component small enough to inline vs. big enough to reference? In programming languages, the analog is "inline a function vs. break it out." Software engineering has lots of opinions but few measurements.

### 4. Multi-purpose surface — pitfalls?

The same graph serves three purposes:
- **Editing surface** (drag nodes, connect edges)
- **Runtime surface** (animated execution, data flowing through edges)
- **Source surface** (the file format)

**Question:** what failure modes does multi-purposing a single representation tend to surface? Is there a known anti-pattern here? My intuition is that the editing surface and runtime surface conflict subtly (e.g. layout for clarity vs. layout for flow visualization) — has this been studied?

### 5. The right base case for primitives

I have ~16 candidate primitive types. Some likely collapse during decomposition (e.g. `hard-gate` might be just an edge attribute, not a node). Some are speculative (e.g. `cost-ceiling` is real but might be a property of `model` rather than its own primitive).

**Question:** is there a methodology for *minimizing* a typed primitive set while preserving expressive completeness? Combinator calculus and Forth's primitive-set design have addressed this for code; is there an analog for declarative graph systems?

### 6. Standardization vs. custom format

I plan to invent a custom file format (markdown + YAML frontmatter with a `graph:` extension block). Alternatives:
- **JSON Canvas** (Obsidian's format) — open standard, mature, but the graph is the source, not the markdown
- **Quarto / RMarkdown** — multi-language code blocks; established ecosystem
- **YAML/JSON-only** — no markdown; cleaner but loses the prompt-body-as-content advantage
- **Org-mode** — Emacs's nested-document format; old, deep, structurally similar

**Question:** for "graph that is also a standalone markdown artifact," is there an existing standard I should adopt instead of inventing? What are the tradeoffs?

### 7. Where do *I* tend to over-engineer?

I'm aware of two failure modes in my own design:
- **Premature primitivization** — declaring a primitive type before any real agent needs it.
- **Inflexible composition rules** — restricting which primitive types can be parent-of-child (e.g. "a `skill` cannot contain another `skill`") because it feels clean, then regretting it when a real composition needs the freedom.

**Question:** what other failure modes are common in visual-graph-composition systems that I should specifically watch for? Are there documented post-mortems from projects that pursued similar designs and hit walls?

## What I am NOT asking about

To focus the research, here's what's already decided and shouldn't be re-litigated:

- **Choice of underlying graph library**: I have one (React Flow / xyflow) and it works.
- **Choice of LLM provider**: agnostic; the format encodes "model tier," providers slot in behind.
- **Choice of language/stack**: TypeScript + Python; not changing.
- **Whether to use markdown for prompts**: yes; downstream consumer (Claude Code) requires it.
- **Whether visual editing is worth doing at all**: yes; the project is committed.
- **Authentication, multi-user, cloud sync**: out of scope until the local-single-user version works.

## What would be most valuable from outside research

Three concrete deliverables, ordered by usefulness:

1. **A short list of 3-5 projects** that have built something structurally similar (recursive graph composition with file isomorphism, visual editor on top of a markdown-or-similar standard, or hierarchical state machines with visual surfaces). For each: what they got right, what they got wrong, what I should steal, what I should avoid.

2. **A pointed critique of the open questions above** — particularly questions 2 (recursion depth), 3 (inline vs. reference threshold), and 5 (minimum viable primitive set). Even a "here's how the field thinks about this" framing would help.

3. **An honest answer on question 6** — am I inventing a custom format unnecessarily? If so, which existing standard would I most likely regret not adopting?

Adjacent areas the researcher might find prior art in that I might have missed: graph rewriting systems, term rewriting, hierarchical task networks (HTNs in AI planning), block-based programming environments (Scratch, Snap!, Blockly), petri nets, dataflow programming languages (LabVIEW, Pure Data, Max/MSP), visual logic programming (Prograph), GraphQL schema-as-graph, and the "code as data" tradition (Lisp, Smalltalk).

Thank you. I'd rather have a concise honest report that names two or three sharp insights than a long synthesis. If the answer to "has this been done" is "yes, see project X" I'd rather know that than be told my approach is novel when it isn't.
