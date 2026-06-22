## Triple-Module Build Plan — node-studio · Aria-core · rag-graph-pipeline · agentic-studio (2026-06-12)

```yaml
ai_card:
  id: triple_module_plan.2026-06-12
  kind: implementation_plan
  status: locked-after-design-loop
  predecessor: poc-seam-d/seam-comparison.md   # "Build one studio" recommendation; this plan disagrees with §5 by building four (Stage 0 + 3 modules) because Stage 0 is a substrate, and the three studios are independent.
  related:
    - poc-seam-d/REVIEW.md                    # E1-E6 encapsulation; v1.2 gap closed in Stage 0 of this plan
    - modules/main-concept.md                  # "every studio is a node-edge canvas that exports nodes"
    - ~/voice-graph-rag/docs/Aria-integration-subjects-2026-06-12.md   # paired integration-subjects pool
    - ~/voice-graph-rag/docs/session-handoff-2026-06-12.md             # Studio CLI substrate; aria-core upgrade lives in voice-graph-rag
  locked_decisions:
    build_order:       [stage_0_canvas, aria_core, rag_graph_pipeline, agentic_studio]
    aria_scope:        lift_plus_sag_adapter_plus_deictic_resolver
    canvas_substrate:  fresh_module_node_studio_borrow_from_graphview_with_add_remove_edit
    aria_delivery:     npm_file_dep_relative_path
    sag_v12_gap:       close_in_stage_0
    doc_location:      kg_factory_docs_plans_with_voice_graph_rag_implementation_sections
  cross_project:
    kg_factory_owns:
      - modules/node-studio/
      - modules/Hub/
      - modules/rag-graph-pipeline/
      - modules/agentic-studio/
      - backend/sag.py changes
    voice_graph_rag_owns:
      - packages/aria-core/ (lift from /storage/emulated/0/Download/claude-projects/jewelry-current/lib/aria-core/)
      - packages/aria-core/src/sag-adapter/ (new)
      - packages/aria-core/src/deictic/     (new)
  not_in_scope:
    - NLKE knowledge subsystem ↔ kg_intelligence.py merge (deferred; tracked as risk R3)
    - voice-graph-rag scanner work / Studio CLI integration  (parallel track, this plan doesn't move it)
    - Hub UX polish beyond minimum-viable studio loading
    - Server-side handler dispatch for cross-process studios (deferred; D-REVIEW §5)
```

> **Read with `~/voice-graph-rag/docs/Aria-integration-subjects-2026-06-12.md`** for the candidate-repo pool that pairs with the Aria-core delivery. This plan does NOT cover scanner-training integrations (those use the upgraded aria-core but live in voice-graph-rag sessions).

---

## 1. What we're building and why

Four sequential deliverables. Stage 0 is a substrate the three modules require; each module mounts on top.

```
                                          ┌──────────────────────────────────┐
                                          │      KG Factory (legacy)         │
                                          │      GraphView.tsx               │
                                          │      remains unchanged           │
                                          └──────────────────────────────────┘

                          ┌─────────────────────────────────────────────────────────┐
                          │     Hub (the host application — "the DAW")              │
                          │                                                         │
                          │   ┌──────────────────────────────────────────────────┐  │
                          │   │  modules/node-studio (Stage 0 — canvas primitive)│  │
                          │   │  - React Flow                                    │  │
                          │   │  - Node-type registry                            │  │
                          │   │  - Add / remove / edit node UI                   │  │
                          │   │  - Edge connection UI                            │  │
                          │   │  - SAG event emission on every interaction       │  │
                          │   └──────────────────────────────────────────────────┘  │
                          │           ▲                  ▲                          │
                          │           │                  │                          │
                          │   ┌───────┴──────┐    ┌──────┴───────────┐              │
                          │   │ rag-graph-   │    │ agentic-studio   │              │
                          │   │ pipeline     │    │ (LangGraph       │              │
                          │   │ (Stage 2)    │    │  dialect, NOF)   │              │
                          │   │              │    │ (Stage 3)        │              │
                          │   └──────────────┘    └──────────────────┘              │
                          │                                                         │
                          │   ┌──────────────────────────────────────────────────┐  │
                          │   │  Aria-core orb mount (Stage 1)                   │  │
                          │   │  voice → SAG events → studio dispatch            │  │
                          │   └──────────────────────────────────────────────────┘  │
                          └─────────────────────────────────────────────────────────┘
                                                  │
                                                  ▼
                          ┌─────────────────────────────────────────────────────────┐
                          │       SAG (event bus + catalog + routing)               │
                          │       sag_studios validated in dispatch (v1.2 gap)      │
                          │       sag.signal_routed emitted by operation_call       │
                          └─────────────────────────────────────────────────────────┘
```

