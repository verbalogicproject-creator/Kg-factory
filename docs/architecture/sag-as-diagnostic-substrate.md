<!-- last-verified: 2026-06-16 (revision 2 — adds Loop 4 + lifts "no stack traces" limit) -->
> Parent: [docs/architecture/README.md](README.md)

# SAG as a Diagnostic Substrate

```yaml
ai_card:
  id: sag-as-diagnostic-substrate.v2
  kind: architectural-pattern-doc
  status: live
  revision_history:
    - v1 (2026-06-16 06:53): observation captured after Loops 1-3 resolved via substrate.
    - v2 (2026-06-16 12:xx): adds Loop 4 (three-round render-loop closure using captured stacks); lifts the "no React stack traces" limit; cross-references the comprehensive-error-cycle completion report.
  related:
    - docs/plans/sag-verification-report-2026-06-16.md
    - docs/plans/comprehensive-error-cycle-completion-2026-06-16.md
    - scripts/sag-verify.py
    - hub/src/components/AtlasConsole.tsx
    - hub/src/lib/atlas-console.ts
    - backend/sag.py
  observation_origin: 2026-06-16 build session — user named the pattern after watching three live debug loops resolve entirely through the substrate. Revision 2 adds the follow-up cycle where the substrate's own gaps were named and closed.
```

## Thesis

SAG is not just an event log. **The same protocol that makes the system observable to itself makes it diagnosable from outside it.** Every architectural commitment SAG makes — declared kinds, mutation gates, session-scoped events, the Atlas snapshot, the studio_state push, the deduped error log — is also a diagnostic primitive. The protocol that runs the system is the protocol that explains what the system is doing when it breaks.

This document captures what that means concretely, with examples from the 2026-06-16 build session where the pattern surfaced loudly.

---

## The three diagnostic primitives

SAG gives you three surfaces that, together, cover most of the debug-the-running-system space without requiring a debugger, a stack trace, or even shell access:

| Primitive | What it answers | Endpoint / table |
|---|---|---|
| **Session-scoped event replay** | "What did the user / studios just *do*?" | `GET /api/atlas/snapshot.recent_events` (NOT `/api/events` — see [§2.2 of the verification report](../plans/sag-verification-report-2026-06-16.md)) |
| **Atlas snapshot (state + stats)** | "What's the system look like *right now* in this session?" | `GET /api/atlas/snapshot` — returns `{studios, recent_events, unresolved_errors, stats}` |
| **Deduped error console** | "What's failing, how often, in what component?" | `sag_errors_dedup` table + `unresolved_errors` field in the snapshot. Posted to via `POST /api/atlas/errors` from the Hub's global console-error capture. |

Plus one external entry point:

| Primitive | What it answers |
|---|---|
| `scripts/sag-verify.py` | "Are all the wires connected the way the source says they are?" |

That's the whole substrate. The Hub renders all three (`EventStreamView`, `SessionPane`, `AtlasConsole`) plus the catalog browser. A separate tool, a verification script, replays the same registration + dispatch + replay flow against the backend without needing the Hub.

---

## Three live diagnostic loops (2026-06-16 session)

The patterns surfaced because three different bugs were diagnosed end-to-end through the substrate, without resorting to anything else, in the same hour.

### Loop 1 — CORS preflight broken

**Symptom (browser surface):** `"Backend connection error: Failed to fetch. Please verify the server is running and your VITE_AGENT_KEY is configured in the .env file."`

**What the user could have inferred from the error alone:** very little — the message names two unrelated suspects (server, env). Both were fine.

**What the substrate showed:**
- Backend log: `OPTIONS /api/atlas/snapshot HTTP/1.1" 400 Bad Request` repeated. Preflight is failing, not the actual request.
- Inspecting `CORS_ORIGINS`: literal allowlist hardcoded to `localhost:5173 + 3000`. Vite had drifted to `5174` because `5173` was held.
- Cross-check: `OPTIONS` with `Origin: http://localhost:5174` → 400; `Origin: http://localhost:5173` → 200. Same backend, two different verdicts purely on origin string.

