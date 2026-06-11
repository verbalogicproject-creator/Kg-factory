# Hub UX Polish Prompt (v1.0 → v1.1)

**Document:** `modules/Hub/HUB-UX-POLISH-PROMPT.md`
**Version:** `hub-ux-polish-prompt/1.0`
**Status:** Draft — for Antigravity follow-up session on the existing `hub/` build
**Date:** 2026-06-11

---

## 0. Frame

You previously built `hub/` against `modules/Hub/HUB-BUILD-PROMPT.md` v1.0. The build is structurally sound — the v1.0 review at `hub/REVIEW.md` confirmed all 10 §10 acceptance criteria pass. The architecture is correct.

**This prompt is a UX polish pass on the same `hub/` codebase, NOT a rebuild.**

Working directory: `hub/`. Same scope rules as before (no writes outside this directory).

The methodology is unchanged: SAG is the only mutation surface, chat = event log, no separate persistence for events or session state, deictic via SAG. Every constraint from HUB-BUILD-PROMPT.md §3 still binds. This prompt adds *usability* requirements without relaxing any architectural constraint.

If a UX choice you'd make would violate a §3 constraint from the v1.0 prompt, do not make it. The constraint wins.

---

## 1. What the dogfood pass surfaced

The build was tested on a real Android phone (375×667-ish portrait) connected to a live backend. Four user-facing problems:

1. **Mobile layout is technically responsive but practically unusable.** The CSS has a `@media (max-width: 768px)` block that stacks the sidebar below the main pane, but the stacked sidebar at 300px tall on mobile is a wall of nine studios with no triage. The chat input is buried at the bottom of the sidebar. On first touch, the user does not know what to do.
2. **No first-run guidance.** Empty Rack Canvas shows "No active studio canvases loaded in this session." That sentence is correct but inert. The user needs to be *pointed at* the next action.
3. **Empty-state CTAs are passive prose.** Empty Mixer says "No events match the active filters." Empty Patch Bay says "No studios loaded. Load studios in the Session Pane to see wiring." These tell the user *what* but not *how to act*.
4. **Discoverability of the operation sandbox is poor.** Once a studio is loaded, the Sandbox tab is the only place where the user can produce events. The user has to find it via two taps inside the StudioPane — not obvious from the main view.

Additionally, two structural debt items the v1.0 review flagged that should be cleaned up in this pass:

5. **`meta.layout_changed` is read but never written.** `hooks/useSessionReplay.ts:45` consumes this event kind for layout replay but no Hub code emits it AND it is not in the SAG bootstrap catalog. Either wire it end-to-end (catalog entry + emit on layout change + replay) or delete the read. Don't leave the asymmetry.
6. **Agent key in `localStorage`.** `src/api/client.ts:11-21` stores `X-Agent-Key` in `localStorage` AND falls back to `import.meta.env.VITE_AGENT_KEY`. For this session of the polish pass, delete the `localStorage` path. Keep only the env fallback. The agent key is a credential and should not be web-accessible.

---

## 2. v1.1 polish scope

### 2.1 Mobile layout — drawer-based, not stacked

Replace the stacked-sidebar mobile pattern with a **bottom-sheet drawer** for the session pane, AND a **persistent bottom bar with the chat input**.

Specifically on viewports `≤ 768px`:

- The **main content pane** fills the available height between header and transport bar. It is the only thing visible by default.
- The **session pane** is hidden by default. A floating action button (FAB) at the bottom-right opens it as a slide-up sheet covering ~75% of viewport height. Tap-outside or a close button dismisses.
- The **chat panel** is moved out of the sidebar and pinned to the bottom of the viewport above the transport bar. The chat input + last-message-preview is always visible (40-56px tall row). Tapping it expands the chat into a full-height overlay. This is the *primary mobile interaction surface* — chat is how the user does most things on mobile.
- The **event mixer, patch bay, event browser** stay reachable via the existing tab nav. Tab nav SHOULD be sticky to the top under the header.

On viewports `> 768px`, the existing layout (sidebar right, chat in sidebar) MAY remain as-is. Polish desktop only if needed; mobile is the priority.

### 2.2 First-run guidance

When the current session has zero events (verified via the SAG event stream count being 0), show a **first-run hint** on the Rack Canvas pane:

- A centered card with a heading: "Let's get started."
- Three concrete next actions, each with an icon and tap target:
  1. "Load a studio" — taps open the session pane / drawer with the studio list scrolled to the first loadable studio.
  2. "Send a chat message" — taps focus the chat input.
  3. "Inspect the event catalog" — taps switch to the Event Browser tab.
- Below the three actions, one sentence: *"Everything you do is recorded as a SAG event. Try one to see it appear in the Event Mixer."*

This hint disappears the moment `events.length > 0`. It does NOT come back, even if the user clears events — the dismissal is a fact about session age, not a preference.

### 2.3 Empty state CTAs

For every empty pane (Rack Canvas with no loaded studios, Mixer with no events, Patch Bay with no studios, Event Browser when no kind is selected), the empty state MUST include:

- A small icon (existing pattern is fine).
- One short sentence describing what's missing.
- A **button** that performs the most likely next action. Examples:
  - Empty Rack Canvas → "Load a Studio" button → opens session pane / drawer.
  - Empty Mixer → "Send a Test Event" button → opens chat input pre-filled with "hello".
  - Empty Patch Bay → "Load Studios First" button → opens session pane / drawer.
  - Event Browser with no kind selected → no button needed; the existing prompt is fine.

The button is the primary affordance. The prose is supporting.

### 2.4 Studio Pane surfaces the Sandbox more clearly