The Hub IS the DAW. Studios are VST plugins (per `project_hub_as_daw_studios_as_vst.md`). The shared canvas is the host's rendering primitive — every studio renders inside it. Aria-core is a transport (MIDI input + control surface analogue), not a canvas studio.

---

## 2. Stage sequence (locked)

| Stage | Module | Project | Days estimate | Depends on |
|---|---|---|---|---|
| 0 | `modules/node-studio` + `modules/Hub` + backend `sag_studios` validation | kg-factory | 4–6 | Seam D landed (✅) |
| 1 | `packages/aria-core` upgrade + SAG adapter + deictic resolver + Hub mount | voice-graph-rag → kg-factory consumes | 5–7 | Stage 0 |
| 2 | `modules/rag-graph-pipeline` | kg-factory | 4–6 | Stage 0 |
| 3 | `modules/agentic-studio` (LangGraph dialect on NOF) | kg-factory | 6–10 | Stage 0, learnings from Stage 2 |

Total estimate: **19–29 working days** for a single thread. Observable checkpoints after each stage (§7).

---

## 3. Stage 0 — node-studio + Hub + SAG dispatch validation (kg-factory)

### 3.1 Deliverables

```
kg-factory/
├── backend/sag.py
│   └── operation_call(): add sag_studios.namespace lookup
│       reject unregistered studio_id with 4xx-style error
│       (closes D-REVIEW §1.5 — open v1.2 gap)
│
├── modules/Hub/
│   ├── app.tsx                      # Hub host application root
│   ├── studio-loader.ts             # Reads sag_studios; mounts registered studios
│   ├── studio-registry.ts           # In-memory registry of mounted studios
│   ├── studio-router.ts             # Routes SAG events to focused studio
│   ├── focus-tracker.ts             # Tracks which studio is currently focused
│   │                                # (load-bearing for Stage 1 deictic resolution)
│   └── sag-client.ts                # HTTP + WebSocket SAG client for the Hub
│
├── modules/node-studio/
│   ├── manifest.ts                  # Studio manifest (studio_id, kinds, namespace)
│   ├── studio.tsx                   # The studio component (mounts in Hub)
│   ├── canvas/
│   │   ├── Canvas.tsx               # React Flow root
│   │   ├── layout.ts                # Borrowed from GraphView, NOT reused
│   │   ├── theme.ts                 # Borrowed patterns
│   │   └── viewport.ts              # Pan/zoom + selection state
│   ├── nodes/
│   │   ├── node-registry.ts         # Maps node_type → React component
│   │   ├── default-node.tsx         # Fallback renderer
│   │   ├── add-node-dialog.tsx      # UI for adding a node
│   │   ├── node-editor.tsx          # UI for editing node properties
│   │   └── node-deletion.ts         # Confirm-then-delete flow
│   ├── edges/
│   │   ├── edge-connector.ts        # Click-source-then-target connection UI
│   │   └── edge-editor.tsx          # Edge label / type editing
│   ├── sag-adapter/
│   │   ├── emit.ts                  # Wraps every interaction in a SAG event emit
│   │   └── kinds.ts                 # Catalog kinds for node-studio
│   └── bootstrap.ts                 # HTTP register_kind + register_studio at mount
│
└── docs/plans/triple-module-plan-2026-06-12.md  (this file)
```

### 3.2 SAG catalog kinds registered by node-studio

