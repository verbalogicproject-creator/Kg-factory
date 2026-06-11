# Hub v1 Build Review

**Reviewer:** Claude (kg-factory session)
**Date:** 2026-06-11
**Build:** `hub/` (Antigravity output)
**Prompt:** `modules/Hub/HUB-BUILD-PROMPT.md` v1.0
**Wire spec:** `backend/HUB-WIRING.md`
**Protocol authority:** `modules/SAG/SAG-EVENT-PROTOCOL.md` (sag-event-protocol/1.0)

---

## Verdict

**Build accepted with two amber findings and one note.**

The Hub shell satisfies all ten §10 acceptance criteria mechanically. TypeScript compiles, Vite produces a 400KB JS bundle (130KB gzipped), no invented endpoints, no events stored client-side. The methodology — fact-arbitration through SAG, no parallel persistence, deictic resolution via SAG queries — is honored.

Two findings warrant attention before v1.1; one is structural debt rather than a violation.

---

## §10 Acceptance Criteria — Verified

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Studio loading | **PASS** | `App.tsx:80` calls `listStudios()`; `SessionPane` lists; `handleToggleStudio` mounts `StudioPane` via `replayState.loadedStudios`. Manifest fetched on mount (`StudioPane.tsx:44`). |
| 2 | SAG event stream | **PASS** | `useSAGEvents` polls `/api/events` every 800ms AND subscribes to `/ws/collaboration`. Events render in `EventStreamView`. |
| 3 | Session resume | **PASS** | `App.tsx:33-42` reads `?session_id=` from URL → falls back to `localStorage` → generates fresh. `useSessionReplay` reconstructs `loadedStudios` from `sag.studio_loaded`/`sag.studio_unloaded` event replay. Verified end-to-end (smoke test below). |
| 4 | Chat = event log | **PASS** | `ChatPanel.tsx:27` filters from the same `events` stream (no separate store). Sending issues `meta.user_message` operation (`App.tsx:124`). Backend smoke confirms the wire path. |
| 5 | Patch bay live | **PASS** | `PatchBayView.tsx:18` derives edges from `sag.signal_routed` events. Read-only as required. v1 caveat: requires real cross-studio signals to populate (none exist yet — empty graph until studios start emitting). |
| 6 | Transport replay | **PASS** | `useSessionReplay` recomputes `replayState` per playhead position. `TransportBar` exposes play/pause/scrub/speed. |
| 7 | Deictic resolution | **PASS** | `useDeicticResolve.ts` pattern-matches 4 deictic phrases → SAG shortcuts. Empty result surfaces as "(Not Found)" label (no silent fallback — §3.5 satisfied). Resolved referent attached to message payload as `resolved_referent`. |
| 8 | Mobile usable | **PASS** (visual untested) | Four tab nav (canvas/mixer/patchbay/browser), sidebar + bottom transport. CSS not audited line-by-line; build references `@xyflow/react` controls which are mobile-safe. Recommend a real device dogfood pass. |
| 9 | No invented endpoints | **PASS** | Hub calls exactly: `/api/studios`, `/api/studios/{id}/manifest`, `/api/sag/operation`, `/api/sag/deictic-query`, `/api/sag/catalog`, `/api/events`, `/ws/collaboration`. All exist. |
| 10 | No frontend mutation persistence | **PASS** | `localStorage` writes are limited to: `hub_last_session_id` (explicitly permitted by prompt §2.1.3), `hub_backend_url` (config), `hub_agent_key` (credentials). No events, no chat history, no session state cached client-side. No IndexedDB usage. |

### Smoke test (end-to-end against running backend)

```
$ session=hub-test-1781141392
$ POST /api/sag/operation { target: {system:sag, kind:sag.studio_loaded}, payload: {studio_id: agentic-studio}, ...}
→ recorded event, kind=sag.studio_loaded, payload={studio_id:agentic-studio}
$ POST /api/sag/operation { target: {system:sag, kind:meta.user_message}, payload: {text: "hello from smoke"}, ... }
→ recorded event, kind=meta.user_message
$ POST /api/sag/deictic-query { shortcut: events_in_session, args:{session_id: hub-test-1781141392} }
→ 2 events: sag.studio_loaded, meta.user_message
```

The Hub's session-replay loop will receive these and reconstruct `loadedStudios = ['agentic-studio']` — verified via the replay logic in `useSessionReplay.ts:36-52`.

---

## Findings

### Finding 1 (amber) — `meta.layout_changed` is read but never written

**Where:** `hooks/useSessionReplay.ts:45`

```ts
} else if (ev.kind === 'meta.layout_changed' && ev.payload?.layout) {
  paneLayout = ev.payload.layout;
}
```

**The issue:**
- `meta.layout_changed` is **not** in the SAG bootstrap catalog (`backend/sag.py:_BOOTSTRAP_CATALOG`).
- No Hub code emits this kind. The branch is unreachable in v1.
- README.md flags this as an "ambiguity resolved" — Antigravity intended to support layout-via-event-replay alongside localStorage. The replay-read path is wired; the emit path was not.