**Fix:** extend `allow_origin_regex` to cover `http://(localhost|127.0.0.1):any-port` (commit `c09fd73`). The literal allowlist still wins for known origins; the regex is the safety net for dev-port drift.

**What the substrate did:** translated a vague browser-side error into a specific backend log signature that identified the failing layer (CORS, not auth, not network), the failing input (origin string), and the fix surface (one regex).

### Loop 2 — Stage 5 studio shows "404 Not Found" inline

**Symptom (Hub surface):** Open agentic-studio. WorkflowPicker renders. Error text rendered into the picker: `Error: GET /api/agentic/workflows → 404: Not Found`.

**What the substrate showed:**
- `meta.user_message` event sequence 304: `{"text": "Left you some pics at ~/kg-factory/ignore/screenshots", "resolved_referent": null}` — the user had captured the symptom into a durable artifact tagged to the session.
- Screenshots referenced from that message showed the same error, with the picker rendered, the agentic studio mounted (so it's not a load-bearing miss), and Atlas Console reporting 2 distinct errors.
- Atlas Console (`unresolved_errors` query): one error was `browser.console_error: Maximum update depth exceeded` (11 occurrences) — the unrelated render-loop bug. The 404 wasn't even in the error console because it was rendered inline by the picker, not thrown.
- Source: `modules/agentic-studio/src/api/agentic.ts` used `window.location.origin` as the base URL. Vite was on `5174`; the request went to `localhost:5174/api/agentic/workflows`; vite's dev server returns 404 because it doesn't proxy `/api/*`.

**Fix:** mirror `hub/src/api/client.ts` resolution surfaces (localStorage + `import.meta.env.VITE_AGENT_KEY`) in both Stage 4 and Stage 5 API clients (commit `a1e1e52`).

**What the substrate did:** the `meta.user_message` event — Stage 0's "chat-as-event-log" — gave Claude a durable pointer to the screenshots **without the user having to retype anything**. The Hub's `ChatPanel` posts user input as a SAG event, which a different reader (Claude reading the database) can pick up. The chat surface IS the diagnostic transcript.

### Loop 3 — React "Maximum update depth exceeded"

**Symptom (Atlas Console surface):** `browser.console_error` with the React infinite-render message, `occurrences: 11`, `studio_id: ''` (empty — captured by the global console-error hook, not by any single studio).

**What the substrate showed:**
- The Hub's `installAtlasErrorCapture` wraps `console.error` so every React dev warning becomes a `POST /api/atlas/errors` and a row in `sag_errors_dedup`. No re-throw, no UI noise — but the count grows visibly in the Atlas Console badge.
- Dedup means 11 invocations collapse to one row with `occurrences: 11`. The signal stays loud; the noise stays quiet.
- `studio_id` is empty because the error didn't fire inside one of the studio's `sag-router` try/catch wrappers. That's diagnostic in itself: render loops aren't in command-dispatch paths.

**Resolved in Loop 4 below.** At the time this doc was first written, the `stack_trace` field was empty for `console.error`-routed warnings because React passes the message as a bare string, not as an `Error`. The follow-up cycle closes that gap.

### Loop 4 — three-round render-loop closure (the substrate's gap was the diagnostic)

**Symptom (Atlas Console surface):** the Loop 3 row kept ticking. With bare messages and empty stacks, "where" was unanswerable.

**The cycle this kicked off:** the user asked for "more comprehensive error logging and handling." The substrate's *own* gap had become visible, and the fix was to make the substrate carry enough that diagnosis could happen *from inside it*, on Android, with no DevTools.

**What was added (see [comprehensive-error-cycle-completion-2026-06-16.md](../plans/comprehensive-error-cycle-completion-2026-06-16.md) for the full table):**

1. **Captured stack** — `new Error('(captured)').stack` inside the `console.error` wrapper so even bare-string React warnings get a JS stack pointing at the call site.
2. **React component stack** — `args[1]` of `console.error` detected via regex and appended with `--- React component stack ---` separator.
3. **Severity classification** at capture — `warn` / `error` / `fatal` by regex on the message prefix.
4. **Breadcrumb ring buffer** — last 10 SAG event sequences attached to every error row.
5. **`meta.error_captured` events** — first occurrence of any error fires as a SAG event so the timeline interleaves errors with user actions.
6. **Drawer severity badges + filter pills + breadcrumb display in AtlasConsole.**

**Once that landed, the render-loop bug yielded in three rounds, each fix exposing the next layer:**

| Round | Read from row | Fix |
|---|---|---|
| 1 | `sag_errors_dedup` id=4 — stack pointed at `setSelection` → `Canvas.tsx` → React Flow. Fresh object literal returned from `useCanvasState` was cascading identity churn through bindings. | Wrap `useCanvasState` return in `useMemo` (commit `74b910f`). |
| 2 | id=13 fired ×5 post-fix — same stack. `setSelection(ids)` always passed a fresh array to `setSelectedNodeIds`, so even content-identical `[]` triggered a state ref churn. | Functional-reducer guard: `setSelectedNodeIds((current) => same ? current : ids)`. |
| 3 | id=14 fired ×1 post-fix-2 — same stack. Even when the reducer returns `current` (no re-render), React 19 still tallies the *dispatch* against its "Maximum update depth" detector. | `useRef` mirror of `selectedNodeIds` so `setSelection` short-circuits *before* calling `setSelectedNodeIds`. Zero dispatch when content matches. |

**What the substrate did:** it carried enough that each round was diagnosed from the stored row alone. No DevTools, no source-map round-trip, no live debugger. The substrate had a gap (no React stacks); naming the gap, fixing it, then using the fix to fix three rounds of a real bug — that whole loop is the substrate exercising itself.

---

## What this enables

### 1. The chat panel is the bug tracker

Type "Left you some pics at ~/path/file.png" into the Hub's chat. That's `meta.user_message`, sequence N, durable in `collaboration_events` keyed to your session. A different tool — Claude reading via SQL, a script grepping by kind, a future agent receiving a webhook — can pick it up by session_id. **No separate issue tracker, no GitHub issue, no Notion page.** The session IS the issue.

### 2. The Atlas Console is the error inbox

Every browser `console.error` becomes a deduped row scoped to the session. Same console capture works for thrown exceptions from studio dispatch (which add `studio_id` + `stack_trace`). The console grows when something's wrong, shrinks when you mark errors resolved. There's no separate Sentry / Rollbar / log aggregator wiring required for first-day diagnostics.

### 3. The verification script is the external probe

`scripts/sag-verify.py` registers + dispatches + replays + snapshots **using only stdlib and the same HTTP surface the Hub uses**. It catches:
- Manifest drift (new kind not in catalog yet)
- Auth gate regression (key file missing or stale)
- Dispatch validation regression (unregistered studios still accepted)
- Snapshot shape change (key rename, missing field)
- Endpoint addition / removal (404 where the script expected 200)
- CORS regression — implicitly, by requiring HTTP transport (script ran fine from CLI; browser preflight failure didn't surface in the script, which is why we still needed the loop 1 backend log read)

Running `scripts/sag-verify.py` takes 3 seconds. Catches the same class of bugs a 30-minute manual walk would.

### 4. The events table is the time machine

Every state-changing action is an event with a sequence number and a session_id. To reconstruct "what did the user do between 06:37 and 06:42?" — `SELECT sequence, event_type, payload FROM collaboration_events WHERE session_id=? AND timestamp BETWEEN ?` returns the whole interaction. No video, no screen-recording, no telemetry pipeline. The user added a node? You see `node_studio.node_added`. They sent a message? `meta.user_message`. They opened the agentic studio? `agentic_studio.studio_ready`.

---

## Why this falls out of the protocol, not on top of it

None of these primitives are diagnostic *features*. They're consequences of choices made for other reasons:

| Choice (made for) | Falls out as (diagnostic) |
|---|---|
| Declared mutation gates (so AI actions can't bypass review) | Every action is recorded as an event with intent |
| Session-scoped state push (so the Hub can render the current canvas without replaying everything) | `snapshot.studios` shows what each studio thinks it's looking at |
| Deduped error log (so a runaway render loop doesn't flood the table) | Atlas Console badge gives a stable count of distinct error types |
| Auth gate (so only registered agents can write) | The agent key file is also the dev tool's authorization — same key for verification scripts |
| `chat-as-event-log` (so user input is replayable like everything else) | The chat is the bug tracker |
| Stable kind catalog (so the validator can reject unknown kinds) | Every studio's kind list is independently re-verifiable from source |

The diagnostic substrate isn't a feature you can decide whether to ship. It's already in the box, because each load-bearing decision in the SAG protocol is dual-purpose by construction.

---

## How to extend it

Three patterns that any new module should follow to *stay* inside the substrate:

### Pattern 1 — every new endpoint takes a session_id

New surfaces should accept a `session_id` query parameter and persist any state changes as events tagged to that session. Reads should expose a session-scoped view alongside any global view. This is why `/api/atlas/snapshot.recent_events` is session-scoped and `/api/events` is global — both shapes are useful; the session-scoped one is the diagnostic-default.

### Pattern 2 — new modules go through hub/src/api/client.ts

`apiRequest` in `hub/src/api/client.ts` handles base URL, agent key, error parsing. Any module that goes around it (as Stage 4 + Stage 5's API clients did initially with `window.location.origin`) reinvents auth and forgets dev-port drift. The fix in commit `a1e1e52` aligned both with the established surface.

### Pattern 3 — new error sources go through POST /api/atlas/errors

Don't introduce a new error log. The dedup logic, the session scoping, the resolution workflow are all already there. A new module's error capture should call `recordError` (which is what `installAtlasErrorCapture` already wraps for `console.error`). If you can't reach `recordError` from where the error happens, that's a wiring bug worth fixing — not a justification for a parallel log.

---

## Limits of the substrate (what it doesn't do)

Worth documenting so future-you doesn't try to make SAG do something the right shape is elsewhere for:

- **It doesn't replace a real APM.** No request waterfalls, no flamegraphs, no per-trace propagation. `trace_id` is on events but it's a UUID, not an OpenTelemetry trace context.
- **It doesn't replace a code-side test suite.** SAG verifies wires are connected; pytest verifies the code along those wires does what it should.
- **It doesn't help debug pre-session bugs.** Anything that breaks before `installAtlasErrorCapture` runs (e.g. a syntax error in `App.tsx` that prevents React from mounting) lives in the browser DevTools console only.
- ~~**It doesn't surface React stack traces (yet).**~~ **Resolved 2026-06-16 (Loop 4).** `installAtlasErrorCapture` now synthesizes a JS stack via `new Error('(captured)').stack` for bare-string messages and appends React-19's separate-arg component stack when present.

---

## See also

- [docs/plans/sag-verification-report-2026-06-16.md](../plans/sag-verification-report-2026-06-16.md) — first formal verification run; recorded the substrate quirks (auth gate, `/api/events` not being session-scoped, registration ≠ presence) that this doc reuses.
- [`scripts/sag-verify.py`](../../scripts/sag-verify.py) — the external probe.
- [`hub/src/components/AtlasConsole.tsx`](../../hub/src/components/AtlasConsole.tsx) — the in-Hub error inbox surface.
- [`hub/src/lib/atlas-console.ts`](../../hub/src/lib/atlas-console.ts) — the `console.error` → `POST /api/atlas/errors` capture hook.
- [`backend/sag.py`](../../backend/sag.py) — the protocol implementation.
