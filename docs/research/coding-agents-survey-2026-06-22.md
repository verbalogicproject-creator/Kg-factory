# Coding Agents Survey — Adoption Recommendations for kg-factory

**Date:** 2026-06-22
**Method:** 4 parallel WebSearch passes across 20 coding agents, June 2026.
**Scope:** For each agent, one block of *what makes it special* (grounded in current docs/blogs/changelogs) and *what kg-factory can adopt* (tied to existing primitives: `.agent.md`, SAG/Declarum events, RAG studio, code-RAG, Hub-as-DAW, Atlas console, `provider_router.py`).

---

## Executive summary

Twenty competitors fall into four lanes (browser-based generators, IDE-integrated coding agents, CLI/terminal agents, OSS extensible platforms), but the *convergent* design moves across all four lanes are what matter for kg-factory. Three patterns recur strongly enough that they're effectively industry consensus by mid-2026:

1. **`AGENTS.md` is becoming the multi-vendor lingua franca.** Copilot, Cursor, Windsurf, Claude Code, Gemini Code Assist, Jules, Cline, Continue.dev, OpenCode, OpenHands all converge on a repo-local markdown contract describing how agents should behave in this project. kg-factory's `.agent.md` is functionally the same primitive at the same scope. Publishing a one-file `AGENTS.md` projection from `.agent.md` gives free interop with 10+ external agents — the highest-ROI move in this survey.

2. **Plan-then-act with explicit approval gates is winning.** Windsurf's Cascade plan, Gemini's Agent Mode plan-for-approval, Copilot's `copilot/*` branch sandboxing, Cline's Plan/Act mode split, Roo Code's boomerang sub-scopes, Devin's multi-step pre-plan, Replit's Design Mode — every serious agent now offers a plan-before-execution surface. kg-factory already has this for *graph mutations* via `/api/ai/proposals` → `/approve`. Generalizing the proposal/approve idiom to *all* declared agent actions via a new SAG kind closes the gap.

3. **Declared, machine-readable surfaces beat free text.** Bolt's capability manifest, v0's component registry, OpenHands' append-only EventLog, Continue's `config.yaml` role routing, Cursor's `.cursor/rules/*.mdc` per-glob loading, Amazon Q's `toolsSettings` allow/deny lists — the products that *win* do it by making one slice of the environment declared and queryable, not a free-form prompt. This is literally the SAG/Declarum thesis being independently validated by competitors who didn't read the substrate-methodology paper.

The five most adoptable primitives are summarized in the next section.

---

## Adoption ranking — effort × leverage

| Rank | Move | Source(s) | Effort | Leverage | kg-factory home |
|------|------|-----------|--------|----------|------------------|
| 1 | Publish `AGENTS.md` projection from `.agent.md` | Copilot, Cursor, Jules, Windsurf, OpenHands | Low | High | `.agent.md` loader emits `AGENTS.md` on save |
| 2 | "Insert marker, never delete" condensation rule for SAG audit log | OpenHands | Low | High | New SAG kind `meta.context_condensed` |
| 3 | Static `toolsSettings`-style allow/deny lists in `.agent.md` frontmatter | Amazon Q, Cline, Claude Code | Low | High | Extend `.agent.md` schema; SAG enforces |
| 4 | Role-based model routing (`chat`/`edit`/`embed`/`rerank`) in `.agent.md` | Continue.dev, Tabnine | Low | Medium | Mirror `provider_router.py` for generation |
| 5 | Typed `@`-mention chat surface backed by SAG deixis | Cursor, Continue.dev, Windsurf | Medium | High | Hub chat input + `sag_resolve_paths` backend |
| 6 | Per-tool `requires_approval` boolean + non-overridable destructive denylist | Cline | Low | High | SAG event kind metadata + emit-gate |
| 7 | Devin-style playbooks as SAG event kinds | Devin AI | Medium | High | New kinds: `playbook.{run_start,step,complete}` |
| 8 | Aider PageRank repo-map as second code-RAG retriever | Aider | Medium | High | New retriever in code-RAG bundle; pure-Python |
| 9 | Boomerang parent/subtask context isolation via nested SAG scopes | Roo Code | Medium | Medium | `sag_query_focus` push/pop |
| 10 | Atomic checkpoints bundling code+data+agent context | Replit Agent | High | Medium | New SAG kind `meta.checkpoint` over dual backends |
| 11 | OpenCode's ACP as Hub↔studio transport | OpenCode | High | High | Major arch decision; unlocks editor-agnostic Hub |
| 12 | Capability/constraint manifest declared at studio level | Bolt.new | Low | Medium | Studio `env_class` field; SAG refuses incompatible agents |
| 13 | Statusline surfacing SAG session_id, backend, pending proposals | Claude Code | Low | Low | Ship `.claude/statusline.sh` |
| 14 | Read-only subagent variants with cheaper model routing | Claude Code | Low | Medium | `.agent.md` `mode: reader` profile + tool-strip |
| 15 | MCP-tool-invoking hooks auto-recording sessions as SAG breadcrumbs | Claude Code | Low | Medium | `PreToolUse` hook calling `sag_emit_event` |

Items 1-4 are *land-this-week* moves; nothing structural blocks them. Items 5-9 are the higher-leverage architectural beats. Items 10-11 are foundation-level decisions that should wait until item 1 is shipped (the `AGENTS.md` convergence sets the schema target for everything downstream).

---

## Cross-cutting patterns (validated across multiple products)

1. **Repo-local markdown contract** — `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` / `.cursor/rules/*.mdc` / `.windsurfrules` / `.clinerules` / `.opencode/agents/*.md` / `.openhands/microagents/`. Convergent across 10+ products. Nested precedence (root + subdirectory overlays) is the emerging standard.
2. **Plan-then-act with explicit approval** — separate "what I'll do" from "doing it," surface the plan as observable state. Windsurf's todo list, Gemini's plan-for-approval, Cline's Plan/Act modes, Roo's boomerang, Devin's pre-plan, Replit's Design Mode.
3. **Typed pointers into substrate state** — Cursor's `@`-grammar, Windsurf's editor-state awareness, Gemini's API hub binding. The deictic addressing pattern SAG already implements internally, made user-facing.
4. **Append-only event log as canonical execution substrate** — OpenHands' EventLog, Jules' env snapshots, Replit's checkpoints, Devin's session search. Same shape as SAG's `events` table; what kg-factory lacks is the *replay* affordance.
5. **Static permission envelopes over runtime prompts** — Amazon Q's `toolsSettings`, Cline's `requires_approval`, Claude Code's tool frontmatter on subagents. Declare once in frontmatter; gate at the substrate; no per-call interruption.
6. **BYO-LLM / role-based model routing** — Tabnine's switchable LLMs, Continue's role bindings (`chat`/`edit`/`embed`/`rerank`), Cline's 30+ providers. Tabnine has proven enterprises will pay for this exact pattern.
7. **Sandboxed execution per task** — Jules (cloud VM), Replit (REPLs), Devin (multi-step VM), Bolt (WebContainer). Termux can't match cloud VMs but the *declared environment per task* pattern transfers.
8. **Streaming UI for AI reasoning** — v0's `createStreamableUI`, Lovable's HMR-on-diff, Replit's live REPL. Render placeholders before the LLM finishes; close the loop in the user's working memory.