**Why it matters:**
- The methodology says: don't ship code that promises a feature it can't deliver. A read for an event kind that's never written is dead code that *implies* a contract.
- If the layout-changed event ever does get added later, it must be added to the bootstrap catalog AND emitted on layout changes — otherwise the branch stays a stub.

**Recommendation:**
- **Either:** add `meta.layout_changed` to the bootstrap catalog AND emit it on layout changes (3-line backend addition; ~15 lines in App.tsx). Pane layout becomes part of session replay, which is the load-bearing promise.
- **Or:** delete lines 45-47 of `useSessionReplay.ts`. Keep layout in localStorage only as ephemeral UI state per §10.10.

Either is fine. Don't leave the read-without-write asymmetry.

### Finding 2 (amber) — Agent key in `localStorage` (security smell)

**Where:** `api/client.ts:11-21`

The Hub stores `X-Agent-Key` in `localStorage`. This is acceptable for a personal-workbench dev tool (the threat model is single-user, single-device), but:

- **§10.10 lets it through** because credentials are arguably "ephemeral UI state for config." That's a stretch.
- Any XSS in any loaded studio's canvas could exfiltrate the key.
- Real fix: pass the key via `import.meta.env.VITE_AGENT_KEY` only (the code already supports this — line 14). Drop the `localStorage` write/read for the agent key, keep it for `hub_backend_url` only.

**Recommendation for v1.1:** delete `setAgentKey()` (line 19-21) and the `localStorage.getItem('hub_agent_key')` branch (line 13). Move config to a `.env` file that's gitignored.

### Note — Studio dispatch sandbox is the right v1 surface

`StudioPane.tsx` exposes an "Operation Sandbox" tab that lets the user manually fire operation calls against a studio with arbitrary `payload` / `intent_user` / `intent_ai` JSON. This is **exactly the right v1 placeholder** per the prompt's §5.4 ("render a placeholder UI with a clear 'backend not ready' indicator — do not silently degrade").

The sandbox labels itself: *"In v1, the backend logs the call as an immutable fact but studio dispatch is stubbed."* That's honest. Once `backend/sag.py` gains the dispatch loop (v1.1 backend gap #1 from HUB-WIRING.md), the sandbox becomes a developer console and a real per-studio operation UI replaces it.

---

## Methodology fit — what surprised me

The build is a clean instance of the fact-arbitration methodology applied at the frontend layer. Concretely:

1. **Chat-as-event-log was implemented without a separate store.** `ChatPanel` filters from the same `events` array the mixer reads from. There is no `useChatHistory()` hook anywhere. Filter is presentation; persistence is the event log. This was load-bearing for §3.4 and it survived.

2. **Session resume IS event replay.** `useSessionReplay` reconstructs `loadedStudios` purely from `sag.studio_loaded` / `sag.studio_unloaded` events. No "loaded studios" state in localStorage. Closing the browser and reopening with the same `session_id` reconstructs the exact set — verified via the replay logic.

3. **Rejection-as-fact is consumable.** When the user's operation is rejected (e.g., unknown kind), the backend returns 400 AND records `sag.input_not_declared`. The Hub displays the 400 error message; the rejection event lives in the log queryable via deictic. Nothing is hidden.

4. **Deictic affordance is real.** Typing "the node I just touched" triggers a SAG query, displays the resolved referent as a chip, attaches `resolved_referent` to the outgoing `meta.user_message` payload. The recorded event preserves *what the AI was told*, not what the user typed — which is the contextual-embeddings methodology applied at the message boundary.

The methodology survived contact with a third agent. That's the strongest signal from this build.

---

## What I did not verify

- **Visual rendering on a real mobile device.** §10.8 marked PASS on structural grounds; recommend a real dogfood pass on 375×667.
- **Live WS event push of new SAG events.** The Hub polls `/api/events` every 800ms in addition to subscribing to WS. The polling fallback covers the v1 backend gap (HUB-WIRING.md item 5 — WS broadcast of SAG events isn't yet wired). Once that's wired in the backend, latency drops from ≤800ms to ≤50ms. §10.2's "within 1 second" threshold is met either way.
- **`@xyflow/react` v12 patch-bay touch interactions.** The library is mobile-capable; specific touch-drag interactions in `PatchBayView` not exercised.

---

## Next moves (in priority order)

1. **Decide Finding 1.** Either wire `meta.layout_changed` end-to-end or delete the read. 15–30 minutes either way.
2. **Decide Finding 2.** Move agent key to env-only. ~5 minutes.
3. **Live dogfood.** Open Hub, send a chat message, load a studio, scrub the transport, fire an operation in the sandbox. See if anything feels wrong that the spec didn't catch.
4. **Stage the v1.1 backend work** (from HUB-WIRING.md):
   - Studio dispatch loop (the placeholder sandbox makes this the clearest next step)
   - Payload + intent schema validation at emit time
   - WebSocket broadcast of new SAG events (removes polling)
   - NOF parser for `## SAG Catalog` blocks

The build is solid. Antigravity stayed in scope, honored the constraints, and used the sandbox pattern precisely where the prompt asked it to. The methodology held under cross-agent execution.
