# Atlas Build Tracker

> Companion file to the strategic plan at `~/.claude/plans/polymorphic-finding-hamming.md`. This file is the durable form of the in-session task list (created via TaskCreate on 2026-06-16). Update statuses + check off as stages close.

**Architecture:** Atlas — Canonical Substrate Build Plan (port-forward into `kg-factory/modules/*` with kg-factory's SAG protocol as the spine).
**Strategic-plan reference:** `~/.claude/plans/polymorphic-finding-hamming.md`
**Closed:** Stage 0 (`CHECKPOINT-A.md` — `dcd50b3`), Stage 1 (`CHECKPOINT-B.md` — `591e29a`), Stage 4 (`CHECKPOINT-E.md` — `c81a098`, user E1 walk pending), Stage 5 (`CHECKPOINT-F.md` — `0b1a3ce`, user E1 walk pending).
**Last update:** 2026-06-16.

---

## Overview table

| # | Task | Status | Blocked by | Exit gate |
|---|---|---|---|---|
| 1 | CHECKPOINT-B E1 walk + reflection (user-side) | pending | — | CHECKPOINT-B.md §1A complete |
| 2 | Stage 2 — node-studio v2 (atlas-gemini vocabulary + per-node model selector) | pending | #1 | CHECKPOINT-C.md |
| 3 | Stage 3 — Voice layer (SU Lab port) | pending | #2 | CHECKPOINT-D.md |
| 4 | Stage 4 — modules/rag-graph-pipeline | **code-complete** (gate_open — user E1 walk pending) | — | CHECKPOINT-E.md (`c81a098`) |
| 5 | Stage 5 — modules/agentic-studio v2 (minimal scope) | **code-complete** (gate_open — user E1 walk pending) | — | CHECKPOINT-F.md (`0b1a3ce`) |
| 6 | Stage 6 — Retire drifted aria-core copies | pending | — | `aria-core-retirement-{date}.md` |
| 7 | Stage 7 — Hub absorbs atlas-gemini OS-shell | pending | — | (TBD when scoped) |
| 8 | Integrate ~/gemma4-qat menu.sh — GGUF provider auto-discovery | pending | #2 | `/api/gguf/registry` + `/api/gguf/launch` live + node-studio dropdown populates from real registry |

Dependency graph:
```
  #1 ──► #2 ──┬──► #3
              └──► #8

  #4 #5 #6 #7   (independent — sequence at user's discretion)
```

---

## #1 — CHECKPOINT-B E1 walk + reflection (user-side)

**Status:** pending
**Owner:** user (no Claude work)
**Closes:** Stage 1 honestly

Run the 7-step manual smoke walk documented in `docs/plans/checkpoints/CHECKPOINT-B.md` §1A:

1. Open Hub → DevTools console should show `[aria-core] bootstrap: { … }` with `registered_kinds.length === 11`.
2. `sqlite3 backend/master-kg.db "SELECT studio_id FROM sag_studios WHERE studio_id='aria_core'"` returns 1 row; `SELECT COUNT(*) FROM sag_catalog WHERE owner_studio='aria_core'` returns 11.
3. `await window.__ariaCore.emit('aria_core.studio_ready', { persona_name: 'smoke', initial_context: 'platform' })` → confirm in `GET /api/events?session_id=stage-1-checkpoint-b-1`.
4. `await window.__ariaCore.pushState({ status: 'idle', isConnected: false, currentContext: 'platform' })` → wait 300ms → confirm in `GET /api/atlas/snapshot?…`.
5. `await window.__ariaCore.recordError({ error_type: 'aria_core.smoke.test', message: 'manual smoke' })` → re-run same call, expect `{ deduped: true, occurrences: 2 }`.
6. Probe unregistered kind: `await window.__ariaCore.emit('aria_core.fake_kind', {x:1}).catch(...)` — expect 400 from existing Stage 0 dispatch-validation surface.
7. Capture `trace_id`s from the curl summary at the end of §1A.

Then fill: §2 reflection prompts (5 questions), §3 hedged-insight surface (the single highest-value open question), §5 next-stage gate decision (proceed to Stage 2 yes/no + any blockers from §2).

---

## #2 — Stage 2: node-studio v2 (atlas-gemini vocabulary + per-node model selector)

**Status:** pending
**Blocked by:** #1
**Exit gate:** `docs/plans/checkpoints/CHECKPOINT-C.md`

Port atlas-gemini's 17-node typed library into `modules/node-studio/src/library/` across 3 categories:

- **Agentic (13):** Trigger, LLM Agent, System Prompt, Condition, Tool, Skill, Persona, Memory Core, Logic Sandbox, Image Studio, Viewport Sink, Hardware Agent, Code Artifact
- **Routing & Integrations (4):** API Gateway, Semantic Router, Merge Hub, Human Review
- **Visual RAG & Embedded Models (4):** WebLLM Engine, SQLite Vector DB, Graph-RAG Oracle, Transformer Embedder

Per-node model selector: 3 tiers (Gemini cloud / Browser WebGPU WebLLM / GGUF local-file). Wires through aria-core providers. Add `modules/aria-core/src/providers/webllm.ts` and `providers/gguf.ts`. GGUF provider initially hardcodes `127.0.0.1:<port>` endpoints — #8 retrofits it.

In-node chat: each agent node chattable inline (Llama 3.2 1B running in-browser via WebLLM — see screenshot `Screenshot_20260615_194414.jpg`).

Reference sources:
- `~/atlas-gemini/src/components/nodes/CustomNodes.tsx` — 17-node visual definitions
- `~/atlas-gemini/src/lib/aria/providers/` — Gemini Live patterns to extend with WebLLM/GGUF
- Address Stage 1's >500KB bundle warning here with route-level code splitting (dynamic imports for the per-node WebLLM model loader)

---

## #3 — Stage 3: Voice layer (SU Lab port)

**Status:** pending
**Blocked by:** #2
**Exit gate:** `docs/plans/checkpoints/CHECKPOINT-D.md`

Port the SU Lab voice + visual-programming engine from ARIA-Therapeutic. All routed through aria-core + SAG events (Stage 1's `sag-router` wraps each command dispatch).

Port targets:
- `ARIA-Therapeutic/src/components/su/voiceHandler.ts` (1521 lines, ~127 voice commands across SHARED/CANVAS/LOGIC/STORYBOARD contexts) → `modules/aria-core/src/commands/su-handlers/` (split by domain)
- `ARIA-Therapeutic/src/components/su/constants.ts` (FUNCTION_REGISTRY + voice function declarations) → `modules/aria-core/src/commands/su-functions.ts`
- `ARIA-Therapeutic/src/lib/hsmEngine.ts` + `src/lib/ariaHSM.ts` (HSM Story Board engine) → `modules/aria-core/src/state/hsm-engine.ts`
- `ARIA-Therapeutic/src/lib/storyboards/*` + `su/projects/*.json` (7 working JSON cartridges: Calculator, Tic-Tac-Toe, Simon Says, Catch, Quiz, Mood Tracker, Traffic Light) → `modules/aria-core/src/cartridges/` + a cartridge loader
- `ARIA-Therapeutic/src/components/su/computerUse.ts` (Gemini Live vision loop + REST computer-use) → `modules/aria-core/src/vision/computer-use.ts`
- `ARIA-Therapeutic/src/lib/trainingLogger.ts` → `modules/aria-core/src/devhub/training-logger.ts` (auto-captures voice→function pairs for fine-tune dataset)

Each voice command emits `aria_core.command_invoked → dispatch → completed/failed` through the sag-adapter. Vision loop emits its own kinds (`aria_core.canvas_snapshot_captured`, `aria_core.computer_use_action_requested`, etc.).

---

## #4 — Stage 4: modules/rag-graph-pipeline

**Status:** pending — INDEPENDENT (can run in parallel with #2/#3 if you want)
**Exit gate:** `docs/plans/checkpoints/CHECKPOINT-E.md`

Build `modules/rag-graph-pipeline/` — visualizes existing `rag-projects/proj_*/` as graphs on the node-studio canvas. Per `modules/main-concept.md`: every studio has 2 outputs — a file (`.db/.md/.nof.md/.py`) or a node. rag-graph-pipeline's primary output: exports a KG/KB as an exportable node consumable by other studios.

Reads from backend's existing `rag_studio.py` + `provider_router.py`. Each rag-project becomes a graph projection: nodes = chunks/sources/embeddings, edges = retrieval relationships + provenance. Mounts in Hub via the established `StudioPane` pattern.

Reuse `rag-projects/proj_*/` structure (DON'T transform them — visualize only). Backend may need a new `GET /api/rag/projects/{id}/graph` endpoint to project the bundle as a graph payload.

Follow ctx 3-file pattern: `modules/rag-graph-pipeline/{start-here.md, rag-graph-pipeline.ctx, rag-graph-pipeline.md, src/}`.

---

## #5 — Stage 5: modules/agentic-studio v2

**Status:** pending — INDEPENDENT
**Exit gate:** `docs/plans/checkpoints/CHECKPOINT-F.md`

Build the visual NOF workflow editor on top of the existing `modules/agentic-studio/nof_parser.py` (340 lines, NOF DSL, already in repo). Don't replace the parser — wrap it with a node-canvas UI that round-trips `.nof.md` ↔ visual graph.

UI: agentic workflow as nodes (Trigger → LLM Agent → Tool → Skill → Merge Hub → Human Review etc., using the #2 library vocabulary). Per-node model selector + in-node chat inherited from node-studio v2. Edge types: sequential, conditional, parallel — match NOF semantics.

File output: `.nof.md` (the existing NOF format) saved through backend. Node output: workflow-as-node consumable by other studios (recursive per main-concept.md).

Reference: `modules/agentic-studio/NOF-FORMAT-SPEC.md`, `NOF-CASCADE-DIALECT.md`.

Note: technically possible before #2, but the per-node model selector + library vocabulary from Stage 2 are the natural surface here. Sequencing after #2 reduces rework.

---

## #6 — Stage 6: Retire drifted aria-core copies

**Status:** pending — INDEPENDENT but DON'T close until #3 proves voice-loop parity
**Exit gate:** `docs/plans/aria-core-retirement-{date}.md`

Once `modules/aria-core/` is stable across Stages 1-3, mark the three drifted copies as historical references. Don't delete source repos; they stay as reference + as backing code for live verbalogix deployments.

Drifted copies to mark retired:
- `/storage/emulated/0/Download/claude-projects/ARIA-Therapeutic--main/src/lib/aria-core/` (live at aria.verbalogix.com)
- `/storage/emulated/0/Download/claude-projects/jewelry-current/lib/aria-core/` (live at jewelry.verbalogix.com)
- `~/atlas-gemini/src/lib/aria/` (local, Atlas/Jarvis dual-lane prototype)

Live verbalogix.com deployments stay running on their drifted copies. **NO migration in this build cycle.** Future migration is a separate decision when the canonical `modules/aria-core/` has voice-loop parity proven AND deployment plumbing exists for kg-factory.

Three drifted persona/cartridge schemas converge → one canonical schema in `modules/aria-core/src/persona/`.

---

## #7 — Stage 7: Hub absorbs atlas-gemini OS-shell

**Status:** pending — INDEPENDENT (but #2's per-node model selector + #3's voice layer are the natural prerequisites for the dock/studio loader to feel right)
**Exit gate:** (TBD when scoped — could be checkpoint or sub-checkpoints)

Port atlas-gemini's OS-shell patterns into `hub/`. Reference: `~/atlas-gemini/src/components/os/` and screenshots at `/storage/emulated/0/Pictures/Screenshots/atlas/`.

Components to absorb:
- **InfiniteDock** (`~/atlas-gemini/src/components/os/InfiniteDock.tsx`) — bottom-dock app switcher with per-app icons. Replaces hub's current tab strip.
- **System Opts** settings drawer with module toggles (General / Acoustics / Modules / Appearance). Atlas Copilot Active/Locked toggles per the screenshots. Maps to kg-factory's existing SAG kill-switch capability.
- **Acoustic Spatial Environment** presets (Studio / Cavern / Cybern / Ethereal) — voice-environment processing layer for aria-core's audio path. Adds DSP nodes to PlaybackScheduler.
- **Studio loader views** (CodeStudioView, CommandStudioView, DocsStudioView, MediaStudioView etc.) — adapt the pattern, not the code; each kg-factory module mounts as one.

Hub gets a `CLAUDE.md` (the inter-module routing index — atlas-gemini's `CLAUDE.md` is the reference).

Persona-studio, dataset-studio, cli-shell-chat-ui, text-editor each become their own sub-task here if needed.

---

## #8 — Integrate ~/gemma4-qat menu.sh — GGUF provider auto-discovery

**Status:** pending
**Blocked by:** #2 (needs the GGUF provider scaffold first)
**Exit gate:** `/api/gguf/registry` + `/api/gguf/launch` live + node-studio dropdown populates from real registry

Retrofit `modules/aria-core/src/providers/gguf.ts` to discover what's running via `~/gemma4-qat`'s existing infrastructure instead of hardcoding endpoints.

Reference implementation in `~/gemma4-qat/`:
- `scripts/menu.sh` — TUI launcher with 6 model families (Gemma, Qwen, DeepSeek, Llama, Phi/LFM, Specialist code/embed)
- `scripts/scanner.py` — returns the registry of model configs as JSON (each entry: `{id, family, exists, ...}`)
- `scripts/launcher.sh` — actually launches llama-server with the config
- `configs/*.json` — per-model config with `.port` field
- `configs/defaults.json` — shared settings + `total_ram_gb`
- Each running llama-server is discoverable via `pgrep -f llama-server` + `ss -lntp` (see `menu.sh:show_active_ports`)
- llama-server serves OpenAI-compatible API at `127.0.0.1:<port>`

Integration shape:

1. **Backend** — `GET /api/gguf/registry`: reads `~/gemma4-qat/configs/*.json` (or invokes `scripts/scanner.py`) + uses `pgrep` + `ss` to detect live PIDs. Returns:
   ```json
   {
     "configs": [
       {"id": "qwen3-4b", "family": "qwen", "port": 8080, "exists": true, "running": true, "pid": 12345},
       {"id": "gemma3-12b", "family": "gemma", "port": 8081, "exists": true, "running": false}
     ]
   }
   ```
2. **Backend (optional)** — `POST /api/gguf/launch`: wraps `bash ~/gemma4-qat/scripts/launcher.sh <config>` (background, returns when port is ready). Optional — user may prefer to launch via `menu.sh` directly.
3. **aria-core GGUF provider tier**: `GET /api/gguf/registry` on construct → expose list as per-node model selector options "GGUF — `<config_id>` (port `<N>`) — running/stopped".
4. **When user selects a GGUF model in node-studio's per-node selector**: provider POSTs to `http://127.0.0.1:<port>/v1/chat/completions` (OpenAI-compatible). If model is stopped, surface "click to launch" UI that hits `/api/gguf/launch`.
5. **SAG kinds added to manifest**: `aria_core.gguf_registry_loaded`, `aria_core.gguf_model_selected`, `aria_core.gguf_inference_completed`.

**Constraint:** registry stays in `~/gemma4-qat/configs/` — kg-factory reads, never duplicates. If user adds a new model config to `~/gemma4-qat/configs/`, kg-factory picks it up on next `/api/gguf/registry` fetch.

Path is hardcoded `~/gemma4-qat/` for now (`KG_GEMMA4_QAT_PATH` env var overrides).

This is additive polish over Stage 2's hardcoded GGUF provider — not load-bearing for any earlier stage's exit gate.

---

## Status update protocol

When closing a task:
1. Run any verification its exit gate names (test_backend.sh, hub typecheck/build, manual walk).
2. Write the corresponding `CHECKPOINT-*.md` under `docs/plans/checkpoints/` (template = `CHECKPOINT-A.md`).
3. Edit this file's overview table: status `pending` → `completed`, optionally add a "Closed: `<commit_sha>`" cell.
4. Surface anything reflection §2 turned up that should reshape downstream tasks.