```ts
// modules/node-studio/sag-adapter/kinds.ts
export const NODE_STUDIO_KINDS = [
  { kind: 'node_studio.studio_ready',     payload_schema: { canvas_id: 'string' } },
  { kind: 'node_studio.node_added',       payload_schema: { node_id: 'string', node_type: 'string', position: 'object' } },
  { kind: 'node_studio.node_removed',     payload_schema: { node_id: 'string' } },
  { kind: 'node_studio.node_edited',      payload_schema: { node_id: 'string', field: 'string', old_value: 'any', new_value: 'any' } },
  { kind: 'node_studio.node_focused',     payload_schema: { node_id: 'string' } },
  { kind: 'node_studio.node_selected',    payload_schema: { node_ids: 'array' } },
  { kind: 'node_studio.edge_added',       payload_schema: { edge_id: 'string', source: 'string', target: 'string' } },
  { kind: 'node_studio.edge_removed',     payload_schema: { edge_id: 'string' } },
  { kind: 'node_studio.viewport_changed', payload_schema: { zoom: 'number', x: 'number', y: 'number' } },
] as const;
```

Every interaction emits one of these. The Stage 1 deictic resolver consumes `node_focused` / `node_selected` to resolve "the node I just touched" / "these three" against the most-recent events.

### 3.3 Backend change — `sag_studios` validation in dispatch

Current `backend/sag.py:operation_call`'s studio-dispatch branch (the `elif "studio" in target:` added in Seam D) accepts ANY string as `target.studio` and records an event. This means voice-transcript typos in Stage 1 will silently create new namespaces.

```python
# backend/sag.py — inside operation_call, before recording studio kind event:
elif "studio" in target:
    studio_id = target["studio"]
    # NEW: validate studio is registered
    cursor = conn.execute(
        "SELECT namespace FROM sag_studios WHERE studio_id = ?", (studio_id,)
    )
    row = cursor.fetchone()
    if row is None:
        raise HTTPException(
            status_code=400,
            detail=f"studio_id {studio_id!r} not registered in sag_studios; call register_studio first"
        )
    target_node = None
```

This is ~10 lines of code + a test. Adds ~1-2 hours to Stage 0.

### 3.4 Stage 0 acceptance criteria

| AC | Verifiable via |
|---|---|
| AC-S0-01 | `sag_studios` table populated by `bootstrap.ts` HTTP call before mount |
| AC-S0-02 | Dispatch with unregistered `target.studio` returns 400 with clear message |
| AC-S0-03 | Add node via UI emits `node_studio.node_added` with correct payload |
| AC-S0-04 | Remove node via UI emits `node_studio.node_removed` |
| AC-S0-05 | Edit node via UI emits `node_studio.node_edited` with old + new value |
| AC-S0-06 | Select node(s) emits `node_studio.node_selected` with array of node_ids |
| AC-S0-07 | Edge connection emits `node_studio.edge_added` with source + target |
| AC-S0-08 | Hub mounts node-studio successfully on startup; `studio_ready` event recorded |
| AC-S0-09 | `tsc --noEmit` clean (use `tsc -p tsconfig.app.json` per Seam C finding) |
| AC-S0-10 | `npm run build` clean |
| AC-S0-11 | Every interaction in 5-minute manual exercise produces correct event chain (verified via `GET /api/events?session_id=...`) |

### 3.5 Observable checkpoint A (after Stage 0)

**Pause before starting Stage 1.** Reflection prompts:

- *Does the canvas feel like a primitive that future studios will mount onto, or is it leaking node-studio-specific concerns?* (Critical — if leaking, Stage 2 and Stage 3 inherit the leak.)
- *Are the SAG events you see in the log when you add/edit/remove nodes the right granularity for "the X I just did" voice commands?* (If too noisy or too sparse, deictic resolution in Stage 1 will suffer.)
- *Anything in the GraphView patterns you borrowed that turned out to be wrong for the Hub-as-DAW model?* (Refactor here, not later.)
- *Open-ended: tell me anything that felt wrong about node-studio before we add voice.*

---

## 4. Stage 1 — Aria-core upgrade + SAG adapter + deictic resolver (voice-graph-rag → consumed by kg-factory)

### 4.1 Source-to-destination move

Source: `/storage/emulated/0/Download/claude-projects/jewelry-current/lib/aria-core/`

