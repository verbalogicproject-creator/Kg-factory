# CHECKPOINT-B — modules/aria-core/ port-forward + sag-adapter (Stage 1)

```yaml
ai_card:
  id: checkpoint.b.2026-06-16
  kind: stage_checkpoint
  stage: 1
  predecessor: docs/plans/checkpoints/CHECKPOINT-A.md
  base_plan: ~/.claude/plans/polymorphic-finding-hamming.md  # Atlas Canonical Substrate Build Plan
  status: gate_open
  cycle_first_commit: 881f626  # chore(aria-core): scaffold module dir + ctx docs + Hub alias
  cycle_last_commit:  340c023  # feat(hub): mount aria-core — SagClient adapter + dev-mode smoke bootstrap
  total_commits: 13
  source_of_port: /storage/emulated/0/Download/claude-projects/ARIA-Therapeutic--main/src/lib/aria-core/
  files_lifted: 47
  files_new: 8  # sag-adapter/* + hub/src/lib/aria-core-*.ts
```

### 1. AC results table

Each row records the AC, the result class, and the evidence. "Code-path PASS" means the wire is in place + compile/build verified + ready to be exercised by the manual E1 walk in §1A. The user's E1 run captures the live trace_ids and turns `code-path PASS` into `PASS`.

| AC | Result | Evidence |
|---|---|---|
| AC-S1-01 (modules/aria-core/ scaffold w/ ctx 3-file docs) | PASS | Commit `881f626`. Files: `concept.md`, `start-here.md`, `aria-core.ctx`, `aria-core.md`. Pattern matches `modules/node-studio/`'s implicit pattern (start-here is the routing index, ctx is the local cluster graph, md is the full reference). |
| AC-S1-02 (Hub tsconfig + vite alias for @modules/aria-core) | PASS | Commit `881f626`. `hub/tsconfig.app.json` paths + include extended; `hub/vite.config.ts` resolve.alias extended. Mirrors `@modules/node-studio` pattern. `modules/aria-core/node_modules → ../../hub/node_modules` symlink resolves runtime deps from the same install. |
| AC-S1-03 (types/ lifted verbatim, 8 files) | PASS | Commit `b8e44c9`. All `export type` for type-only, `export` for runtime constants. Compatible with hub's `verbatimModuleSyntax` + `erasableSyntaxOnly` out of the box. Hub typecheck clean. |
| AC-S1-04 (state/ + zustand dep, 6 files) | PASS | Commit `587a3a4`. zustand@^5.0.14 added to `hub/package.json`. 5 of 6 files lifted in commit 3 (ariaStateMachine, sessionStore, reportPadStore, suggestionStore, sqliteSessionStore); kgStore.ts deferred to commit 9 (dep on persona+knowledge). Two erasableSyntaxOnly fixes: sqliteSessionStore's parameter-property constructor → field+assignment; sessionStore dropped unused `get` parameter. |
| AC-S1-05 (commands/ lifted, 3 files) | PASS | Commit `2226ed6`. CommandRegistry, CommandRouter, builtinCommands. CommandRouter parameter-property constructor → field+assignment fix. |
| AC-S1-06 (context/ lifted, 2 files) | PASS | Commit `5bc8bca`. ContextEngine + PromptBuilder. Clean first try. |
| AC-S1-07 (persona/ + zod dep, 5 files) | PASS | Commit `d1cc803`. zod@^3.24.0 added. personaSchema, personaLoader, cartridgeSchema, cartridgeTypes, cartridgeLoader. Barrel-export-name discovery: cartridgeLoader exports `validateCartridge`/`personaFromCartridge`/`enabledTools` (not `loadCartridge`); src/index.ts now reflects actual surface. |
| AC-S1-08 (providers/ + @google/genai dep, 4 files) | PASS | Commit `93cdf51`. @google/genai@^1.45.0 added. base, geminiLive, geminiLiveSDK, types. base.ts dropped unused FunctionCall type import. WebLLM + GGUF providers deferred to Stage 2 alongside per-node model selector. |
| AC-S1-09 (audio/ lifted, 4 files) | PASS | Commit `c0e064e`. pcmHelpers, micCapture, playbackScheduler, barrel. Clean first try; uses Web Audio API + browser globals only. |
| AC-S1-10 (knowledge/ + deferred kgStore, 12 files) | PASS | Commit `d7ae7d0`. 11 knowledge/ files + state/kgStore.ts (deferred from commit 3). Three erasableSyntaxOnly/strict adjustments: weightProfiles.ts `enum QueryIntent` → `const QueryIntent` + `as const` + value-type alias (API surface preserved); graphScorer.ts `gamma` → `_gamma` (reserved-for-future-use prefix); memoryFusion.ts dropped unused `defaultRetrievalConfig` import; kgStore.ts parameter-property → field+assignment. |
| AC-S1-11 (devhub/ lifted, 2 files) | PASS | Commit `779ba88`. RingBufferLogger + CommandAuditTrail. No fixes needed. |
| AC-S1-12 (AriaCore.ts orchestrator lifted) | PASS | Commit `960bb27`. 339-line orchestrator. Public src/index.ts finalized — stripped the in-flight `ARIA_CORE_SCAFFOLD` marker; AriaCore + AriaCoreConfig + ReportPadAdapter are the top-level entry. |
| AC-S1-13 (sag-adapter — load-bearing Aria → Atlas piece) | code-path PASS | Commit `93d7798`. 7 new files in `modules/aria-core/src/sag-adapter/`: types (SagClient), manifest (11 kinds in `aria_core` namespace), emitter (binds session_id), sag-router (wraps CommandRouter — emit invoked → dispatch → emit completed-or-failed + recordError), studio-state-pusher (debounced 250ms POST /api/atlas/studio_state), bootstrap (registerKinds + registerStudio idempotent), index barrel. Safe-emit pattern: SAG outage logs and continues; voice loop is not blocked on the map being up. Live verification: E1 walk steps 1-3 turn the wrapper-class assertions into trace_ids. |
| AC-S1-14 (Hub mount — SagClient impl + dev-mode smoke bootstrap) | code-path PASS | Commit `340c023`. `hub/src/lib/aria-core-client.ts` mirrors `node-studio-client.ts` exactly; `hub/src/lib/aria-core-bootstrap.ts` exposes `installAriaCoreSmoke(session_id)` (promise-cached, React StrictMode-safe); `hub/src/App.tsx` adds a once-on-mount useEffect that calls it. Smoke handle on `window.__ariaCore` for the manual E1 walk. Bootstrap failure is non-fatal — Hub continues without aria-core. |
| AC-S1-15 (tsc -p hub/tsconfig.app.json --noEmit clean) | PASS | After every aria-core / Hub-touching commit. Cumulative strict-tsconfig fixes captured per-commit (see AC-S1-04, AC-S1-05, AC-S1-10). Final post-`340c023`: empty output. |
| AC-S1-16 (cd hub && npm run build clean) | PASS | After every aria-core / Hub-touching commit. Bundle progression: 436KB (Stage 0 baseline through commit 12) → 515KB (commit 13 — zustand + @google/genai + zod now imported by Hub via aria-core's barrel). Vite warned about the >500KB chunk; addressed in Stage 2 with route-level code splitting (node-studio v2 plans dynamic imports for the per-node WebLLM model loader). |
| AC-S1-17 (3 live verbalogix.com deployments untouched) | PASS | Stage 1 work landed only under `modules/aria-core/`, `modules/aria-core/aria-core.{md,ctx}`, `modules/aria-core/start-here.md`, `modules/aria-core/concept.md`, `hub/tsconfig.app.json`, `hub/vite.config.ts`, `hub/package.json`, `hub/package-lock.json`, `hub/src/App.tsx`, `hub/src/lib/aria-core-{client,bootstrap}.ts`. No file under `ARIA-Therapeutic--main/`, `atlas-gemini/`, `jewelry-current/`, or any verbalogix deploy target was modified — these were read-only port sources. |
| AC-S1-18 (5-min manual exercise — aria-core registration + emit chain via window.__ariaCore) | gate_open | The full E1 walk (§1A below) is the verification primitive. Pending the user's runtime walk-through with `session_id=stage-1-checkpoint-b-1`. Capture trace_ids per step into the §1A evidence column. |

### 1A. E1 manual exercise — script for the user's runtime walk

Per Stage 1's "the substrate works end-to-end" gate and the methodology's "SAG events are the verification primitive" discipline. Run this once after pulling `881f626..340c023`, restarting backend, and rebuilding Hub.

Setup:
- `./start-backend.sh` (no new migrations this cycle — Stage 0's schema is sufficient; aria-core's 11 kinds register at runtime through `/api/sag/catalog/register`).
- `cd hub && npm install` (picks up zustand + zod + @google/genai if not yet installed locally).
- `cd hub && npm run dev`.
- Hub URL: `http://127.0.0.1:5173/?session_id=stage-1-checkpoint-b-1`.

Walk:
1. **Mount Hub** → DevTools console shows `[aria-core] bootstrap: { studio_id: 'aria_core', registered_kinds: […11 entries…], skipped_kinds: [], errors: [], studio_already_registered: false }`. The kinds list shows all 11 from `modules/aria-core/src/sag-adapter/manifest.ts`.
2. **Verify SQL** — in another terminal: `sqlite3 backend/master-kg.db "SELECT studio_id, namespace, registered_at FROM sag_studios WHERE studio_id='aria_core'"` returns one row. `SELECT COUNT(*) FROM sag_catalog WHERE owner_studio='aria_core'` returns 11.
3. **Emit a typed kind**:
   ```js
   await window.__ariaCore.emit('aria_core.studio_ready', {
     persona_name: 'smoke', initial_context: 'platform'
   })
   ```
   Expect: returns `{ id, kind, timestamp, trace_id }` from the helper. Confirm event in `curl http://127.0.0.1:8000/api/events?session_id=stage-1-checkpoint-b-1`.
4. **Push studio state**:
   ```js
   await window.__ariaCore.pushState({
     status: 'idle', isConnected: false, currentContext: 'platform'
   })
   ```
   Wait ~300ms for debounce. Confirm in `curl http://127.0.0.1:8000/api/atlas/snapshot?session_id=stage-1-checkpoint-b-1` — `studios.aria_core.state_data.status === 'idle'`.
5. **Record an error**:
   ```js
   await window.__ariaCore.recordError({
     error_type: 'aria_core.smoke.test', message: 'manual smoke from CHECKPOINT-B'
   })
   ```
   Expect: returns `{ id, deduped: false, occurrences: 1, … }`. Re-run the same call — expect `{ deduped: true, occurrences: 2 }`. Confirm the row appears in `AtlasConsole` panel.
6. **Verify the sag-router can fail gracefully** — simulate by emitting an unregistered kind:
   ```js
   await window.__ariaCore.emit('aria_core.fake_kind', { x: 1 }).catch(e => console.log('expected reject:', e))
   ```
   Expect: backend returns `sag.input_not_declared` rejection; the helper rejects with a 400. Note this is a probe of the existing Stage 0 dispatch-validation surface; aria-core's manifest controls which kinds are valid for this studio.
7. **Curl summary**:
   ```sh
   curl -s http://127.0.0.1:8000/api/events?session_id=stage-1-checkpoint-b-1 | jq '.events[] | {kind, trace_id}'
   curl -s http://127.0.0.1:8000/api/atlas/snapshot?session_id=stage-1-checkpoint-b-1 | jq '{studios: .studios | keys, stats}'
   ```
   Capture the trace_ids per AC-S1-13 / AC-S1-14 / AC-S1-18 evidence columns above.

### 2. Reflection prompts (user fills in)

_Per `feedback_observable_checkpoints.md`. Pre-written; only the user can answer._

- *The sag-router's "wrap, don't intercept" choice (preserves CommandRouter's in-process dispatch behavior; SAG is observation + declaration, not gate-blocking) — does that match how you want every AI action to be audited, or do you want the SAG dispatch to be an actual fail-closed gate (handler doesn't run if SAG can't accept the kind)?*
- *aria-core's 11 kinds in the manifest — too coarse, too fine, or about right? Specifically: `command_invoked + command_completed + command_failed` is 3 events per dispatch. Is that the right granularity, or should it be one `command_dispatched` with `status: 'invoked'|'completed'|'failed'` carrying duration_ms?*
- *The 4D persona schema (emotional / linguistic / relational / temporal) lifted from ARIA-Therapeutic — does it still match how you think about Aria's voice, or has the model drifted enough that persona-studio (later stage) should renegotiate the schema before persona-studio ships a UI?*
- *The "no per-module tsconfig.json" pattern (relying entirely on Hub's tsconfig paths + include) — clean for now, but at some point aria-core might want its own strictness profile (e.g., looser noUnusedLocals for the lifted production code). Worth doing now, or wait until it actually hurts?*
- *Open-ended: anything about the sag-adapter design that you would change before Stage 3 (voice port) starts exercising it under real load?*

### 3. Hedged-insight surfacing

_The single highest-value question per `feedback_observable_checkpoints.md`. Left blank — only the user can answer._

- *What did you almost not say because you weren't sure if it mattered?*

### 4. Plan revisions captured

This cycle did not amend the strategic plan at `~/.claude/plans/polymorphic-finding-hamming.md`. All work landed against the locked scope. Two micro-additions worth recording for the strategic-plan record:

- The **node-studio symlink pattern** (`modules/{name}/node_modules → ../../hub/node_modules`) is the load-bearing convention that lets modules resolve runtime deps without per-module `npm install`. Stage 1 inherited it for aria-core; future modules (rag-graph-pipeline, agentic-studio v2) will need the same. Should be documented in `CLAUDE.md` or the per-module `start-here.md` when those land.
- The **strict-tsconfig adaptation pattern** (parameter-property → field+assignment for `erasableSyntaxOnly`; `enum` → `const … as const` for the same; `_prefix` for `noUnusedParameters` on reserved-for-future-use signatures) emerged repeatedly in commits 3/5/9/10. Worth a one-line note in the strategic plan's "documentation contract" so Stage 3 (voice port) doesn't re-discover these.

### 5. Next-stage gate decision (user fills in)

_Stage 2 = node-studio v2 (atlas-gemini's 17-node library + per-node 3-tier model selector + in-node WebLLM chat). Decision points:_

- *Proceed to Stage 2?* yes / no
- *Any blockers from §2 reflection that need addressing before Stage 2?*
- *Should Stage 2 pull in the atlas-gemini OS-shell patterns (InfiniteDock, Acoustic Spatial Environment, System Opts settings drawer with module toggles) in parallel, or is that strictly Stage 7?*

---

## Cycle summary

| Aspect | Value |
|---|---|
| Commits | 13 (`881f626..340c023`) |
| Files lifted from ARIA-Therapeutic | 47 |
| New files (no source equivalent) | 8 (sag-adapter/* — 7 files + hub/src/lib/aria-core-{client,bootstrap}.ts) |
| Runtime deps added to hub/package.json | 3 (zustand@^5.0.14, zod@^3.24.0, @google/genai@^1.45.0) |
| Strict-tsconfig adjustments | 4 (parameter-property → field assignment ×3; enum → const-as-const ×1; unused-param prefix ×1; unused-import deletion ×2) |
| Bundle size | 436KB → 515KB (+79KB — the actually-imported aria-core deps; tree-shaking still active for unused subsystems) |
| Backend changes | 0 (Stage 1 is purely frontend port; aria-core registers at runtime through existing /api/sag/* endpoints) |
| Verbalogix deployments touched | 0 (per AC-S1-17) |
| Outstanding evidence | AC-S1-13, AC-S1-14, AC-S1-18 — pending user's E1 walk |
