Recursive Graph Composition for AI Agent Design — Research Findings & Stress Test
Executive Summary
Your design sits at the intersection of four prior-art traditions — Harel statecharts, Pure Data/Max subpatches, XState/Stately, and ComfyUI's new blueprint/subgraph system — none of which hits the exact combination you describe (recursive graph + file isomorphism + markdown-as-body + polymorphic refs), but each of which got 70–90% of the way there and has documented failure modes worth stealing. The closest living analog is the Stately.ai editor for XState (visual canvas → JSON export, bidirectional, hierarchical); the closest structural ancestor is Pure Data (patch-is-file, subpatch-is-node, unlimited nesting). Google's new Open Knowledge Format (OKF) is the most directly relevant format precedent, published June 12 2026, and may render your custom-format question partially moot. ComfyUI shipped recursive subgraph blueprints in frontend v1.27.7 (2025) and already ran into the exact "shared vs. independent instance" problem you will face. The short list of sharp insights is in the next five sections.
1. Prior Art: Projects That Got Close
Pure Data / Max MSP — The Strongest Structural Ancestor
Pure Data (Pd) is the most direct prior art for your recursion-as-file principle. In Pd, a patch is a file and a file is a runnable program; an [pd subpatch] node encapsulates another patch, and crucially all three variants (ad hoc, external, abstraction) look identical from the parent graph[^1]. This is your polymorphic ref: a node that looks the same regardless of whether its contents are local or external. The key insight Pd discovered: abstractions (reusable external patches) work beautifully; ad hoc subpatches create the "invisible implementation" problem — you can't tell from the parent canvas what is inside unless you double-click. Pd solved this partially with bpatcher (shows subpatch contents inline) vs. patcher (hides them)[^2]. Your "drill-and-tweak" workflow is exactly Pd's navigation model.
What Pd got wrong: layout is purely for editing clarity; when a patch runs, execution order is determined by the graph structure, but the visual layout does not communicate this — users must mentally simulate execution[^3]. This is your open question 4 (multi-purpose surface) manifesting in a 30-year-old system. The lesson: edit-time layout and runtime execution order are genuinely in tension, and Pd never resolved it.
XState + Stately.ai Editor — The Closest Modern Analog
XState/Stately is structurally your closest living counterpart[^4]. The Stately editor provides a drag-and-drop visual canvas where hierarchical statecharts (nested states, all the way down) are built visually and exported bidirectionally as JSON[^5][^6]. It supports export to JSON, JavaScript, TypeScript, Mermaid, and markdown summaries[^5]. The key difference: Stately's file is a serialized machine definition, not a document consumed by a downstream tool. Your layered format (Layer 1 for downstream, Layer 2 for the editor) is a design Stately did not need because they control both producer and consumer. Stately proves that visual ↔ file round-tripping at scale is tractable; study their graph serialization carefully.
What Stately got wrong: hierarchical statecharts often produce deeply nested visual trees that become unreadable at 3+ levels[^7]. The visual metaphor — containment boxes inside boxes — breaks down at depth because containment implies mutual exclusivity of siblings, which is not always what users mean. Your taxonomy is richer (a skill inside a skill is not the same constraint as a substate inside a state), and you should define visual semantics for edge types carefully from day one.
ComfyUI Subgraph/Blueprint System — The Most Actionable Failure Lessons
ComfyUI shipped recursive subgraph nesting in frontend v1.27.7 (mid-2025)[^8][^9] and immediately ran into a split that you will face: "changes propagate automatically to all instances" vs. "cloned subgraphs remain independent for customized variations"[^9]. This is your inline vs. reference problem (Q3) expressed in practice. ComfyUI's solution was a two-mode system: a blueprint subgraph node that shares one source (your ref: case) and an unpacked/cloned subgraph that is fully inlined. Users found the shared-vs-independent distinction confusing, requiring an explicit "unpack subgraph" operation[^10].
The ComfyUI subgraph format stores graph structure in JSON, UI metadata in the same file, and execution-only metadata in a separate stripped form for the backend[^11][^12]. This two-layer split (UI format vs. execution format) is exactly your Layer 1/Layer 2 distinction — and they found it necessary. Their blueprint format stores subgraph definitions in a definitions.subgraphs field inside the parent JSON, not as separate files[^12] — which means no independent file identity for subgraphs, preventing your bottom-up reuse pattern. This is one of the design decisions you should specifically not copy.
Harel Statecharts / SCXML — The Formal Foundation
David Harel's 1987 statecharts paper is the formal ancestor of your recursion model[^13]. Statecharts introduced hierarchy, concurrency, and communication into state machines; the key formal result is that hierarchical depth reduces the number of transitions needed (exponential reduction in some cases)[^14]. SCXML (W3C standard, XML-based) provides a file format for Harel statecharts with <state src="external.scxml"> for referencing external sub-machines[^15] — this is your file-reference polymorphism in a 20-year-old standard.
What SCXML demonstrates: the src attribute for referencing external state files works in theory but has limited tool support because editors optimized for SCXML either ignore it or require the full tree to be resident at edit time[^16]. The lesson is that your polymorphic ref must be declared as a first-class concept in the editor, not an afterthought — otherwise tools and users will treat references as a power-user feature and fall back to inlining everything.
Hierarchical Task Networks (HTN) — The AI Planning Parallel
HTN planning (widely used in game AI, military planning systems) is structurally isomorphic to your composite/primitive split[^17][^18]. In HTN, a non-primitive task decomposes recursively into subtasks via methods; primitive tasks are atomic actions — exactly your composite/primitive taxonomy. HTN implementations like fluid-hierarchical-task-network[^19] and visual editors like maksmaisak/htn[^20] have built graph editors on top of HTN definitions. The key HTN insight relevant to your Q5 (minimum primitive set): HTN practitioners discovered that the set of primitive operators rarely changes once stabilized, but methods (compositions) evolve constantly. Your "top-down decomposition from 20 real agents" methodology is exactly the HTN field's recommendation for grounding a task library.
2. Recursion Depth: Empirical Guidelines (Q2)
The human factors research gives a consistent answer across multiple independent studies.
The practical ceiling for human-navigable graph depth is 3–4 levels. The evidence:
Graph visualization studies find that people have "significant difficulty" finding paths in node-link diagrams with more than 50 nodes and even low-density graphs with more than 100 nodes[^21]. At a single canvas level, 20–30 nodes is the practical readability limit before visual complexity degrades task performance.
Human working memory holds approximately 7 ± 2 chunks (Miller's law)[^22][^23], but in graph navigation the effective limit is lower because each level requires maintaining context of the levels above.
Experienced LabVIEW and Pd users report that going beyond 3–4 levels of subVI/subpatch nesting becomes cognitively expensive regardless of how good the naming is[^1]. The navigation breadcrumb (your planned navigation bar) helps but does not eliminate the cost.
The "cognitive dimensions" framework (Green & Petre, 1996)[^24] identifies viscosity (resistance to change) and hidden dependencies as the primary failure modes of hierarchical visual systems; both increase super-linearly with depth.
Concrete design implications for your system:
The 5+ level depth case is not a recursion failure but a decomposition smell. Rather than forbidding it, surface it: add a depth indicator and a lint warning ("this ref chain is 5 levels deep — consider flattening") without blocking the user. The warning should fire at the type level (a skill composite that contains another skill composite that contains a third is almost certainly over-engineered), not just at numeric depth.
For width (nodes per level), empirical graph readability research suggests keeping any single canvas level under 20 nodes for comfortable task performance[^25][^26]. Your Code Implementer example has 6 top-level nodes — that is well within the comfort zone and is a good calibration target for template design.
3. Inline vs. Reference Threshold (Q3)
This is the best-studied of your open questions, with a recent empirical answer.
The 2026 eye-tracking study on Extract Method vs. Inline Method (32 developers, published Feb 2026) found that extraction improved performance and reduced visual effort for complex code (time decreased up to 78.8%, regressions down 84.6%), but hurt performance for simple cases (time increased up to 166.9%, regressions up 200%)[^27]. The mechanism: even with meaningful names, developers frequently switched back and forth between call sites and extracted definitions — the navigation overhead swamps the benefit for small components.
The practical rule that falls out of this research:
For your system, the default should be reference, inline should be explicit. The reason: your primitives are leaf markdown files that downstream consumers (Claude Code) will read directly. If you inline everything, round-trips break because the editor must faithfully reproduce content that was never in a separate file. References are architecturally more honest about the multi-consumer nature of your format.
The ComfyUI experience reinforces this: they started with inline-by-default (everything inside the parent JSON) and had to add a separate reference/blueprint mechanism when users needed reuse[^28]. Starting with reference-by-default avoids that retrofit.
4. Multi-Purpose Surface Pitfalls (Q4)
This is the most thoroughly documented failure mode in the visual programming literature.
LabVIEW's 30-year struggle is the canonical case study. LabVIEW has the same three surfaces you describe — edit mode (block diagram), runtime mode (front panel), and file (VI format) — and they conflict in precisely the ways you anticipate. A long-standing user complaint (still open in NI forums as of 2019) is that front panel size in edit mode must be manually managed relative to runtime size, causing layout work to break when switching modes[^29]. Node-RED, when discussing separation of editor GUI from runtime GUI, explicitly references LabVIEW as the template for why the surfaces need to be architecturally separated, not just visually toggled[^30].
The specific conflicts to design for:
Layout for clarity vs. layout for flow: In edit mode, you want to arrange nodes for human readability (related nodes close together, visual breathing room). In runtime mode, you want to visualize data flowing through the graph (animation, highlighting active nodes, status badges). These two goals produce different optimal layouts. The proven solution is to store layout separately from the graph structure (layout is Layer 2 metadata, not semantic data) so it can be overridden in runtime mode without corrupting the edit-time arrangement. ComfyUI does exactly this — their execution format strips all UI layout data[^11].
Source editing vs. visual editing: When the user edits the file directly (e.g., in VS Code) and then opens the editor, the editor must reconcile the file change without corrupting layout metadata. The round-trip-safe requirement you already identified is the right constraint; the implementation implication is that your visual canvas must treat file-derived content as authoritative and regenerate layout from content on load, not attempt to preserve layout across external edits.
"God view" drag vs. drilldown execute: At runtime, you may want to animate execution across the full recursive graph (e.g., show which sub-graph is currently executing). This requires resolving all refs at render time — which is expensive if the ref tree is large. The solution used in Stately and LabVIEW: runtime animation is always opt-in and shallow (only the current active level is animated; parent levels show a static "active" badge rather than deep animation).
5. Minimum Viable Primitive Set (Q5)
Your 16-candidate primitive list is almost certainly 4–6 primitives too many. The evidence and methodology:
The HTN lesson: after decomposing real-world domains, HTN practitioners consistently find that the primitive operator set stabilizes at 8–15 operators for complex domains, but the initial estimates always overshoot by 30–50%[^18]. Over-declaration happens because designers conflate "things I can imagine needing" with "things real agents use."
The combinator calculus parallel: the SK combinator system shows that any lambda expression can be expressed with exactly two combinators (S and K)[^31][^32]. Forth's minimal instruction set was derived empirically — Chuck Moore stripped everything that could be derived from combinations of simpler operations. The methodology for your case: for each candidate primitive type, ask "can this be expressed as an edge attribute or a composition of other primitives?"
Applying this test to your 16 candidates:
This collapses 16 to approximately 11–12, with workflow as the one to watch during empirical decomposition. If your 20 existing agents consistently express sequential steps inside skills as a distinct pattern, workflow earns its own type. If they don't, merge it.
The general methodology: Green's cognitive dimensions framework recommends that a notation's "role-expressiveness" — the degree to which the visual form of an element conveys its role — is maximized when the primitive set is minimal[^24]. Every type you add reduces role-expressiveness because the user must carry a larger mental vocabulary.
6. Format Question: Should You Adopt an Existing Standard? (Q6)
Short answer: adopt OKF's conventions for the markdown+frontmatter layer but invent the graph extension layer. Do not adopt JSON Canvas. Do not adopt SCXML.
Google Open Knowledge Format (OKF) — Published June 12, 2026
This is the most important recent development for your decision. Google Cloud published OKF v0.1 on June 12 2026[^33][^34] as a vendor-neutral open standard for agent-consumable knowledge as markdown files with YAML frontmatter. Its structure: type, title, description, resource, tags, timestamp in frontmatter; free-form markdown body; ordinary markdown links between files create an untyped directed graph[^33][^35]. Bundles are directories, a log.md tracks history, an index.md provides progressive disclosure.
OKF is structurally identical to your Layer 1 + partial Layer 2. The frontmatter fields are a subset of what you need; the graph-relationship model (markdown links as untyped edges) is intentionally minimal. The specification explicitly says edge types are expressed in the prose body, not in frontmatter[^35]. You can extend OKF's frontmatter with your graph: key without breaking OKF consumers (they will ignore the unknown field). This is the "layered file format" strategy you already planned — OKF just gives you a community anchor point for Layer 1.
Recommended approach: declare your format as "OKF-compatible with graph extension." Your downstream consumer (Claude Code) already works with markdown+frontmatter. OKF is already supported by Google's Knowledge Catalog and growing tool support[^33]. Riding OKF gives you interoperability at Layer 1 at zero cost.
JSON Canvas — Reject
JSON Canvas (Obsidian's open standard)[^36][^37] stores the canvas as the source of truth, with markdown content inside the canvas file. This inverts your model. A community issue on the Advanced Canvas plugin explicitly articulates the problem: JSON Canvas has "poor extensibility, no versioning, difficult to link to subtitles"[^38] and a proposed fix is exactly your markdown-with-frontmatter format. You would be solving a problem JSON Canvas users already recognize. Use your format; don't migrate to JSON Canvas.
SCXML — Useful for vocabulary, not for format
SCXML is too XML-heavy and too state-machine-specific for your use case. Its src attribute for referencing external files is the one concept worth borrowing (you've already arrived at the same design independently)[^15]. The broader ecosystem is mature but targets reactive systems, not agent composition.
The Agent Definition Format Landscape
The markdown+YAML frontmatter pattern for agent definitions is now the de-facto standard across Claude Code sub-agents[^39], GitHub Copilot agents[^40], and the emerging AGENTS.md open standard under the Linux Foundation (60,000+ projects as of early 2026)[^41]. Your format is already in good company. The Open Agent Specification from Oracle (October 2025) defines standalone agents in YAML; it is more structured but loses the human-readable markdown body[^41]. Your format's advantage over pure YAML is exactly what you identified: the prompt body is native markdown, which downstream consumers (and LLMs) can read directly without deserialization.
7. Where You Tend to Over-Engineer (Q7)
Beyond the two failure modes you already identified, the visual programming literature documents three more that match your profile:
Premature Type Proliferation
You have already named "premature primitivization" — this is the most common failure mode in notation design. Green and Petre's cognitive dimensions framework names it "secondary notation" failure: when the taxonomy has too many types, users stop trusting the visual encoding and resort to naming conventions or comments to carry the semantic weight[^24]. The early warning sign: if you find yourself adding suffixes like -skill-v2 to file names to distinguish variations, your type taxonomy is not doing its job.
The Single Representation Trap
The LabVIEW/Node-RED literature identifies a specific failure mode when a single file serves as both the authoritative source and the editor's working state: the editor accumulates layout and state metadata that is semantically meaningless but becomes entangled with the content[^42]. The safest architecture is to keep layout data strictly in Layer 2 and write a function that can regenerate a valid Layer 1+2 file from Layer 1 content alone (treating layout as always-regenerable). Test this function early — it is your round-trip-safety guarantee and your corruption recovery path.
Composition Rules That Are "Clean" But Wrong
Your stated concern about "restricting which primitive types can be parent-of-child" is well-founded. The software design literature (Parnas, 1972; Newman on microservices) consistently finds that the right modular boundary is about hiding change, not about structural purity[^43]. A skill containing another skill should be allowed if real agents need it — the restriction should come from your decomposition experiments, not from aesthetic preference. XState made this mistake with its statechart containment semantics: compound states imply mutual exclusivity of children, which is formally clean but led users to abuse parallel states for cases that were just "related" not "exclusive"[^44].
Over-Indexing on Bottom-Up Construction
Your document correctly identifies both directions, but the failure mode is spending disproportionate design time on bottom-up "assemble primitives from scratch" because it feels like rigorous engineering. The HTN planning field learned that bottom-up construction from a library of primitives is rarely how real users work in practice — they start from a working agent and tweak it (your top-down path)[^18]. Design your editor so that the top-down path (open template, swap a ref, export) takes fewer clicks than bottom-up. The bottom-up path validates your primitive set but is not the primary user workflow.
8. Concrete Recommendations
File Format
---
# Layer 1 — downstream consumers (Claude Code, OKF-compatible tools)
type: agent                          # OKF type field
title: Code Implementer              # OKF title
description: "Takes spec, produces production code"  # OKF description
tags: [coding, tdd, implementation]  # OKF tags

# Layer 2 — editor-only graph extension (ignored by Layer 1 consumers)
graph:
  id: "550e8400-e29b-41d4-a716-446655440000"
  version: 1
  nodes:
    - id: n1
      type: system-prompt
      inline: true           # content below in body
    - id: n2
      type: skill
      ref: ./skills/tdd-enforcer.skill.md
  edges:
    - from: n1
      to: n2
      type: augments
  layout:
    n1: {x: 100, y: 80}
    n2: {x: 100, y: 200}

# Layer 3 (optional, regenerated on demand)
mermaid: |
  graph TD
    n1[system-prompt] --> n2[skill: tdd-enforcer]
---

You are a code implementer...
This format is OKF-compatible (Layer 1 fields pass validation), editor-native (Layer 2 graph block), and human-browsable (Layer 3 mermaid regenerated on export).
Cycle Detection
Your DAG constraint is correct and important. Implement it as a topological sort check at ref-resolution time, not at save time. Save time checks are necessary but not sufficient — you can construct near-cycles through indirect refs across a large library. A ref-resolution cache with cycle detection on first traversal gives you both performance and safety.
Instance Identity for References
ComfyUI's shared-vs-cloned split is the hard UX problem you will face first. The recommendation: adopt copy-on-write semantics for composites. When a user double-clicks a ref to enter a subgraph and makes an edit, prompt: "Edit shared original (affects all parents) or fork a copy?" This surfaces the tradeoff at the moment of decision rather than requiring the user to understand it in the abstract.
Depth Lint Rules
Add three lint warnings (non-blocking, surfaced as editor annotations):
Depth > 3: "This ref chain is N levels deep. Consider flattening."
Width > 20: "This graph has N nodes. Consider grouping into a composite."
Unused primitive type: "Type cost-ceiling declared but not instantiated in any agent. Consider collapsing into model."
Summary of Prior Art Table
References
F-Intro-PD.ppt
VISUAL PROGRAMMING:
Proceedings of the International Conference on New Interfaces for Musical Expression - 30 May - 1 June 2011
GitHub - statelyai/xstate: State machines, statecharts, and actors for ... - Statecharts are a formalism for modeling stateful, reactive systems. This is useful for declarativel...
Stately.ai - Export as markdown stories, Mermaid drawings, or JSON documents that can be copied into issues and p...
XState Docs | Visual editor - Documentation for XState: State Machines and Statecharts for the Modern Web
Statecharts: hierarchical state machines - Hacker News - XState, a JS/TS library for authoring, executing, and visualizing state machines/statecharts: reacti...
Subgraph - Simplify your workflow - ComfyUI Official Documentation - An introduction to the Subgraph feature in ComfyUI, including how to create, navigate, and manage su...
Introducing Subgraphs: A Powerful New Feature Coming to ComfyUI - Subgraphs support nearly unlimited nesting, enabling: Utility libraries. Complex abstractions. Share...
Subgraph Feature - Workflow Organization Tool in ComfyUI - Explains how to use the Subgraph feature in ComfyUI, including creation, navigation, and management ...
Workflow JSON Format | Comfy-Org/ComfyUI | DeepWiki - This document describes the JSON structure used to define ComfyUI workflows. A workflow specifies a ...
workflow_templates/docs/BLUEPRINTS.md at main - GitHub - Blueprint files use the native ComfyUI subgraph format. This is the same format exported by ComfyUI ...
STATE CHARTS: A VISUAL FORMALISM FOR COMPLEX SYSTEMS - We present a broad extension of the conventional formalism of state machines and state diagrams, tha...
GitHub - billbudge/JSStatecharts: Statechart editor - Statechart editor. Contribute to billbudge/JSStatecharts development by creating an account on GitHu...
SCXML Format — HSMCPP documentation - Read the Docs - SCXML stands for State Chart XML: State. It is an XML-based markup language that provides a generic ...
Taking SCXML to the next level - SCXML is a file format to describe state machines. Although it’s widely used, there’s a lack of good...
Microsoft PowerPoint - HTN-Planning.ppt
An Overview of Hierarchical Task Network Planning - arXiv.org
GitHub - ptrefall/fluid-hierarchical-task-network: A simple HTN planner based around the principles of the Builder pattern. - A simple HTN planner based around the principles of the Builder pattern. - ptrefall/fluid-hierarchic...
Hierarchical Task Networks Planning AI
Network Visualization Scalability and Cognitive Load - An empirical paper investigates node-link network visualization scalability through cognitive load, ...
The Magical Number Seven, Plus or Minus Two - Wikipedia - It is often interpreted to argue that the number of objects an average human can hold in short-term ...
Human Working Memory - an overview | ScienceDirect Topics - The capacity of human working memory is typically around seven plus or minus two items. ... While so...
Usability Analysis of Visual Programming Environments
Exploring the limits of complexity: A survey of empirical studies ongraph visualisation
[PDF] Perception of Animated Node-Link Diagrams for Dynamic Graphs - Our study also includes two different graph layouts—a fixed layout and a force-directed layout— so t...
An Eye Tracking Study on the Extract vs. Inline Methods - arXiv.org - Developers often extract methods to improve readability, understanding, and reuse, while inlining ke...
Subgraph blueprints - ComfyUI Official Documentation
We need to uncouple the "edit mode" FP size from the "run mode ... - Go to VI Properties > Window Run-Time Position, change the Position value to 'Custom' or 'Centered',...
Separation of runtime GUI from editor - General - Node-RED Forum - In LabVIEW, your "virtual instrument" always has 2 separate views. One is the design view, that desc...
Implementing a Functional Language with Graph Reduction
arXiv:2406.14305v1  [cs.LO]  20 Jun 2024
How the Open Knowledge Format can improve data sharing - Learn how the Open Knowledge Format helps secure data sharing and improves collaboration across team...
OKF — The Markdown Spec for Humans and AI Agents - Open Knowledge Format — The open spec for AI-consumable knowledge as markdown files.
技術調査 - OKF (Open Knowledge Format) - Zenn
Announcing JSON Canvas: an open file format for infinite ... - The Obsidian Canvas file format is now called JSON Canvas and has its own site, specification, and o...
JSON Canvas: How to Build Interoperable Infinite Canvas Apps with ... - JSON Canvas is an open file format created to solve this. Originally built for Obsidian, it's now MI...
[FR] Markdown-Based File Format for Canvas · Issue #163 · Developer-Mike/obsidian-advanced-canvas - Background The current JSON-based Canvas file format has several issues: Poor Extensibility: No stan...
Create custom subagents - Claude Code Docs
awesome-copilot/instructions/agents.instructions.md at main - GitHub - Community-contributed instructions, agents, skills, and configurations to help you make the most of ...
Agent Configuration as Code: Declarative Definitions and ... - Zylos - How infrastructure-as-code principles are being adapted for AI agent systems, enabling version-contr...
Version 0.17 part 2 - Find out more on the blog
Module Decomposition | Synapse Studios Standards - Development practices, design guidelines, and best practices at Synapse Studios.
# Hierarchical state nodes - Documentation for XState: State Machines and Statecharts for the Modern Web
[PDF] Pure Data - Washington
Export as code - Stately.ai - You can export as code from Code panel or the menu alongside the machine name in the machines list. ...