| Subdir / File | Destination | Notes |
|---|---|---|
| `AriaCore.ts` | `~/voice-graph-rag/packages/aria-core/src/AriaCore.ts` | Verbatim move; verify no `@/` imports leak |
| `index.ts` | `~/voice-graph-rag/packages/aria-core/src/index.ts` | Verbatim; will be appended for SAG + deictic exports |
| `audio/`, `commands/`, `context/`, `devhub/`, `knowledge/`, `persona/`, `providers/`, `state/`, `types/` | `~/voice-graph-rag/packages/aria-core/src/<same>/` | Verbatim moves |

### 4.2 NEW additions inside `~/voice-graph-rag/packages/aria-core/src/`

```
sag-adapter/
├── SagEmitter.ts          # Wraps every Aria callback → SAG event
├── kinds.ts               # Aria-core's catalog kinds
├── register.ts            # HTTP bootstrap to /api/sag/catalog/register
└── index.ts

deictic/
├── DeicticResolver.ts     # Resolves "the X I just touched" against SAG event log
├── canvas-resolver.ts     # node_studio.node_focused / node_selected → node_id list
├── temporal-resolver.ts   # "the second-to-last one" → time-ordered selection
├── intent-bridge.ts       # Aria CommandContext.deictic → resolved node_ids
└── index.ts
```

### 4.3 SAG catalog kinds registered by Aria-core

```ts
// aria-core/src/sag-adapter/kinds.ts
export const ARIA_CORE_KINDS = [
  { kind: 'aria_core.studio_ready',         payload_schema: { provider: 'string', context: 'string' } },
  { kind: 'aria_core.connection_opened',    payload_schema: { provider: 'string' } },
  { kind: 'aria_core.connection_closed',    payload_schema: { reason: 'string' } },
  { kind: 'aria_core.transcript_user',      payload_schema: { text: 'string' } },
  { kind: 'aria_core.transcript_aria',      payload_schema: { text: 'string' } },
  { kind: 'aria_core.command_received',     payload_schema: { function_name: 'string', args: 'object' } },
  { kind: 'aria_core.command_dispatched',   payload_schema: { target_studio: 'string', input: 'string', deictic_resolved: 'object' } },
  { kind: 'aria_core.status_changed',       payload_schema: { from: 'string', to: 'string' } },
  { kind: 'aria_core.error',                payload_schema: { source: 'string', message: 'string' } },
  { kind: 'aria_core.deictic_resolved',     payload_schema: { phrase: 'string', resolved_to: 'array' } },
  { kind: 'aria_core.deictic_unresolved',   payload_schema: { phrase: 'string', reason: 'string' } },
] as const;
```

### 4.4 SagEmitter wiring (the lift's smallest insight)

```ts
// aria-core/src/sag-adapter/SagEmitter.ts (pseudocode)
class SagEmitter {
  constructor(private sag: SagClient, private studio_id: string, private session_id: string) {}

  bindToAriaCallbacks(aria: AriaCore) {
    aria._config.onStatusChange = wrap(aria._config.onStatusChange, (status) => {
      this.sag.emit({ kind: 'aria_core.status_changed', payload: { from: prev, to: status } });
    });
    aria._config.onTranscript = wrap(aria._config.onTranscript, (type, text) => {
      const kind = type === 'user' ? 'aria_core.transcript_user' : 'aria_core.transcript_aria';
      this.sag.emit({ kind, payload: { text } });
    });
    // ... onUICommand, onAudio, onError similarly
  }
}
```

Every Aria callback gets a SAG event without disturbing host-app behavior. The lift is *additive*, not replacement.

### 4.5 Deictic resolver — the killer feature

```ts
// aria-core/src/deictic/DeicticResolver.ts
class DeicticResolver {
  /**
   * Resolves a deictic phrase ("these three", "the one I just selected",
   * "the second-to-last node") against the recent SAG event stream from
   * node-studio (and any other canvas-host studio).
   */
  async resolve(phrase: string, session_id: string): Promise<DeicticResolution> {
    // 1. Fetch last N events of kind node_studio.node_focused / node_selected
    const events = await this.sag.recentCanvasEvents(session_id, { limit: 50 });

    // 2. Pattern-match the phrase against known deictic templates
    //    Templates: "these N", "the last one", "the one I just X", "the second-to-last"
    const template = matchTemplate(phrase);

    // 3. Apply the template against the event stream → node_ids
    const resolved = applyTemplate(template, events);

    // 4. Emit aria_core.deictic_resolved OR aria_core.deictic_unresolved
    this.emit(resolved.success ? 'aria_core.deictic_resolved' : 'aria_core.deictic_unresolved',
              { phrase, resolved_to: resolved.node_ids, reason: resolved.reason });

    return resolved;
  }
}
```