---

# Per-product reports

## Browser / no-code / app generators

### Lovable
**One-line positioning:** Chat-driven, non-technical founder MVP generator built on React + Supabase with visual edit mode.

**What makes it special:** Lovable's distinguishing trick is the "Visual Edits" preview toolbar — point at any rendered element (button, header, padding, shadow), describe the change in plain language, and Lovable computes a precise diff and hot-reloads via HMR. Architecturally, the apps are deliberately thin: browser talks directly to Supabase primitives (DB, storage, auth) with publishable keys plus Row-Level-Security policies, and a thin Edge Functions layer holds anything sensitive. The 2026 split into Agent Mode (autonomous), Plan Mode (interactive planning), and Visual Edits gives users an explicit autonomy dial, and as of March 2026 Lovable expanded beyond apps into decks/BI/workflows on the same substrate.

**What kg-factory can adopt:**
- **Deictic visual selection feeding the chat prompt** — port the "click element → describe change → diff" loop into the Hub canvas. SAG already does deixis at the data layer ("the node I just touched"); a Hub toolbar mode that turns a click on a React Flow node into an `_target` field on the next `meta.ui_directive` event closes the user-facing half of that primitive.
- **Explicit autonomy modes per studio** — bake Agent/Plan/Visual as three declared `agent_mode` values inside `.agent.md` frontmatter, so each studio's plugin contract names its autonomy ceiling. Makes the AskUserQuestion safety-envelope pattern enforceable at the substrate, not the prompt.

