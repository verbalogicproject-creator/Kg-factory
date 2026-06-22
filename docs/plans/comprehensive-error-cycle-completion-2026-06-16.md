<!-- last-verified: 2026-06-16 -->
> Parent: [docs/plans/](.) · Sibling: [sag-verification-report-2026-06-16.md](sag-verification-report-2026-06-16.md) · Architecture: [sag-as-diagnostic-substrate.md](../architecture/sag-as-diagnostic-substrate.md)

# Comprehensive Error Cycle — Completion Report (2026-06-16)

```yaml
ai_card:
  id: comprehensive-error-cycle.completion.2026-06-16
  kind: completion-report
  status: shipped
  triggered_by: User asked "we should upgrade to more comprehensive error logging and handling, do you agree? what do you suggest?" after AtlasConsole revealed bare error messages with no stack origin.
  closed_by: 2026-06-16 build session — three rounds of render-loop diagnosis on viewport.ts, fully resolved using only the substrate (no browser DevTools).
  artifacts:
    - backend/sag.py                                  # migration + meta.error_captured + severity normalization
    - backend/main.py                                 # AtlasErrorRequest fields + pass-through
    - hub/src/api/atlas.ts                            # ErrorSeverity type + AtlasErrorRow extensions
    - hub/src/lib/atlas-console.ts                    # noteSagEvent + classifySeverity + component-stack capture
    - hub/src/hooks/useSAGEvents.ts                   # feeds noteSagEvent on every new event
    - hub/src/components/AtlasConsole.tsx             # severity badge + filters + breadcrumbs UI
    - modules/node-studio/src/canvas/viewport.ts      # three-round render-loop closure
```

## Context

After Stage 0/4/5 shipped, the substrate's error console (`POST /api/atlas/errors` → `sag_errors_dedup` → `unresolved_errors` in the snapshot → `AtlasConsole` drawer) was technically complete: errors deduped, sessions scoped, drawer rendered. But once the user started actually dogfooding the Hub, three latent weaknesses became visible:

1. **Bare messages, no stack origin.** A `browser.console_error: Maximum update depth exceeded ×38` row gives you a class of bug but not a *location*. The captured `stack_trace` field was empty for `console.error`-routed messages because React passes the error as a string, not as an `Error` object — and `installAtlasErrorCapture` was only forwarding `err?.stack`.
2. **No severity discrimination.** A React deprecation `Warning:` looked identical to a fatal infinite-render in the drawer. The console grew loud equally for noise and signal.
3. **No chronology context.** "Error at 11:54:27" tells you when it fired but not *what just happened* in the session that led to it. The events table had the answer; the error row didn't link to it.

The user named the principle: **the same protocol that runs the system has to make the system diagnosable from where you actually are.** On Android with no DevTools, the substrate has to surface enough that you can fix bugs by reading rows out of SQLite.

## What shipped

### Tier-1 — capture-side upgrades (commit `b580d35`)

| Component | Change | Rationale |
|---|---|---|
| `atlas-console.ts:classifySeverity()` | Regex on message prefix: `^Warning:` → `'warn'`; `Maximum update depth\|Rendered (more\|fewer) hooks\|Internal React error` → `'fatal'`; default `'error'` | Three-tier triage at capture time. Defers human judgment from drawer-scan to filter-pill toggle. |
| `atlas-console.ts:looksLikeComponentStack()` | Detects React-19's separate-arg component stack via regex `\n\s+at [A-Z][\w$]*` | React 19 passes its component stack as `args[1]` of `console.error`, not concatenated. Without detection it would be swallowed. |
| `atlas-console.ts` — `console.error` wrapper | `new Error('(captured)').stack` when no `Error` arg was passed; append component stack with `\n--- React component stack ---` separator | Stack origin now survives even for React's bare-string warnings. This is what unlocked Round-1 of the render-loop fix below. |
| `atlas-console.ts` — breadcrumb ring buffer | Module-level `_eventRing: number[]` capped at 10; `noteSagEvent(sequence)` exported; snapshotted into each POST as `recent_event_sequences` | Each error row now answers "what happened just before". Useful when the failure is a consequence of a sequence, not a single bad input. |
| `useSAGEvents.ts` | Calls `noteSagEvent(ev.sequence)` for every new event the hook observes | Single feeder. Any future event source can also feed the ring; the breadcrumb is decoupled from the source. |
| `backend/sag.py:record_error()` | Two-phase write: dedup row commits + connection closes; THEN `sag.record_event('meta.error_captured', ...)` fires | First occurrence of any new error now also lands as a `meta.error_captured` event in the timeline. The events table becomes a chronological index of errors. SQLite's per-file write serialization forced the two-phase split (single connection → "database is locked"). |
| `backend/sag.py` migration | `ALTER TABLE sag_errors_dedup ADD COLUMN severity TEXT`; `ADD COLUMN recent_event_sequences TEXT` | Backwards-compatible — pre-migration rows show `severity=NULL` (rendered as `error` by default). |

### Tier-2 — drawer-side upgrades (commit `55c827e`)