The resolver is *bridged into Aria's command context* so that when a voice command arrives like `select_skills({ deictic: "these three" })`, the command handler can call `await resolver.resolve("these three", session_id)` to get concrete `node_ids` before dispatching the actual action.

### 4.6 kg-factory consumes Aria-core via npm file: dep

```jsonc
// kg-factory/frontend/knowledge-graph-factory/package.json
{
  "dependencies": {
    "@verbalogix/aria-core": "file:../../../voice-graph-rag/packages/aria-core"
    // ... existing deps
  }
}
```

Hub mount:

```tsx
// modules/Hub/aria-orb-mount.tsx
import { AriaCore, GeminiLiveProvider } from '@verbalogix/aria-core';
import { SagEmitter, DeicticResolver } from '@verbalogix/aria-core/sag-adapter';

const aria = new AriaCore({
  provider: new GeminiLiveProvider({ apiKey }),
  persona: kgFactoryPersona,
  contexts: [hubContext],
  onUICommand: (cmd) => hubRouter.dispatch(cmd),
  // ... callbacks bound by SagEmitter
});
const emitter = new SagEmitter(sagClient, 'aria_core', sessionId);
emitter.bindToAriaCallbacks(aria);
const resolver = new DeicticResolver(sagClient);
aria.contextEngine.addGlobalInjector(canvasContextInjector(hubFocusTracker));
```

### 4.7 Stage 1 acceptance criteria

| AC | Verifiable via |
|---|---|
| AC-S1-01 | Files moved verbatim from jewelry-current → voice-graph-rag/packages/aria-core/src; `tsc -p` clean |
| AC-S1-02 | `npm install` from kg-factory/frontend resolves the file: dep |
| AC-S1-03 | Hub mount renders Aria orb without crashing; `aria_core.studio_ready` event recorded |
| AC-S1-04 | Voice utterance "hello" produces `aria_core.transcript_user` event |
| AC-S1-05 | Aria response produces `aria_core.transcript_aria` event |
| AC-S1-06 | Function-call from provider produces `aria_core.command_received` → dispatched via SAG `operation_call` |
| AC-S1-07 | Deictic phrase ("the one I just selected") in voice command produces `aria_core.deictic_resolved` with correct `node_ids` AFTER selecting a node on canvas |
| AC-S1-08 | Unresolvable deictic phrase produces `aria_core.deictic_unresolved` with reason |
| AC-S1-09 | `tsc -p tsconfig.app.json --noEmit` clean for both kg-factory frontend AND voice-graph-rag aria-core package |
| AC-S1-10 | Voice utterance with typo → unregistered studio target → backend 400 error (proves Stage 0 dispatch validation works under voice) |
| AC-S1-11 | 4-event chain on cross-studio voice command: `aria_core.transcript_user → aria_core.command_received → sag.signal_routed → node_studio.<input>` — all share trace_id (proves E6 holds under voice) |

### 4.8 Observable checkpoint B (after Stage 1)

**Pause before starting Stage 2.** Reflection prompts:

- *Did adding voice surface any leak in node-studio's SAG event granularity?* (If yes, fix it before Stages 2+3 build on it.)
- *Is the deictic resolver catching the phrases you actually use, or are you adapting your speech to fit the templates?* (The latter is a smell — substrate should match speech, not vice versa.)
- *Where does the cross-project file: dep friction bite — install? hot reload? typecheck?* (Bad answer here means rethinking delivery model.)
- *Does the Hub feel like a host, or does it feel like a second KG Factory shell?* (DAW analogue should be visible by now.)
- *Open-ended: anything voice unlocked that you didn't expect?*

### 4.9 voice-graph-rag implementation sections (cross-project)

The aria-core upgrade lives in voice-graph-rag, so per project_session_separation, these tasks are performed in voice-graph-rag sessions, not kg-factory sessions:

