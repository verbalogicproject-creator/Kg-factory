## Checkpoint A — node-studio + Hub extension + SAG dispatch validation + awareness backend + context-tracks (2026-06-13)

```yaml
ai_card:
  id: checkpoint.a.2026-06-13
  kind: stage_checkpoint
  stage: 0
  predecessor: docs/plans/triple-module-plan-completion-2026-06-13.md
  base_plan: docs/plans/triple-module-plan-2026-06-12.md
  status: gate_open
  cycle_first_commit: e81f1eb  # feat(sag): source_class + content_checksum columns + schema_versions table
  cycle_last_commit:  686b20f  # feat(hub): claude-bridge routes Claude-mode messages
  total_commits: 25
```

### 1. AC results table

Each row records the AC, the result class, and the evidence. "Code-path PASS" means the wire is in place + compile/build/smoke verified + ready to be exercised by the manual E1 walk in §1A below; the user's E1 run captures the live trace_ids. "PARTIAL" entries are honest disclosures of Stage 0 scope cuts with a pointer to the future slot that closes them.

| AC | Result | Evidence |
|---|---|---|
| AC-S0-01 (sag_studios populated via bootstrap.ts HTTP) | code-path PASS | `modules/node-studio/src/bootstrap.ts` calls `registerKinds` → `POST /api/sag/catalog/register` + `registerStudio` → `POST /api/sag/register_studio` (new endpoint in B0, commit `4b8424c`); `studio.tsx` C7 (`b33ff65`) calls `bootstrap()` on first mount with a useRef guard against double-fire. Live verification: after E1 step 1, `SELECT * FROM sag_studios WHERE studio_id='node_studio'` returns a row. |
| AC-S0-02 (unregistered target.studio → 400) | PASS | Commit `8e95c49` adds the `sag_studios` lookup inside `operation_call`'s studio branch. In-process smoke (in commit body): POST with `target.studio='unregistered_ghost'` → `CallRejected` raised, `sag.target_not_found` event recorded with payload `{target, reason:"...not registered..."}`. Same flow under HTTP returns 400 via FastAPI's existing `CallRejected → HTTPException(400)` mapping. Live re-verification: E1 optional curl appendix. |
| AC-S0-03 (Add node UI emits node_added) | code-path PASS | `modules/node-studio/src/nodes/add-node-dialog.tsx` + bindings.addNode in `hooks/use-node-studio-bindings.ts` (`47790df`); generates `node_id = crypto.randomUUID()`, drops at `nextGridPosition`, emits `node_studio.node_added` with `{node_id, node_type:'default', position}`. Live verification: E1 step 2 captures the trace_id. |
| AC-S0-04 (Remove node UI emits node_removed) | code-path PASS | `nodes/node-deletion.ts` + bindings.removeSelectedNodes / removeNode (`de4d57c`); Delete-key handler in `studio.tsx` (C7) calls removeSelectedNodes after `confirmDeletion`. Multi-select emits one `node_removed` per node sequentially. Live verification: E1 step 6 captures trace_id. |
| AC-S0-05 (Edit node emits node_edited with old + new) | code-path PASS | `nodes/node-editor.tsx` + bindings.editNodeField (`fb13bc3`); short-circuits when old === new (no spam on blur-without-change). Payload `{node_id, field:'label', old_value, new_value}` matches base plan §3.2. Live verification: E1 step 3 captures trace_id with both values populated. |
| AC-S0-06 (Selection emits node_selected) | code-path PASS | bindings.handleSelectionChange (`a639958`) — 100 ms debounce on React Flow's `onSelectionChange`, sort + fingerprint dedup so identical-but-reshuffled selections don't re-emit. Payload `{node_ids: string[]}`. Live verification: E1 step 4. |
| AC-S0-07 (Edge connection emits edge_added) | code-path PASS | `edges/edge-connector.ts` (`canonicalize`) + bindings.handleConnect (`1be9a4b`); rejects null endpoints + self-loops upfront; emits only when `canvas.addEdge` accepts (duplicate source→target pairs are silently de-duped at the viewport layer). Payload `{edge_id, source, target}`. Live verification: E1 step 5. |
| AC-S0-08 (Hub mounts node-studio; studio_ready recorded) | code-path PASS | `hub/src/components/StudioPane.tsx` (`8b8cfb0`) returns `<NodeStudio client={...} session_id={...}>` when `studio_id === 'node_studio'`. `studio.tsx` (`b33ff65`) emits `node_studio.studio_ready` with `{canvas_id: uuid}` after bootstrap. Live verification: E1 step 1. |
| AC-S0-09 (tsc -p hub/tsconfig.app.json --noEmit clean) | PASS | After every Hub-touching commit. Last green run: post-D5 (`686b20f`). Command run from `hub/`: `node node_modules/typescript/bin/tsc -p tsconfig.app.json --noEmit` — empty output (no diagnostics). |
| AC-S0-10 (cd hub && npm run build clean) | PASS | After every Hub-touching commit. Final post-D5: `1932 modules transformed`, `431KB bundle`, `134KB gzipped`, `built in 686ms`. Baseline pre-Stage-0 was 1908 modules / 413KB. Growth: +24 modules (node-studio source + atlas client + chat panel components), +18KB. |
| AC-S0-11 (5-min manual exercise — event chain via GET /api/events) | gate_open | The full E1 walk (§1A below) is the verification primitive per the user's instruction "verify behavior via SAG events, not via test assertions alone." Pending the user's runtime walk-through with `session_id=stage-0-checkpoint-a-1`. Capture trace_ids per step into the §1A evidence column. |
| AC-S0-12 (sag_studio_states populated; node-studio pushes snapshots) | code-path PASS | Table created in `a9577db`. Endpoint `POST /api/atlas/studio_state` (`0c5754c`) with studio-registration gate. `studio.tsx` C7 (`b33ff65`) wires `makeDebouncedStatePusher(250ms)` to a `useEffect` on `(nodes, edges, selectedNodeIds)` — every meaningful canvas change pushes a fresh snapshot. Live verification: E1 step 8 — `GET /api/atlas/snapshot?session_id=…` shows `studios.node_studio` with current canvas. |
| AC-S0-13 (sag_errors_dedup dedups by error_type+message+studio_id) | PASS | Helper `record_error` in `0ce6848` uses select-then-update-or-insert. In-process smoke (commit body): first call inserts (deduped=False, occ=1); same-key second call updates (deduped=True, occ=2); different-message new row. studio.tsx wraps handlers in try/catch → `recordError` so production-traffic dedup will engage on repeat failures. |
| AC-S0-14 (GET /api/atlas/snapshot returns valid JSON) | PASS | Helper + endpoint in `ac661ce`. In-process smoke confirms all four sections (`studios`, `recent_events`, `unresolved_errors`, `stats`) populate; 1-second cache verified by same-`timestamp` on back-to-back calls. Live verification: E1 step 8 curl. |
| AC-S0-15 (Context CRUD + .jsonl export) | PASS | Tables `2abc92d`. CRUD endpoints `2abc92d`. Export endpoint `9a54f5b`. In-process smoke: create + append two messages + list returns both in ASC order; delete cascades to messages (FK ON DELETE CASCADE with `PRAGMA foreign_keys=ON` on delete connection); unknown context_id → 404; export returns valid `.jsonl` with `type=message` lines. |
| AC-S0-16 (Hub chat surface shows N tracks; per-track model selector) | code-path PASS | `hub/src/components/chat/ContextTracks.tsx` + `ModelSelector.tsx` + `ContextTracksPanel.tsx` (`ad009f3`). Auto-creates "default" track on Hub launch if no contexts exist (R8 mitigation). Inline "+ new track" button. Per-track model_id held in a ref-backed Map so switching tracks preserves choices. Mounted in `App.tsx` aside (260px height) below the legacy `ChatPanel`. Live verification: E1 step 9 — Hub shows the strip + dropdown. |
| AC-S0-17 (Aria → Claude switch routes through claude-bridge w/o losing prior messages) | code-path PASS | `hub/src/components/chat/claude-bridge.ts` (`686b20f`). Prior-message preservation is mechanical: `sag_context_messages` is durable; switching the model selector only changes the `model_id` written on the *next* outbound message. Bridge fires when `activeModel === 'claude'`: exports the context as `.jsonl`, triggers a browser download, appends a system-role confirmation back to the same track. Live verification: E1 step 9 — start a track under Aria, type a message, switch to Claude, send another, observe the bridge fire and the prior message persist. |
| AC-S0-18 (Exported .jsonl resumes a Claude session) | PARTIAL | Stage 0 ships the minimal canonical shape from B5 (`9a54f5b`): one `{type:"message", role, content, model, timestamp, metadata}` JSON object per line in `timestamp ASC` order. Inspectable + pipe-able into Claude as context. NOT byte-identical to Claude Code's internal transcript format (which carries `parentUuid` chains + `sessionId` envelope per line). Native `claude --resume <file>` may not consume this without conversion. Slot for full parity: **Stage 5 (claude-bridge studio)** per completion doc §6. Live verification: E1 step 9 attempts the resume; pass/partial gets recorded by the user. |