| Component | Change | Rationale |
|---|---|---|
| `AtlasConsole.tsx:SEVERITY_VISUAL` | Maps `warn → amber #f59e0b`, `error → red #ef4444`, `fatal → magenta #d946ef`; each with bg/border/text shade | Colour is the fastest filter. Three distinguishable hues so the drawer-scan doesn't require reading. |
| `AtlasConsole.tsx` toggle button | Background = dominant severity in the unresolved set; chips show `FATAL · N · ERROR · N · WARN · N` | Pre-click signal: the closed drawer button already says "you have 1 fatal, 4 errors, 7 warnings." |
| Filter row in drawer header | Three pills (FATAL/ERROR/WARN) + CLEAR; clicking filters the list | Lets you scope the drawer to a class of severity without resolving anything. |
| Row rendering | Inline severity badge; 3px left-border accent in severity colour | Each row carries its severity glance-cost-free. |
| Breadcrumb display | `BREADCRUMBS 401 → 402 → 403` shown above the stack pre-block when present | Direct surface of `recent_event_sequences` — the chronology now visible at the row, not just queryable from the DB. |
| Stack pre-block | `whiteSpace: pre-wrap` | Long stacks wrap. Required after the React-component-stack append made traces 2–3× longer. |

### Tier-3 — the three-round render-loop closure (commits `74b910f` + uncommitted on `viewport.ts`)

The Tier-1+2 upgrades immediately paid for themselves: the captured stack and the breadcrumbs were what diagnosed the existing render loop, and then two further latent rounds the first fix exposed.

| Round | Stored evidence | Hypothesis | Fix in `viewport.ts` |
|---|---|---|---|
| **1** | `sag_errors_dedup` row id=4 — stack pointed at `setSelection` → `use-node-studio-bindings.ts:74` → `Canvas.tsx:21` → React Flow internals | `useCanvasState` returned a fresh object literal each render → `canvas` identity churned → bindings cascade → React Flow re-fired | Wrap return in `useMemo` keyed on the three state values |
| **2** | Row id=13 fired ×5 after the round-1 fix — stack still pointed at `setSelection` | `setSelection(ids)` called `setSelectedNodeIds(ids)` unconditionally. Even when content was the same `[]`, the fresh array reference made `useState` treat it as a change → state ref churned → `canvas` memo regenerated anyway | Functional-reducer with content-equality guard: `setSelectedNodeIds((current) => same ? current : ids)` |
| **3** | Row id=14 fired ×1 after the round-2 fix — same stack | Even when the reducer returns `current` (no re-render), React 19 tallies the *dispatch* against its "Maximum update depth" detector. React Flow's onSelectionChange fires 50+ times during mount in strict mode → 50+ dispatches → warning fires once | Add `useRef` mirror of `selectedNodeIds` and short-circuit *before* calling `setSelectedNodeIds` — zero dispatch when content matches |

Three rounds of the same family of bug, each fix only exposing the next layer. The substrate held: every round was diagnosed from the row's stored stack without opening a browser DevTools instance.

## What this unlocked

1. **Diagnosis-from-database is now real.** A bug is now a `sag_errors_dedup` row with severity + message + stack + breadcrumbs. The breadcrumbs link to the events table, which carries the user's intent. A future agent reading the DB can reconstruct most of what a human DevTools session would tell them.
2. **The drawer is now triageable at a glance.** The closed-drawer button is a status indicator; the open drawer is a triage list. Filter pills mean you can hide noise (warns) when you're chasing fatals.
3. **`meta.error_captured` events make the timeline complete.** Errors are no longer a side log — they're a kind of event, with sequence numbers that interleave with everything else. The chat panel's event stream now shows errors inline with user messages and studio activity.
4. **The protocol's dual-purpose nature is now explicit.** Severity normalization at the backend (`_VALID_SEVERITIES`) plus classification at capture (`classifySeverity`) means every layer enforces the same vocabulary. This is the same shape as kind catalogs / mutation gates — declared at the protocol, enforced at the boundary, displayed at the surface.

## What's still open

- **Per-error resolution UX.** Currently you mark resolved by `POST /api/atlas/errors/{id}/resolve` (the endpoint exists; no in-drawer button yet). Worth a small UI follow-up.
- **Component-stack mapping back to source.** React 19's `\n    at NodeStudio` is symbolic; mapping to file paths needs the Vite source map. Out of scope for this cycle but plausible.
- **Severity reclassification of legacy rows.** Migration only added the column; old rows still show `severity=NULL → 'error'` in the UI. Acceptable — don't retroactively guess; new rows are correctly typed.
- **Atlas Console drawer doesn't yet group by `error_type`.** A render-loop row and a 404 row sit at the same level. For a future cycle.

## See also

- [docs/architecture/sag-as-diagnostic-substrate.md](../architecture/sag-as-diagnostic-substrate.md) — the architectural lens; updated with Loop 4 (the three-round closure).
- [docs/plans/sag-verification-report-2026-06-16.md](sag-verification-report-2026-06-16.md) — earlier same-day verification; introduced the `/api/events` vs `/api/atlas/snapshot.recent_events` distinction that this cycle reuses.
- Commit `b580d35` — capture-side upgrade (severity + breadcrumbs + meta.error_captured).
- Commit `55c827e` — drawer-side upgrade (severity badge + filters + breadcrumb display).
- Commit `74b910f` — round-1 fix (`useMemo`).
- Uncommitted on `viewport.ts` — rounds 2 + 3 (reducer guard + ref short-circuit). Worth folding into one follow-up commit.