- Move source files from jewelry-current → voice-graph-rag/packages/aria-core/src/
- Verify lift cleanliness (no `@/` imports, no jewelry-isms)
- Add `src/sag-adapter/` directory and all files
- Add `src/deictic/` directory and all files
- Update `packages/aria-core/package.json` deps + exports map
- Add `packages/aria-core/tsconfig.json` if not present
- Run `tsc -p` and `npm pack` (validates the file: dep target)
- Cross-link from `~/voice-graph-rag/docs/session-handoff-2026-06-12.md` to this plan

The kg-factory session work for Stage 1 begins ONLY after the voice-graph-rag work above is committed.

---

## 5. Stage 2 — rag-graph-pipeline (kg-factory)

### 5.1 Deliverables

```
kg-factory/modules/rag-graph-pipeline/
├── concept.md                   # already exists; do not rewrite
├── manifest.ts                  # studio_id="rag_graph_pipeline", namespace=same
├── studio.tsx                   # Mounts inside node-studio canvas; renders rag-projects/proj_*/ as graph
├── nodes/
│   ├── source-node.tsx          # Renders a source document
│   ├── chunk-node.tsx           # Renders a chunk
│   ├── question-node.tsx        # User-authored question
│   ├── retrieval-node.tsx       # Retrieval result (links to source/chunk)
│   └── bundle-node.tsx          # Final exportable bundle
├── adapters/
│   ├── project-loader.ts        # Reads rag-projects/proj_*/manifest
│   └── bundle-exporter.ts       # Writes back to project format
├── voice-commands/              # Registered with aria-core for voice integration
│   └── select-chunks.ts
└── bootstrap.ts                 # HTTP register_kind + register_studio
```

### 5.2 SAG catalog kinds

```ts
[
  'rag_pipeline.studio_ready',
  'rag_pipeline.project_loaded',
  'rag_pipeline.chunk_selected',
  'rag_pipeline.question_added',
  'rag_pipeline.edge_connected',
  'rag_pipeline.bundle_exported',
  'rag_pipeline.retrieval_run',
]
```

### 5.3 Acceptance criteria

| AC | Verifiable via |
|---|---|
| AC-S2-01 | Loading an existing `rag-projects/proj_*/` renders its sources/chunks/questions as graph nodes |
| AC-S2-02 | Selecting a chunk emits `rag_pipeline.chunk_selected` AND voice "tell me about this chunk" resolves via deictic to that chunk |
| AC-S2-03 | Adding a question via UI emits `rag_pipeline.question_added` |
| AC-S2-04 | Connecting question ↔ chunk emits `rag_pipeline.edge_connected` |
| AC-S2-05 | Export writes a valid bundle manifest back to project dir |
| AC-S2-06 | `npm run build` clean |

### 5.4 Observable checkpoint C (after Stage 2)

- *Does the human-connection thesis demo (select-nodes-ask-Claude) work end-to-end via voice?*
- *What surprised you that you'd miss if rag-graph-pipeline disappeared?*
- *Anything about the rag-projects format that needs to change to fit the canvas?*
- *Did Stage 2 surface NLKE ↔ kg_intelligence merge pressure?* (Tracks R3.)

---

## 6. Stage 3 — agentic-studio (kg-factory)

### 6.1 Deliverables

```
kg-factory/modules/agentic-studio/
├── concept.md                   # exists
├── NOF-FORMAT-SPEC.md           # exists
├── NOF-CASCADE-DIALECT.md       # exists
├── nof_parser.py                # exists (reuse)
├── manifest.ts                  # NEW: studio_id, kinds, namespace
├── studio.tsx                   # NEW: LangGraph-style state machine on canvas
├── nodes/
│   ├── model-node.tsx           # AI model
│   ├── skill-node.tsx           # Tool / function
│   ├── instruction-node.tsx     # System prompt fragment
│   ├── persona-node.tsx         # Persona config
│   └── state-node.tsx           # State machine node (langgraph-style)
├── adapters/
│   ├── nof-importer.ts          # Uses existing nof_parser.py via fetch to backend
│   └── nof-exporter.ts          # Exports graph → NOF artifact
├── voice-commands/
│   └── run-graph.ts             # Voice "run this graph" → triggers execution
└── bootstrap.ts
```