**Sources:** [Visual Edits — Lovable blog](https://lovable.dev/blog/visual-edits) · [Edit from the preview — Lovable docs](https://docs.lovable.dev/features/design) · [Anatomy of a Lovable App — ML6](https://blog.ml6.eu/the-anatomy-of-a-lovable-app-ad66df8a4971) · [Lovable changelog](https://docs.lovable.dev/changelog)

### Bolt.new
**One-line positioning:** Browser-based rapid prototyping IDE giving the AI total control of a Node.js stack inside WebAssembly.

**What makes it special:** Bolt's load-bearing primitive is StackBlitz's WebContainer — a WASM-based OS running a full Node.js runtime inside the browser tab, with no remote VM and `node_modules` cached in IndexedDB for near-instant warm starts. The AI is granted explicit "complete control over the entire environment including the filesystem, node server, package manager, terminal, and browser console" — reflected in its leaked system prompt, which surfaces environmental constraints (e.g., "no pip, no native binaries") to the model *upfront* so it doesn't propose impossible code. Security is browser-sandbox-by-default: the agent literally cannot reach the host filesystem unless the user grants it.

**What kg-factory can adopt:**
- **Capability manifest in `.agent.md`** — Bolt's leak shows the highest-leverage prompt section is the "what this environment can and cannot do" block. Add a required `capabilities:` / `constraints:` YAML section to `.agent.md` (e.g., `python: false`, `gpu: false`, `network: localhost_only`) so any agent loaded into a studio is told what's impossible *before* it generates a plan.
- **Single-process declared sandbox per studio** — model each `modules/*` studio as a Bolt-style declared environment: extend SAG event payloads to include an `env_class` (e.g., `sqlite_only`, `pure_python`, `requires_onnx`); the Hub refuses to mount an agent whose capability manifest exceeds what the studio declared. Termux/ARM64 constraints become first-class data, not lore.

**Sources:** [bolt.new GitHub](https://github.com/stackblitz/bolt.new) · [WebContainer infrastructure](https://aitoolsinsights.com/articles/stackblitz-bolt-new-infrastructure-explained) · [Leaked system prompts — Quasa](https://quasa.io/media/leaked-system-prompts-of-ai-vibe-coding-tools-a-deep-dive-into-cursor-bolt-lovable-and-manus) · [Bolt.new tech-stack guide 2026](https://vibe-eval.com/guides/bolt-base44-tech-stack/)

### Replit Agent
**One-line positioning:** End-to-end autonomous build-and-deploy agent that runs 200+ minute sessions against its own browser-tested REPLs.

**What makes it special:** Two primitives stand out. First, **Checkpoints + App History**: every agent milestone snapshots code, AI conversation context, project config, *and* database state together; rollback restores all four atomically, powered by Neon's copy-on-write Postgres branching (a Neon branch is requested at the exact checkpoint timestamp so you can preview the historical app live). Second, **REPL-based verification**: Agent 3 runs a self-test loop that combines code execution with browser automation to catch "Potemkin interfaces" — UIs that render but don't actually work — and is 3× faster / 10× cheaper than Anthropic's Computer Use baseline. Agent 4 extends this with Design Mode (visual prototype before any code) and adjustable autonomy levels.

**What kg-factory can adopt:**
- **Code-and-data atomic checkpoints over the SAG event log** — SAG already has an immutable audit log; add a `meta.checkpoint` event kind that bundles `{git_sha, sqlite_dump_path, sag_seq, active_db}` into one declared row. Rollback becomes a substrate operation, not a git operation; the dual-backend (sqlite/postgres) parity-drift mechanism already lets you branch the SQLite side cheaply.
- **Self-verifying loop driven by SAG breadcrumbs** — Replit's REPL-verify pattern maps cleanly onto SAG: an agent emits its plan as `proposal.*` events, executes, then queries `sag_recent_breadcrumbs` to compare intended-vs-actual. The "Potemkin" filter — declared intent that produced no downstream `state_change` event — is a one-SQL-query test.
- **Design Mode as a declared phase** — model the prototype-before-code split as two SAG event kinds (`design.draft` then `build.commit`), so the autonomy dial is observable and audit-friendly.

**Sources:** [Checkpoints — Replit docs](https://docs.replit.com/core-concepts/agent/checkpoints-and-rollbacks) · [App History via Neon branches](https://neon.com/blog/replit-app-history-powered-by-neon-branches) · [Enabling Agent 3 to self-test](https://blog.replit.com/automated-self-testing) · [Introducing Agent 3](https://blog.replit.com/introducing-agent-3-our-most-autonomous-agent-yet)

### v0 by Vercel
**One-line positioning:** Frontend-first React/Next.js UI generator that streams components from a shadcn/ui design-system registry.

**What makes it special:** v0's quality edge isn't the model — it's the **registry contract**. v0 generates against shadcn/ui's `registry.json` / `registry-item.json` schema, a declared distribution spec whose explicit purpose is "to pass context from your design system to AI Models." The "Composition" sections of each shadcn component declare which subcomponents legally nest inside which (CardHeader inside Card, etc.), giving the LLM a typed grammar instead of free-form JSX. Runtime-wise, v0 popularized streaming React Server Components via the AI SDK's `createStreamableUI()` so partial UI lands in the browser before the LLM finishes thinking. The Feb 2026 update added a sandbox runtime, Git panel, and DB connectors, narrowing the "frontend-only" gap.

**What kg-factory can adopt:**
- **A node-type registry mirroring shadcn's `registry-item.json`** — kg-factory's nodes/edges have varied schemas across registered DBs. Declare a `node-registry.json` per studio (allowed node kinds, allowed child kinds, required attributes) and feed it into any agent's context. The AI gets a typed grammar for graph mutation just as v0 gets one for JSX, and the existing multi-DB `schema_types` map is already 80% of this.
- **Streaming proposal UI over SAG events** — port `createStreamableUI`'s pattern to the Hub: as `proposal.*` SAG events arrive over the WebSocket, render placeholder nodes/edges immediately, then resolve them as `proposal.approved`/`.rejected` events land. Today the proposal-review flow waits for the full payload.
- **Honest scope note:** v0's frontend-bias is a real limit — most of its full-stack 2026 additions are tightly Vercel-coupled and not transferable to a Termux/SQLite stack.

**Sources:** [shadcn/ui Registry](https://ui.shadcn.com/docs/registry) · [Component Composition 2026-04](https://ui.shadcn.com/docs/changelog/2026-04-component-composition) · [AI SDK 3.0 announcement](https://vercel.com/blog/ai-sdk-3-generative-ui) · [v0 Design Systems](https://v0.app/docs/design-systems)

### Google AI Studio
**One-line positioning:** Browser-based prompt-to-prototype workbench for Gemini, with Build Mode generating deployable web/Android apps.

**What makes it special:** AI Studio's Build Mode ("vibe coding") generates a working React+TypeScript app (or, post-I/O 2026, a native Kotlin/Jetpack-Compose Android app) from a single natural-language prompt; the generated `GEMINI_API_KEY` is injected server-side and never appears in client code, and one-click Cloud Run deploy preserves that boundary. The chat panel and a live Code tab in the same right-hand pane let you iterate via prompt *or* direct code edit and see the diff immediately. The default model (Gemini 3.5 Flash) is free in the AI Studio UI with no credit card. As of June 19, 2026, unrestricted API keys are rejected — auth keys are mandatory.

**What kg-factory can adopt:**
- **Server-side-only secret injection contract** — AI Studio's "the API key only ever exists in the server runtime" rule is the right model for kg-factory's GGUF/OpenAI/Gemini provider keys. Make it an enforced invariant in `provider_router.py`: providers may only be instantiated inside backend processes, and any frontend-touching code path that names a provider key fails CI. The `.env` four-overlay loading order in `backend/main.py` makes this enforceable today.
- **Dual edit surfaces (prompt + code) over the same artifact** — AI Studio's "chat panel and Code tab on the same artifact" pattern is what `.agent.md` is reaching for. Add a Hub UI panel that shows the live `.agent.md` source beside the rendered agent card, with both editable; SAG already routes the `meta.ui_directive` events that would keep them in sync.
- **Honest scope note:** AI Studio's deeper differentiators (Cloud Run deploy, Android Kotlin generation) are tightly Google-Cloud-bound and not transferable to a Termux/offline-first target.

**Sources:** [Build apps in Google AI Studio](https://ai.google.dev/gemini-api/docs/aistudio-build-mode) · [Using Gemini API keys](https://ai.google.dev/gemini-api/docs/api-key) · [AI Studio quickstart](https://ai.google.dev/gemini-api/docs/ai-studio-quickstart) · [Google AI Studio 2026 Guide](https://www.solidaitech.com/2026/05/ai-studio.html)

---

## IDE-integrated coding agents

### Cursor
**One-line positioning:** AI-first VS Code fork built around an agent that owns the editor core, for full-stack devs.

**What makes it special:** Cursor's load-bearing primitive is the *workspace semantic index* — on project open it generates vector embeddings for every file, and `@codebase` queries route through that index instead of relying on the user to name files. The `@`-mention vocabulary (`@file`, `@codebase`, `@docs`, `@Browser`) is a *typed* context-injection grammar — each `@` resolves to a different retrieval backend (filesystem, semantic search, third-party doc index, live browser state). The 2026 rules format moved from a single `.cursorrules` file to a `.cursor/rules/*.mdc` directory where each rule has glob patterns and conditional loading, so only relevant rules enter the prompt for any given edit.

**What kg-factory can adopt:**
- **Typed `@`-grammar as a deictic surface for SAG.** Cursor's `@codebase`/`@file`/`@docs` is exactly the "typed pointer to a substrate query" pattern SAG already does internally. Expose `@node`, `@selection`, `@last-event`, `@studio:node-studio` mentions in the Hub chat that resolve via `sag_query_focus`/`sag_resolve_paths` rather than prompt-injecting raw IDs — turns Cursor's UX gimmick into an explicit deixis protocol.
- **Per-glob `.mdc` rule files as the multi-file evolution of `.agent.md`.** Today `.agent.md` is one file per agent; mirror Cursor's `.cursor/rules/*.mdc` directory with `applies_to:` glob front-matter so a single agent ships *scoped* rule fragments (e.g. backend rules only load when editing `backend/**`). Lower token cost, sharper per-context behavior.
- **Workspace index as a first-class RAG-studio output.** Cursor's index *is* the product. Promote code-RAG bundles from "one project artifact" to an always-on background index for `kg-factory/` itself, queryable via `@codebase` from the Hub.

**Sources:** [Cursor Rules docs](https://cursor.com/docs/rules) · [Context Management Strategies for Cursor (2026)](https://datalakehousehub.com/blog/2026-03-context-management-cursor/) · [Cursor Rules: Write .cursor/rules That Work](https://techsy.io/en/blog/cursor-rules-guide)

### Windsurf (Cascade)
**One-line positioning:** Agentic IDE where Cascade plans, edits, and watches user actions in real time — now Devin Desktop.

**What makes it special:** Cascade ships a *separate planning agent* that continuously refines the long-term plan while the execution model takes short-term actions — and surfaces a live Todo list inside the conversation as observable state. It distinguishes **Rules** (project-level, committed `.windsurfrules` in repo) from **Memories** (agent-authored, *not* committed, stored locally at `~/.codeium/windsurf/memories/`, retrieved when Cascade judges relevance). Cascade also has real-time awareness of the user's actions in the editor — file opens, cursor moves, diffs — so the user doesn't have to re-narrate context. Cascade itself reaches EOL July 1, 2026 and is replaced by Devin Local (Rust rewrite, ~30% more token-efficient, subagent support).

**What kg-factory can adopt:**
- **Split planning agent from execution agent inside SAG.** The "plan refines while execution acts" pattern maps cleanly onto SAG: a `meta.plan_step` event kind that one agent owns and others read. Today `.agent.md` agents are flat — adding a `role: planner | executor` axis with the planner's todo list as queryable SAG state would give Hub users an always-visible plan track.
- **Rules-vs-Memories distinction for `.agent.md` ecosystem.** Right now `.agent.md` conflates committed declared behavior with accumulated session knowledge. Adopt Windsurf's split: `.agent.md` (committed contract) vs. `~/.kg-factory/agent-memories/{agent}/*.md` (uncommitted, agent-authored, surfaced as SAG `memory.recall` events when retrieved).
- **Editor-state awareness as SAG events.** Cascade auto-emits "user opened file X" without prompting. node-studio already emits selection events; widen the net so cursor position, viewport pan, and panel focus all become `ui.focus` SAG events the AI can query — kills the "what are you looking at right now?" round-trip.

**Sources:** [Windsurf Cascade docs](https://docs.windsurf.com/windsurf/cascade/cascade) · [Cascade Memories docs](https://docs.windsurf.com/windsurf/cascade/memories) · [Windsurf rules and memories setup](https://setupkit.app/blog/windsurf-rules-guide) · [Windsurf 2 Deep Dive (2026)](https://www.digitalapplied.com/blog/windsurf-2-deep-dive-cascade-agents-flows-2026)

### GitHub Copilot (Coding Agent)
**One-line positioning:** Issue-to-PR autonomous agent running inside a sandboxed GitHub Actions runner, scoped to `copilot/*` branches.

**What makes it special:** The coding agent runs as a GitHub Actions runner with isolated compute, terminal, and test access — it provisions a `copilot/issue-{N}` branch, reads `AGENTS.md` *before* touching source, gathers semantic repo context, then iterates: write → run tests → diagnose → revise. It is **structurally blocked** from touching `main` or protected branches and every PR runs through CodeQL + secret scanning + dependency review before a human sees it. `AGENTS.md` is an emerging cross-vendor convention: Copilot reads it alongside `CLAUDE.md`, `GEMINI.md`, and `.github/copilot-instructions.md`; nested `AGENTS.md` files allow monorepo subdirectory scoping.

**What kg-factory can adopt:**
- **Branch-scoping as a structural mutation gate.** The `copilot/*`-only constraint is identical in spirit to kg-factory's three-path mutation funnel — make it visible: any SAG-emitted code change writes to a `sag/{event_id}` branch by convention, with approval moving it to a real branch. Turns the audit log into a real git surface.
- **Adopt the `AGENTS.md` convention as `.agent.md`'s public face.** Copilot, Cursor, Windsurf, Claude Code, and Gemini all converge on `AGENTS.md` (or near-variants). kg-factory's `.agent.md` should auto-emit/sync an `AGENTS.md` projection — costs nothing, lets external agents drop into a kg-factory repo and find the contract without learning the bespoke format. Direct interop bridge.
- **Nested-instruction precedence rules.** Copilot's spec ("root AGENTS.md is primary, nested are additional") is a clean precedence model. Apply to `.agent.md` for monorepo-style scoping (e.g. `modules/node-studio/.agent.md` extends root) so RAG-studio sub-projects can ship their own agent contracts.

**Sources:** [About GitHub Copilot cloud agent](https://docs.github.com/copilot/concepts/agents/coding-agent/about-coding-agent) · [Copilot supports AGENTS.md](https://github.blog/changelog/2025-08-28-copilot-coding-agent-now-supports-agents-md-custom-instructions/) · [Copilot Agentic Engineering 2026](https://www.buildmvpfast.com/blog/github-copilot-workspace-agentic-engineering-2026) · [Custom instructions for Copilot](https://docs.github.com/copilot/customizing-copilot/adding-custom-instructions-for-github-copilot)

### Gemini Code Assist
**One-line positioning:** Google Cloud-native AI pair programmer with deep Android Studio and enterprise IAM integration.

**What makes it special:** The "Enterprise Context" capability binds the agent to your org's API hub — the registered API ecosystem becomes the "enterprise truth" so generated code aligns with internal security schemas and patterns instead of inventing them. Agent Mode shows a *high-level plan for approval before execution*, and you can fine-tune the plan in chat before greenlighting it. In Android Studio specifically, Gemini integrates with Logcat and App Quality Insights to analyze crashes — a domain-bound, structured-data-aware agent rather than a free-floating coder. Standard/Enterprise sit behind Google Cloud IAM (`Gemini for Google Cloud User`, `Service Usage Consumer` roles), VPC Service Controls, and Private Google Access.

**What kg-factory can adopt:**
- **Plan-for-approval as a SAG kind.** Gemini emits a plan, user approves, then execution starts — the existing AI Proposal review loop (`/api/ai/proposals` → `/approve`) is the same shape but for graph mutations. Generalize it: any `.agent.md` agent can emit a `meta.plan_proposal` event that requires explicit approval before the executor reads the next batch.
- **"Enterprise Context" = API hub as ground truth → RAG studio as ground truth.** Gemini's edge isn't the model, it's that generated code conforms to a registered API schema. kg-factory already has the registry (`kg_databases.json`, RAG project bundles). Wire a "this project's canonical APIs" RAG bundle into every agent prompt so generated code resolves against known DTOs/endpoints rather than hallucinated ones.
- **Structured-data integration over text.** Gemini in Android Studio reads Logcat/App Quality Insights as typed signals, not stringified logs. Mirror this: agents should query the `events` table (the unified SAG/audit/parity-drift sink) as typed records, not be handed log dumps.

**Sources:** [Agent mode overview](https://developers.google.com/gemini-code-assist/docs/agent-mode) · [Gemini Code Assist overview](https://docs.cloud.google.com/gemini/docs/codeassist/overview) · [Gemini Code Assist for teams](https://codeassist.google/products/business) · [Gemini in Android Studio](https://developer.android.com/studio/gemini/overview)

### Tabnine
**One-line positioning:** Privacy-first enterprise AI coding platform with air-gapped deployment and BYO-LLM model swap.

**What makes it special:** Tabnine is the *only* enterprise-grade AI assistant supporting a fully **air-gapped** mode — no outbound network calls, models on customer hardware, inference local. Four deployment modes (SaaS / VPC / On-prem / Air-gapped) are first-class, not afterthoughts. The 2026 platform exposes **BYO LLM**: enterprises swap in GPT-4o, Claude, Llama, Mistral, or private fine-tuned models *under the same Tabnine front-end* — the IDE UX is decoupled from the model. The "Context Engine" gives agents a structured representation of architecture and dependencies (not just embeddings of code chunks) so policy and library-allowlist enforcement can run on top.

**What kg-factory can adopt:**
- **BYO-LLM as a first-class abstraction, mirroring the embedding provider router.** kg-factory's `provider_router.py` already does this for embeddings (local_hash → ONNX → GGUF → OpenAI/Gemini). Lift the same pattern for *generation*: a `generation_router.py` with the same fallback chain. Tabnine demonstrates this is a defensible enterprise sell — the offline-first/Termux-first project gets it cheaply because the embedding router already proves the architecture.
- **Air-gapped as a declared `.agent.md` constraint.** Add an `agent.network_policy: offline | local-only | cloud-allowed` axis to `.agent.md` and enforce at the SAG gate — agents declaring `offline` can't invoke cloud generation/embedding routes. Turns Tabnine's deployment-mode marketing into a per-agent runtime contract enforced in the substrate, not in deployment config.
- **Structured "Context Engine" over raw embeddings.** Tabnine's distinction between *code-chunk embeddings* and an *architectural representation* (deps, modules, organizational standards) maps directly onto kg-factory's KG-vs-embedding split. The KG side of code-RAG should explicitly carry library-allowlist and architectural-boundary edges, queryable as policy at generation time — not just used for retrieval ranking.

**Sources:** [Tabnine code privacy](https://www.tabnine.com/code-privacy/) · [Tabnine Deployment Options](https://docs.tabnine.com/main/welcome/readme/architecture/deployment-options) · [Tabnine 2026 Review](https://weavai.app/blog/en/2026/04/25/tabnine-2026-review-privacy-first-enterprise-ai-guide/) · [Tabnine Switchable LLMs](https://www.tabnine.com/blog/increase-flexibility-while-maintaining-control-switchable-llms-for-privately-deployed-tabnine/)

---

## CLI / terminal agents

### Claude Code
**One-line positioning:** Anthropic's official terminal agent for general-purpose coding, with deep extensibility via skills, hooks, and MCP.

**What makes it special:** Claude Code is the only major CLI agent where extensibility is markdown-first: a skill is just a `SKILL.md` file with YAML frontmatter under `~/.claude/skills/<name>/` — no SDK, no build step, autonomous invocation by Claude when relevant. Hooks are deterministic shell scripts wired at lifecycle points (`PreToolUse`, `PostToolUse`, `Stop`, `SessionStart`, `PreCompact`), and as of v2.1.174–176 (June 2026) hooks can themselves invoke MCP tools, and the `availableModels` allowlist is enforceable via managed settings. Plan mode lets the agent propose without executing — the cleanest in-class scoping primitive.

**What kg-factory can adopt (NEW/UNDERUSED surfaces, since this is the daily driver):**
- **Per-project statusline** — `statusLine` in `.claude/settings.json` can run an external script that emits a bar with cwd, model, context %, dirty-state. kg-factory could ship a statusline that surfaces the active SAG session_id, current persistence backend (sqlite/postgres/dual), and pending AI proposals — Hub-as-DAW console primitives shown where Claude already looks.
- **Read-only subagents with cheaper model routing** — the recommended subagent pattern is to strip `Edit/Write/NotebookEdit` from `tools:` frontmatter and downroute to a cheaper model. kg-factory's `.agent.md` library should adopt the same split: a "reader" agent variant per studio that can query SAG/code-RAG but not emit mutating events — a natural fit for SAG's tiered-trust model.
- **MCP-tool-invoking hooks** — June 2026 added the ability for hooks to call MCP tools. A `PreToolUse` hook could call `sag_emit_event` to record every Claude Code tool invocation as a SAG breadcrumb, giving the Declarum audit log free coverage of Claude Code sessions without modifying the agent.

**Sources:** [Claude Code Docs — Skills](https://code.claude.com/docs/en/skills) · [Claude Code Updates — June 2026](https://releasebot.io/updates/anthropic/claude-code) · [Sub-Agents Explained](https://www.mindstudio.ai/blog/claude-code-sub-agents-explained) · [Statusline Guide 2026](https://www.claudedirectory.org/blog/claude-code-statusline-guide)

### Aider
**One-line positioning:** CLI-first pair-programmer optimized for git-disciplined refactors with frontier models over large repos.

**What makes it special:** Aider's repo-map is the differentiator nobody has cleanly replicated. It parses every source file with tree-sitter, builds a directed graph of symbol definitions and references, then runs **personalized PageRank** over that graph to select the most relevant ~1,024 tokens of context for the current conversation — bounded by token budget, not file count. The second differentiator is architect/editor mode: the architect model reasons about the solution, then a (usually cheaper) editor model translates that reasoning into precise SEARCH/REPLACE edits — separating reasoning from edit-format compliance. Aider auto-commits every change with a generated message so undo is one `git reset`.

**What kg-factory can adopt:**
- **PageRank repo-map for code-RAG** — kg-factory's code-RAG retrieval currently relies on embeddings + BM25; a PageRank pass over an AST symbol graph would give a complementary, embedding-free ranking that is reproducible on Termux (pure-Python tree-sitter bindings exist; already in NLKE sibling per Batch 3 plan). This becomes a second retriever inside the RAG studio bundle, scored against embedding retrieval for hybrid ranking.
- **Architect/editor split as a SAG event pattern** — model the two-stage flow as two SAG event kinds (`proposal.architect` → `proposal.editor`), where the architect emits a plan into the proposal queue and a smaller editor model materializes the patch. The existing `/api/ai/proposals` → `/approve` boundary already fits.
- **Token-budget-bounded context selector** — Aider's ~1,024-token budget for repo-map context is a strong default the RAG studio could expose as a per-bundle setting (`context_budget_tokens`), giving bundles deterministic context size regardless of project size.

**Sources:** [Aider Repository Map](https://aider.chat/docs/repomap.html) · [Aider — Separating code reasoning and editing](https://aider.chat/2024/09/26/architect.html) · [Aider Chat Modes](https://aider.chat/docs/usage/modes.html) · [Aider Deep Dive 2026](https://www.digitalapplied.com/blog/aider-deep-dive-cli-agentic-coding-tutorial-2026)

### OpenCode (sst/opencode)
**One-line positioning:** Open-source multi-provider CLI agent that pioneered Agent Client Protocol (ACP) as an editor-agnostic JSON-RPC standard.

**What makes it special:** OpenCode runs as an **ACP-compatible subprocess over JSON-RPC via stdio**, letting any editor (Zed natively, VS Code via extension, JetBrains AI Assistant) drive it identically to the terminal — the agent and the editor are decoupled by a published protocol, not bespoke per-IDE integrations. The plugin system is JS/TS modules that export hook objects; the key hook is `tool.execute.before`, which intercepts every tool call and can mutate args or throw to block — the Claude Code `PreToolUse` equivalent but in pure JS with no shell-script boundary. Config is split: `opencode.json` for runtime/providers, `tui.json` for keybinds/themes, agents loaded from `.opencode/agents/*.md` with frontmatter — and 75+ providers wired through one Provider class.

**What kg-factory can adopt:**
- **ACP as the Hub↔studio transport** — the Hub-as-DAW model needs a standard way for the canvas to drive any studio (node-studio, persona-studio, dataset-studio) without coupling each to bespoke React. ACP's JSON-RPC-over-stdio with a session-lifecycle contract is exactly that shape; adopting it would let external editors (Zed, VS Code) drive Hub sessions as a side effect.
- **`tool.execute.before` as the canonical SAG pre-emit hook signature** — OpenCode's hook receives `(input, args)` and can mutate or throw. SAG already has `_validate_event`; exposing a JS/TS-shaped pre-emit hook with the same signature would make it trivial to write plugins that enforce custom invariants (token-bucket override, deictic-resolution check) without forking the substrate.
- **Split config (`runtime.json` + `ui.json`)** — kg-factory's settings currently fan out across multiple `.env` files. The OpenCode `opencode.json`/`tui.json` split is the cleanest pattern for separating "what providers/models are wired" from "how the UI looks" — useful as the Hub adds more user-tunable UI state.

**Sources:** [OpenCode ACP Support](https://opencode.ai/docs/acp/) · [OpenCode Plugins](https://opencode.ai/docs/plugins/) · [Zed Agent Client Protocol](https://zed.dev/acp) · [OpenCode Configuration System](https://deepwiki.com/sst/opencode/3-configuration-system)

### Amazon Q Developer CLI
**One-line positioning:** AWS-native terminal agent specialized for AWS infrastructure, IAM-aware code review, and CLI command generation.

**What makes it special:** Q Developer's `use_aws` tool is a first-class peer to `fs_read`/`fs_write`/`execute_bash` — the agent reasons about 200+ AWS services natively and can detect overly-permissive IAM policies, public S3 buckets, and OWASP Top-10 issues during code review. The permission model is the most cleanly tiered in the field: `fs_read` and `report_issue` are **trusted-by-default**; `fs_write`, `execute_bash`, and `use_aws` always prompt unless an explicit `toolsSettings` block whitelists specific paths or commands — and custom agents declare these allow/deny lists in YAML. IAM Identity Center auth gives 90-day SSO sessions vs the usual 8 hours.

**What kg-factory can adopt:**
- **Per-tool allow/deny path lists in `.agent.md` frontmatter** — Q's `toolsSettings` lets an agent declare `fs_read.allowedPaths`, `execute_bash.allowedCommands`, etc. as static YAML, not runtime prompts. kg-factory's `.agent.md` spec should adopt this exact shape: every studio's agent declares its own fs/exec envelope, and SAG's tiered-trust gate enforces it without per-call prompting — the static-allow-list-as-trust-tier pattern.
- **Trusted-by-default for reads, prompt-by-default for writes** — kg-factory already enforces this implicitly via the mutation-boundary (proposals/approve). Naming and surfacing it the way Q does (a visible trust badge per tool) would make the model legible in the Hub UI.
- **Honest scope note:** Q's AWS-specific reasoning is its moat and doesn't map to a local-first Termux KG workbench. The deep AWS coupling is exactly what kg-factory is the antithesis of.

**Sources:** [Amazon Q Developer Built-in Tools](https://docs.aws.amazon.com/amazonq/latest/qdeveloper-ug/command-line-built-in-tools.html) · [Agent Format — Amazon Q CLI](https://aws.github.io/amazon-q-developer-cli/agent-format.html) · [Amazon Q Developer Features](https://aws.amazon.com/q/developer/features/) · [Amazon Q 2026 Review](https://weavai.app/blog/en/2026/04/25/amazon-q-developer-2026-review-aws-ai-code-assistant/)

### Devin AI (Cognition)
**One-line positioning:** Long-horizon autonomous SWE agent that runs in a cloud sandbox VM with browser, shell, and editor — assigned tasks, not pair-programmed.

**What makes it special:** Devin is the only mainstream agent designed around **persistent long-horizon execution**, not single-turn assistance: it builds a structured multi-step plan up front (which files to read, what changes, what tests), spawns a sandboxed VM with shell+browser+editor, and runs to completion while the user is away — Cognition reports it routinely handles 50-step tasks that defeat single-call LLMs. Two production-grade primitives stand out: **Repo Knowledge** is auto-scanned per repo and refined via user-approved suggestions; **Playbooks** are reusable procedural prompts where every step starts with an action verb (Write/Navigate/Run/Check/Create) — turning recurring multi-session work into shareable, replayable artifacts. Feb 2026 added parallel sessions and improved long-context retention.

**What kg-factory can adopt:**
- **Playbooks as a first-class SAG event kind** — Devin's playbooks are essentially typed, versioned, replayable procedures. SAG already has declared event kinds + immutable audit log; adding `playbook.run.start` / `playbook.step` / `playbook.run.complete` event kinds turns the existing audit log into a replay substrate. The `.agent.md` library and playbooks converge: an `.agent.md` *is* a playbook contract.
- **Auto-generated Repo Knowledge as an `.agent.md` companion** — Devin scans repos at onboarding and proposes knowledge notes the user accepts/rejects. The same pattern fits kg-factory: a background scan emits `knowledge.suggested` SAG events; the user (or Claude in a pair session) approves them into the canonical `.agent.md` — Eyal's "human + Claude do the contextual connections automation can't" thesis with a concrete suggestion-queue UX.
- **Session search/replay over the SAG event log** — Devin lets users search past sessions by tags, playbook, time range across shell/file/browser/git/MCP activity. kg-factory has the data (every SAG event is durable and typed); what's missing is a UI affordance — a "session log browser" in the Atlas console that filters Declarum events by `session_id`, `kind`, and a tag facet would close the loop.

**Sources:** [Devin AI Guide 2026](https://singularitymoments.com/devin-ai-coding-agent-guide/) · [Devin Docs — Creating Playbooks](https://docs.devin.ai/product-guides/creating-playbooks) · [Devin 2026 Release Notes](https://docs.devin.ai/release-notes/2026) · [Devin 2025 Performance Review](https://cognition.ai/blog/devin-annual-performance-review-2025)

---

## Open-source / extensible agents

### Cline
**One-line positioning:** Open-source BYOK autonomous coding agent for VS Code, JetBrains, and CLI, with explicit per-action approval.

**What makes it special:** Cline's defining architectural choice is that every tool action — file edit, shell command, browser click — fires an approval gate before execution, classified with a `requires_approval` flag where destructive ops like `rm -rf` or `DROP TABLE` cannot be auto-approved regardless of user settings. It separates intent from execution through Plan Mode (codebase exploration + strategy) and Act Mode (gated execution), and ships `.clinerules` as version-controlled, file-scoped governance that travels with the repo. Cline is also a fully spec-compliant MCP host, managing multiple JSON-RPC 2.0 stdio/HTTP server connections with 30+ provider backends including Ollama and LM Studio for local Termux-friendly inference.

**What kg-factory can adopt:**
- **`requires_approval` classification on every tool call** — port directly into the SAG event protocol. Each emitted event already declares a `kind`; add a tier-derived `requires_approval` boolean plus a non-overridable destructive-op denylist so the tiered-trust system has a backstop that auto-approve cannot escape.
- **Plan/Act mode as a SAG state machine** — model these as two declared scopes in the focus state. Plan mode emits read-only events (catalog, query_focus, breadcrumbs); flipping to Act mode is itself a SAG event the audit log records. Maps cleanly to the existing AI proposal → approve flow.
- **`.clinerules` as `.agent.md` neighbour** — adopt the file-scoped, conditional-load pattern (Cline loads `.clinerules/` per-directory). The `.agent.md` contract currently lives at one path; let the loader walk upward and merge directory-scoped overlays.

**Sources:** [Cline GitHub](https://github.com/cline/cline) · [Cline MCP Deep Dive](https://fp8.co/articles/Analysis-of-Clines-Interaction-and-Adherence-to-MCP-Specification) · [Cline 2026 Setup Guide](https://www.deployhq.com/guides/cline) · [Cline MCP docs](https://docs.cline.bot/mcp/mcp-overview)

### Continue.dev
**One-line positioning:** Declarative, YAML-configured IDE assistant (VS Code + JetBrains) for mixing local Ollama and cloud LLMs across distinct roles.

**What makes it special:** Continue's `config.yaml` is the differentiator: a single declarative file assigns named models to distinct **roles** — `chat`, `edit`, `autocomplete`, `embed`, `rerank` — so one workflow can route tab-completion to a fast local model, edits to a heavyweight local model, and architectural chat to a cloud model, with a UI dropdown to swap mid-session. The configuration system also declares **context providers** (the `@`-mention sources for chat) and treats MCP servers as just another context-provider kind, so adding a database or web-search tool is a YAML block, not code. The Continue Hub layer adds shareable, importable agent configs that compose like dependencies — Hub configs vs local configs are explicit, documented tiers.

**What kg-factory can adopt:**
- **Role-based model routing in `.agent.md`** — extend the front-matter to declare named model handles bound to roles (`embed`, `rerank`, `chat`, `plan`) instead of one `model` field. Maps to existing `provider_router.py` tiers (local_hash → ONNX → GGUF HTTP → cloud) and lets a single agent declaration drive the full RAG Studio profile.
- **Context providers as `@`-mention primitives over SAG** — Continue's `@codebase`, `@docs`, `@url` pattern is exactly the deictic-addressing primitive SAG already implements (`sag_query_focus`, `sag_resolve_paths`). Surface them in Hub chat as `@`-mentions backed by SAG queries; the catalog discovery already exists.
- **Hub vs local config tiering** — adopt the explicit two-tier import model for RAG Studio bundles: shareable upstream + project-local overrides, both YAML, with a documented merge rule. Currently bundles are project-local only.

**Sources:** [Continue config.yaml Reference](https://docs.continue.dev/reference) · [Continue Customization Overview](https://docs.continue.dev/customize/overview) · [Hub vs Local Configuration](https://docs.continue.dev/guides/understanding-configs) · [Continue.dev + Ollama Setup 2026](https://runaihome.com/blog/continue-dev-ollama-local-ai-coding-stack-2026/)

### OpenHands
**One-line positioning:** MIT-licensed open agent platform with a tiny event-sourced core, Docker-sandboxed workspace, and pluggable condensers.

**What makes it special:** The V1 Software Agent SDK reduces the agent to a pure function from event history to next event: a stateless `Agent`, a `Conversation` that owns an **append-only EventLog**, a `Workspace` that executes actions and returns observations, and an LLM behind LiteLLM. Every `Action` and `Observation` is an immutable Pydantic event, so sessions are deterministically replayable and pause/resumable. The **condenser** subsystem is the standout extensibility primitive: nine pluggable implementations composed via a registry, and crucially condensation **inserts markers rather than deleting events**, preserving the full audit trail past the context window. Repo-local `.openhands/microagents/` markdown files inject scoped knowledge on demand.

**What kg-factory can adopt:**
- **"Marker, don't delete" condensation rule for SAG audit log** — when SAG events are compacted for LLM context, write a compaction-marker event instead of dropping rows. The `events` table already has a `kind` discriminator; add a `kind='meta.context_condensed'` event referencing the range it summarized. Preserves the SAG immutability contract while enabling long sessions.
- **Stateless-agent + event-log loop as the Hub execution model** — the Hub-as-DAW already conceptualizes chat history as the event log filtered by session_id. Make this literal: an agent run is `(EventLog, Workspace) → next Action`, with the SAG substrate as the EventLog. Enables deterministic replay of past Hub sessions for debugging studio behavior.
- **`.openhands/microagents/` pattern for `.agent.md` extension** — adopt the directory-of-markdown-knowledge pattern as a sibling to `.agent.md`: an `.agents/` directory of scoped instruction shards that load on trigger (filename, glob, or explicit invocation). Strictly additive; doesn't change the existing single-file contract.

**Sources:** [OpenHands SDK paper](https://arxiv.org/html/2511.03690v1) · [Event Storage and Replay](https://deepwiki.com/All-Hands-AI/OpenHands/12.2-event-storage-and-replay) · [OpenHands Events Docs](https://docs.openhands.dev/sdk/arch/events) · [Inside the Scaffold](https://arxiv.org/html/2604.03515v1)

### Roo Code
**One-line positioning:** Multi-mode VS Code orchestrator (Cline fork) where specialized agents delegate via parent/subtask "boomerang" handoffs.

**What makes it special:** Roo Code's central pattern is the 🪃 **Orchestrator mode** (formerly the community "Boomerang Mode," now built-in): a parent task running in Orchestrator mode breaks complex work into subtasks, each launched in a **different specialized mode** (Code, Architect, Debug, Ask) with **its own context window**. When the subtask finishes it returns only a summary — the parent resumes without the subtask's noise polluting its context. Modes themselves are declarative custom roles with their own system prompts and tool permissions, and the community SPARC framework (Specification, Pseudocode, Architecture, Refinement, Completion) ships pre-built mode bundles like TDD-mode and Security-Reviewer-mode. A community fork (ZooCode) emerged after a May 2026 disruption.

**What kg-factory can adopt:**
- **Parent/subtask context isolation as a SAG focus primitive** — model boomerang handoffs as nested `sag_query_focus` scopes: the parent pushes a sub-scope, the child agent runs entirely inside it and emits events tagged with the sub-scope id, and on completion only a declared `summary` event bubbles back. Solves the context-pollution problem agent-as-plugin will hit.
- **Custom modes as a `.agent.md` profile family** — each `.agent.md` already declares a contract; add a `mode: <name>` field with an optional `delegates_to: [mode1, mode2]` whitelist. The Hub-as-DAW analogy already treats studios as VST plugins; modes are the "preset" layer for those plugins.
- **SPARC-style ordered methodology as a workflow template** — adopt the explicit 5-stage decomposition (Spec → Pseudocode → Architecture → Refinement → Completion) as a built-in NOF workflow shipped with the Atlas console. Each stage is a delegated subtask emitting SAG events; gives users a working multi-agent recipe out of the box.

**Sources:** [Roo Code Boomerang Tasks](https://docs.roocode.com/features/boomerang-tasks) · [Roo Code GitHub](https://github.com/RooCodeInc/Roo-Code) · [SPARC + Boomerang integration](https://gist.github.com/ruvnet/a206de8d484e710499398e4c39fa6299) · [Multi Agent Workflow With Roo Code](https://xebia.com/blog/multi-agent-workflow-with-roo-code/)

### Jules
**One-line positioning:** Google's async, Gemini-powered coding agent that runs each task in an isolated cloud VM and returns a reviewable PR.

**What makes it special:** Jules is the only major coding agent built around **queueing instead of live chat**: you describe a task, walk away, and a PR arrives. Every task spins up its own sandboxed Google VM with a fresh clone of the repo, installs deps, runs your test suite, and verifies changes before opening the PR — full egress lets it run `npm install`, hit APIs, etc., unlike egress-blocked sandboxes. Repo-level `AGENTS.md` is the contract file Jules reads for setup hints, and 2026 added **environment snapshotting**: setup scripts execute once and the resulting VM image is cached for fast subsequent task starts. The PR review loop is bidirectional — Jules adds a 👀 emoji to acknowledge each PR comment it has read, then pushes a follow-up commit; on CI failure it auto-pulls the error, diagnoses, and re-pushes without human intervention.

**What kg-factory can adopt:**
- **AGENTS.md ↔ `.agent.md` convergence** — Jules' AGENTS.md is functionally the same contract `.agent.md` already implements. Adopt the *naming* (or alias) for cross-tool interop so the same repo file feeds kg-factory's loader and Jules/Cursor/etc. agents; also adopt Jules' env-snapshot idea (record the post-setup state as a SAG event so re-runs are deterministic).
- **Async task-queue UX for Hub** — the Hub's current model is live-chat. Add an async lane where a user submits an `.agent.md`-tagged task, it enters a SAG-tracked queue (`kind='task_queued'`), executes against a frozen workspace snapshot, and emits `kind='task_completed'` with a diff artifact. Maps onto agent-as-plugin: a plugin run becomes a queued job, not a chat turn.
- **PR-comment ack pattern (👀 emoji) for AI UI directives** — when an agent reads a SAG-emitted `meta.ui_directive` or user note, emit a tiny `ack` event the Hub renders as a glyph next to the message. Cheap, visible, and a falsifiable signal that "the agent actually saw this" — closes the loop the user already cares about for trust.

**Sources:** [Jules official site](https://jules.google/) · [Jules Environment setup](https://jules.google/docs/environment/) · [Jules Changelog](https://jules.google/docs/changelog/) · [Jules: Async Coding Agent](https://blog.google/innovation-and-ai/models-and-research/google-labs/jules/)

---

## Closing observation

The five most adoptable patterns (AGENTS.md projection, "marker don't delete" condensation, `toolsSettings` allow/deny, role-based model routing, typed `@`-mention surface) collectively add up to one architectural beat: **make `.agent.md` the canonical agent contract and SAG the canonical execution substrate, and explicitly project each into the conventions the rest of the ecosystem is converging on.** The kg-factory primitives are already there; what's missing is the projection layer that makes them legible to (and consumable by) the other 19 agents in this survey.