When a studio loads, the Studio Pane currently defaults to the "Manifest Source" tab. For v1.1, default to the "Operation Sandbox" tab for studios whose `manifest_status` is `"informal"` or `"missing"` (i.e., studios that do not yet have a real NOF manifest). Rationale: the manifest is empty or scant, so the sandbox is the only useful surface. For studios with `manifest_status: "found"` (real NOF manifest), the existing Manifest tab default stays.

Additionally, add a small hint banner above the Sandbox form on first open per studio: *"v1: studio dispatch is stubbed. Operation calls are recorded as facts; the studio will execute when v1.1 backend lands."* This is the same prose currently inside the form; lift it to a prominent banner so the user sees it without reading the form labels.

### 2.5 Clean up the v1.0 review debts

- **Delete** the `meta.layout_changed` branch from `hooks/useSessionReplay.ts` (lines that match `ev.kind === 'meta.layout_changed'`). Layout stays ephemeral UI state for v1.1. If layout-as-event-replay becomes a real feature later, add it intentionally with catalog + emit + replay in one change.
- **Delete** the `localStorage` path for the agent key in `src/api/client.ts`. Keep `setBaseUrl` / `getBaseUrl` for the backend URL (config). Keep `getAgentKey` but make it only read from `import.meta.env.VITE_AGENT_KEY`. Delete `setAgentKey` entirely. Update the Settings modal to remove the agent key input; replace it with a one-line note: *"Agent key is set via `VITE_AGENT_KEY` in a `.env` file. Restart vite after editing."*

---

## 3. Visual / interaction polish (suggestions, not mandates)

These are observations from the dogfood pass. Apply if they serve the goal; skip if you have a stronger pattern.

- **Studio power buttons in the session pane are too subtle.** Currently the power icon is a single faint outlined circle next to each studio name. On a list of nine studios, the eye doesn't find it. Make the power button a colored chip (subtle indigo when off, green when on), or add a "Load" / "Unload" word next to the icon for the first-touch user.
- **The `LIVE` indicator + transport scrub bar at the bottom looks like one strip.** Visually separate them: live indicator + speed selector on the right, scrub bar takes the full width above them with the playhead position labeled (e.g., "Event 5 of 12 — 04:38:12").
- **The chat empty-state prompt "Session started. Ask a question or touch a node to begin."** is good prose but invisible against the empty background. Add the bot icon and a soft accent border.

---

## 4. What NOT to change

These were validated in v1.0 and MUST stay:

- The full SAG event canonical shape (§2) is the wire contract. Don't add fields. Don't omit fields.
- Chat = event log filtered by `session_id` (§3.4). No separate chat persistence layer. The polish moves the *chat input* on mobile; it does not change the *chat data source*.
- Session resume = event replay (§10.3). The drawer pattern changes *where* the studio list appears; it does not change *how* loaded studios are reconstructed.
- Deictic resolution = SAG query (§3.5). Don't add local heuristics; if the SAG query returns empty, surface the failure.
- No `/api/` endpoint that's not in `backend/HUB-WIRING.md` or the OpenAPI export.
- No `localStorage` writes for events, chat, or session-state-derivable fields. Only ephemeral UI state: which pane is open, which filter is active, which session ID was last opened.
- The Operation Sandbox in StudioPane stays. It's the right v1 placeholder for the backend dispatch gap.

---

## 5. Acceptance criteria for this polish pass

The polish is accepted if and only if every criterion below holds. Verified mechanically wherever possible.

1. **Mobile sidebar = drawer.** On a 375×667 viewport, the session pane is hidden by default. A FAB opens it as a sheet. Verified: load the dev server, open in mobile emulator at 375×667, sidebar pane is not visible by default.
2. **Mobile chat = pinned bottom bar.** On the same viewport, the chat input is visible above the transport bar at all times, regardless of which top-tab (Rack/Mixer/PatchBay/Browser) is active.
3. **First-run hint appears on empty session.** Load the Hub with a fresh `session_id` (no events). The Rack Canvas shows the three-action card. Send any operation. The card disappears and does not return.
4. **Empty Mixer button works.** With zero events in session, the Mixer pane shows "Send a Test Event" button. Tap it. Chat input pre-fills "hello". Submit. The event appears.
5. **Studio Pane default tab.** Load a studio with `manifest_status: "informal"` (e.g., `agentic-studio`). The Sandbox tab is the default. Load a studio with `manifest_status: "found"` (none exist yet; this branch is verified by code review only).
6. **`meta.layout_changed` deleted.** `grep -r 'meta.layout_changed' hub/src/` returns no matches.
7. **Agent key not in localStorage.** `grep -rn 'localStorage.*agent' hub/src/` returns no matches. `grep -rn 'setAgentKey' hub/src/` returns no matches. The Settings modal does not include an agent key input.
8. **Build clean.** `cd hub && npm run build` exits 0 with no errors.
9. **All v1.0 §10 criteria still pass.** Re-verify against `modules/Hub/HUB-BUILD-PROMPT.md` §10 — no regressions.

---

## 6. Build notes update

Update `hub/README.md` with a new section: `## v1.1 UX Polish Notes`. Same structure as the v1.0 build notes — sources read, ambiguities resolved, limitations, acceptance criteria status. Append, do not overwrite the v1.0 section.

---

## CHANGELOG

- **1.0** (2026-06-11) — Initial polish prompt. Focuses on mobile drawer pattern, first-run guidance, empty-state CTAs, default-tab heuristic for stub-studios, and cleanup of two v1.0 review debts (`meta.layout_changed` dead branch, agent key in localStorage).