### 6.2 SAG catalog kinds

```ts
[
  'agentic_studio.studio_ready',
  'agentic_studio.nof_imported',
  'agentic_studio.node_added',
  'agentic_studio.graph_validated',
  'agentic_studio.graph_run_started',
  'agentic_studio.graph_run_completed',
  'agentic_studio.nof_exported',
]
```

### 6.3 Acceptance criteria

| AC | Verifiable via |
|---|---|
| AC-S3-01 | Importing an existing NOF artifact renders it as nodes/edges on canvas |
| AC-S3-02 | Adding a model+skill+instruction graph runs end-to-end (state flows through nodes) |
| AC-S3-03 | Exporting back to NOF round-trips cleanly (import → no-op edits → export → byte-identical) |
| AC-S3-04 | Voice "run this graph" triggers `graph_run_started`, runs to completion, emits `graph_run_completed` |
| AC-S3-05 | NOF parser surfaces all spec'd primitives in node-type registry (no missing types) |
| AC-S3-06 | `npm run build` clean |

### 6.4 Observable checkpoint D (after Stage 3)

- *Does NOF survive contact with a real agentic graph, or did it surface gaps?*
- *Is the recursion test from main-concept.md visible? (a studio producing nodes that another studio consumes)*
- *What's the next module you'd want — or did the substrate feel done at three?*
- *Open: was anything proven false that we assumed at the start?*

---

## 7. Observable checkpoints summary

| After | Checkpoint label | Goal | See |
|---|---|---|---|
| Stage 0 | Checkpoint A — Substrate observability | Are the SAG events the right granularity for voice + future studios? | §3.5 |
| Stage 1 | Checkpoint B — Voice integration insight | Does Aria + deictic feel natural? What did voice unlock? | §4.8 |
| Stage 2 | Checkpoint C — Human-connection thesis demo | Does the dogfood demo work? | §5.4 |
| Stage 3 | Checkpoint D — Recursion + NOF stress | Did NOF hold? Substrate done at 3? | §6.4 |

Per `feedback_observable_checkpoints.md`: **the hedged insights at these checkpoints are the highest-value moments of the plan.** Do not skip under time pressure.

---

## 8. Cross-project file ownership

| File / dir | Project | Session boundary |
|---|---|---|
| `kg-factory/modules/node-studio/**` | kg-factory | kg-factory sessions only |
| `kg-factory/modules/Hub/**` | kg-factory | kg-factory sessions only |
| `kg-factory/modules/rag-graph-pipeline/**` | kg-factory | kg-factory sessions only |
| `kg-factory/modules/agentic-studio/**` | kg-factory | kg-factory sessions only |
| `kg-factory/backend/sag.py` (validation change) | kg-factory | kg-factory session |
| `kg-factory/docs/plans/triple-module-plan-2026-06-12.md` (this) | kg-factory | kg-factory session |
| `voice-graph-rag/packages/aria-core/src/**` | voice-graph-rag | voice-graph-rag sessions only |
| `voice-graph-rag/packages/aria-core/package.json` (exports map) | voice-graph-rag | voice-graph-rag session |
| `voice-graph-rag/docs/Aria-integration-subjects-2026-06-12.md` (already written) | voice-graph-rag | voice-graph-rag session |
| `voice-graph-rag/docs/session-handoff-2026-06-12.md` (cross-link update) | voice-graph-rag | voice-graph-rag session |

Per `feedback_project_session_separation.md`: respect this boundary. If a kg-factory session has work that lives in voice-graph-rag, *plan the work* but *defer execution* to a voice-graph-rag session. Same in reverse.

---