### 1A. E1 manual exercise — script for the user's runtime walk

Per the plan's E1 step + the methodology's "SAG events are the verification primitive" discipline. Run this once after the user pulls the cycle's commits + restarts the backend + Hub.

Setup:
- `./start-backend.sh` (loads `e81f1eb..686b20f` so the new migrations apply on first DB touch).
- `cd hub && npm run dev` (port whatever the Hub's `vite.config.ts` resolves; Hub auto-mounts).
- Hub URL: `http://127.0.0.1:5173/?session_id=stage-0-checkpoint-a-1`.

Walk:
1. Mount node-studio — click the studio in SessionPane. Expect: `node_studio.studio_ready` in EventStreamView and via `GET /api/events?session_id=stage-0-checkpoint-a-1&limit=5`.
2. Add two nodes — type labels in the top-left form, hit Add. Expect: 2 × `node_studio.node_added`.
3. Edit one node's label — click it, edit in the top-right inspector. Expect: `node_studio.node_edited` with `old_value` and `new_value` populated.
4. Select both nodes — drag-select. Expect: `node_studio.node_selected` with `node_ids` array of 2.
5. Connect them — drag from one node's bottom handle to the other's top handle. Expect: `node_studio.edge_added` with `source` and `target`.
6. Remove one node — select it, press Delete, confirm. Expect: `node_studio.node_removed`.
7. `curl http://127.0.0.1:8000/api/events?session_id=stage-0-checkpoint-a-1` and confirm chronological event chain.
8. `curl http://127.0.0.1:8000/api/atlas/snapshot?session_id=stage-0-checkpoint-a-1` and confirm `studios.node_studio.state_data` shows current canvas (1 node, 0 edges after step 6 — the edge was removed transitively).
9. In the ContextTracksPanel (bottom-right): default track exists; switch model to Claude; type "test export"; observe browser download + system confirmation message.

### 2. Reflection prompts (user fills in)

_Per `feedback_observable_checkpoints.md`. Pre-written; only the user can answer._

- *Does node-studio's canvas feel like a primitive that future studios (rag-graph-pipeline Stage 2, agentic-studio Stage 3) will mount onto, or is it leaking node-studio-specific concerns into the substrate?* (Critical — if leaking, Stage 2 and 3 inherit the leak.)
- *Are the SAG events you see in the log when you add / edit / remove nodes the right granularity for Stage 1's "the X I just did" voice deictic resolution?* (Too noisy — too sparse — both are problems for the deictic resolver.)
- *Anything in the GraphView patterns you borrowed for the Canvas turned out to be wrong for the Hub-as-DAW model?* (Refactor here, not later.)
- *Does the FL-Studio-mixer chat model (context-tracks + per-track model selector) match how you actually want to think about parallel conversations, or does the chat-as-event-log surface (the legacy `ChatPanel` still mounted above it) feel like the right substrate and tracks were over-built?* (R8 surface — answer here decides whether Stage 5 unifies them or doubles down on the two-surface coexistence.)
- *The Atlas snapshot endpoint vs. the SAG event log — which do you reach for first when asking "what's happening right now?"* (Tells us whether the awareness backend justified the complexity or whether replaying events would have been fine.)
- *Open-ended: tell me anything that felt wrong about node-studio / the new surfaces / the chat model before we add voice in Stage 1.*

### 3. Hedged-insight surfacing

_The single highest-value question per `feedback_observable_checkpoints.md`. Empirically: SAG Checkpoints A/B (the 2026-06-05 session) produced the highest-leverage architectural reframes of any plan stage when this slot was filled honestly. Left blank — only the user can answer._

- *What did you almost not say because you weren't sure if it mattered?*

### 4. Plan revisions captured

This cycle did not amend `triple-module-plan-2026-06-12.md` or `triple-module-plan-completion-2026-06-13.md`. All work landed against the locked scope. Three additive items were folded in per the user's pre-plan approval of the v3-horizon §7.1 recommendation:

- `collaboration_events.source_class` column (default `'studio_event'`) — commit `e81f1eb`.
- `collaboration_events.content_checksum` column (deterministic SHA-256 over canonical JSON) — commit `e81f1eb`.
- `sag_schema_versions` table seeded with `('sag_atlas_v0', 1)` + `('atlas_v2_stage0', 1)` — commits `e81f1eb`, `a9577db`.

One interface scope addition not in the base plan but required for AC-S0-01 to be reachable from the frontend:
- `POST /api/sag/register_studio` HTTP endpoint — commit `4b8424c` (the Python helper existed but had no HTTP surface). Note in `triple-module-plan-2026-06-12.md` for re-issue if a future session catalogs every endpoint.

Two structural decisions confirmed during execution (already in the plan's locked-decisions block but worth noting for the audit trail):
- Hub lives at `hub/` (not `modules/Hub/`) — node-studio mounted into the existing Antigravity-built Hub via the path alias.
- `modules/node-studio/src/` consumed via tsconfig path alias `@modules/node-studio` + Vite resolve alias (commit `45e817e`). A `modules/node-studio/node_modules` symlink → `../../hub/node_modules` is the local resolution helper; gitignored at the `node_modules/` rule level.

### 5. Next-stage gate decision

_User fills in._

- [ ] Proceed to Stage 1 (Aria-core upgrade in voice-graph-rag, per session-separation discipline).
- [ ] Hold; surface specific blockers below.
- [ ] Iterate on Stage 0 (fix what came up in §3).

Blockers (if any):

---

*End of CHECKPOINT-A. §1 + §1A + §4 populated from the cycle's evidence. §2 / §3 / §5 are open for the user. The gate is not closed until the hedged-insight slot in §3 is answered honestly — that's the load-bearing item per the observable-checkpoints discipline.*