## 9. Risk register

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Aria-core has jewelry-isms not visible at index.ts level (deeper modules import jewelry-specific helpers) | medium | high — would require refactoring during lift | Stage 1 first task: grep aria-core for `@/`, `storekit`, `jewelry`. Surface anything BEFORE moving. |
| R2 | npm file: dep relative path breaks under Termux's filesystem quirks | low | medium — could force symlink fallback | Verify with `npm install` on bare clone before relying on it. |
| R3 | NLKE ↔ kg_intelligence merge pressure surfaces at Stage 2 dogfood and blocks human-connection demo | medium | medium — would push merge work into critical path | Track at Checkpoint C; if it bites, plan as Stage 2.5 (paused Stage 3). |
| R4 | Deictic resolver template-matching is too brittle for natural speech | medium | high — kills the killer-feature demo | Mitigate via real dogfood at Checkpoint B; collect failed phrases as J-style log; iterate on templates. |
| R5 | Stage 0 SAG event granularity wrong (too noisy / too sparse) — only visible after Stage 1 voice integration | medium | high — would require Stage 0 refactor under Stage 1 | Allocate refactor time in Checkpoint B; do NOT cement granularity until after Checkpoint B. |
| R6 | LangGraph-style execution in Stage 3 reveals gaps in the SAG dispatch path (e.g. server-side handler still missing per D-REVIEW §5) | medium | medium — Stage 3 may need a v1.3 dispatch upgrade | Acceptable risk; track and document as next-cycle work. |
| R7 | Session-separation discipline degrades — voice-graph-rag work creeps into kg-factory sessions | low | low — but compounds over time | Reread `feedback_project_session_separation.md` at session start. |

---

## 10. Open questions deferred from this plan

These were considered and parked. None block start of Stage 0.

1. **NLKE ↔ kg_intelligence merge.** Whether to unify the two retrieval subsystems or keep them parallel with a bridge. Tracked as R3. Decision deferred until Checkpoint C reveals which is forced.
2. **Aria-core NLKE on kg-factory's graph data.** Aria-core's `KGAdapter` interface could read directly from kg-factory's master-kg.db. Decision deferred until Stage 1 ships; revisit at Checkpoint B.
3. **First open-source repo from `~/voice-graph-rag/docs/Aria-integration-subjects-2026-06-12.md` to integrate.** Pick one once Stage 1 ships and the upgraded aria-core is dogfood-verified inside kg-factory. Excalidraw (Sequence C) recommended for the dual-product crossover.
4. **Hub UX beyond minimum.** Transport bar, patch-bay view, mixer/event stream view, browser/catalog view (per `project_hub_as_daw_studios_as_vst.md`). Not in scope here; each is a follow-up after Stage 3.
5. **Server-side handler dispatch (D-REVIEW §5).** Required for multi-process or remote studios. Not needed for the three modules planned here since they all mount in-Hub. Deferred to v1.3.
6. **Whether agentic-studio's first dialect is the existing NOF-CASCADE-DIALECT or a fresh LangGraph mapping.** Decide at start of Stage 3 based on what `nof_parser.py` actually parses today (re-read before starting).

---

## 11. What this plan deliberately does NOT promise

- **Not a production deployment plan.** No CI/CD, no version pinning beyond Termux working set, no release engineering.
- **Not a sales-ready demo.** Voice-operated kg-factory is dogfood; converting to a sellable demo is a separate session-arc after Checkpoint C.
- **Not a finished Hub UX.** Hub here is minimum-viable mount points + studio loading. DAW UX (transport bar, patch bay, etc.) is follow-up.
- **Not a refactor of legacy KG Factory.** GraphView.tsx remains; the new Hub coexists.
- **Not a scanner-training engagement.** The integration-subjects file pairs with this plan but is executed in voice-graph-rag sessions, separately.

---

## 12. Resumption protocol for next session

When a future session picks this up, the entry point is:

1. Read this file (you are here).
2. Read `poc-seam-d/REVIEW.md` §1.5 (the v1.2 gap we're closing in Stage 0).
3. Read `~/voice-graph-rag/docs/session-handoff-2026-06-12.md` §2 if Stage 1 is next (Studio CLI conventions transfer to Aria-core packaging).
4. Run `git status` + `git log -5` to see what's already committed.
5. Identify the current stage by checking which acceptance criteria from §3 / §4 / §5 / §6 are still open.
6. Resume at the first un-checked AC.

If a checkpoint review (A/B/C/D) is pending, *do that first* before starting next stage — per the observable-checkpoints discipline, skipping is the single biggest mistake the plan can make.

---

*End of plan. Triple-module build is now scoped, sequenced, and ready. Stage 0 begins at the next implementation session — but no code lands until the user confirms this plan reads correctly. The observable-checkpoint discipline gates each stage's exit; the session-separation discipline gates each project's boundary.*
