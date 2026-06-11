# Hub Build Prompt

**Document:** `modules/Hub/HUB-BUILD-PROMPT.md`
**Version:** `hub-build-prompt/1.0`
**Status:** Draft
**Date:** 2026-06-10
**Target agent:** Gemini in AI Studio (or any greenfield frontend code generator capable of one-shot React+TypeScript builds)

---

## 0. How to read this document

This document is a **build prompt**, not documentation. You are reading it because you have been asked to generate the Hub frontend for the kg-factory studio-of-studios architecture.

The methodology behind kg-factory holds that **interpretations drift; only recorded facts are arbitrable.** That principle applies to your build, too:

- Everything in §2 is **declared scope** — what you are building and what you are not.
- Everything in §3 is **declared constraint** — MUST and MUST NOT clauses (RFC 2119 semantics).
- Every external reference (the SAG spec, the OpenAPI export, NOF spec) is a **fact-of-record**. When this document and a referenced spec disagree, the referenced spec wins; report the conflict in your build notes.
- When this prompt is ambiguous, do **not** invent. Stop, name the ambiguity, and ask. The methodology forbids interpretation under uncertainty.

If you complete the build, the artifact you produced is judged against §10 (Acceptance Criteria). Nothing else.

---

## 0.5 Working Directory Scope

You **MUST** confine all file writes to a single build directory passed to you at session start (default: `hub/` at the repo root, or whichever directory the invoker specifies).

You **MUST NOT** modify any file outside that directory. Specifically:

- Do not edit `backend/` — backend changes are owned by a separate agent.
- Do not edit `frontend/knowledge-graph-factory/` — the legacy frontend stays as it is.
- Do not edit `modules/` outside `modules/Hub/build/` (if that is your build dir) — studio specs are read-only from your perspective.
- Do not edit `CLAUDE.md`, `.env*`, or any root-level config.

You **MAY** read any file in the repository for reference. Read-only access to the full tree is expected and useful.

If you believe a change outside your build directory is necessary, **stop** and report it in build notes (§11). Do not make the change.

This scope is the patch-bay discipline: each agent writes only into its own pane; the filesystem is the routing matrix; divergence between agents is observable rather than silent.

---

## 1. What the Hub IS

The Hub is the **host application** for the kg-factory studio-of-studios architecture. The operational model is:

> **The Hub is a DAW. Each studio is a VST plugin. SAG is the patch bay.**

This is **not analogy**. It is the operational model. Every property of a VST plugin maps to a property of a studio:

| VST plugin property | Studio counterpart |
|---|---|
| Typed inputs (audio, MIDI, parameters) | Studio inputs (typed signals per NOF spec §4 / SAG spec §4) |
| Typed outputs | Studio outputs |
| Loaded/unloaded into a host | Studio registration handshake (SAG spec §8.4) |
| Host displays plugin's UI | Hub renders each studio's canvas in its own pane |
| Parameterized via the host | Studio inputs called by the Hub or by other studios via SAG (SAG spec §5) |
| Composes with other plugins in chains | Studio output node → studio input node, routed through SAG |
| Stable interface contracts | The NOF format + SAG event protocol are the contract |

Concretely, the Hub:

1. **Hosts loaded studios.** It discovers studios under `modules/*/`, reads their NOF declarations, and renders their canvases in panes the user can arrange.
2. **Owns the cross-studio observability surface.** Every event that crosses any studio's boundary lands in the SAG event log. The Hub renders that log as a transport bar, a mixer-style event stream, and a patch-bay routing view.
3. **Is the single entry point for user interaction.** All user actions enter through the Hub; the Hub dispatches them to studios via SAG operation calls (SAG spec §5).
4. **Resumes sessions.** Given a `session_id`, the Hub reconstructs the user's working state from the SAG event log. There is no separate "session save" concept; the event log is the save.

---

## 2. v1 Build Scope

### 2.1 v1 Must-Haves (your deliverable)

The first build target is the **Hub shell**, not the full surface. Specifically, build these five capabilities and nothing more:

1. **Studio loading and rendering.**
   - Read studio manifests from `modules/*/` (each studio declares itself via a NOF file; see NOF-FORMAT-SPEC.md §1–§4).
   - Render each loaded studio's canvas in its own pane.
   - User can show/hide studio panes; the Hub remembers the layout.

2. **SAG event stream (the mixer / transport).**
   - A live-updating event stream view showing SAG events as they arrive (descending by `ts`).
   - A transport bar with play / pause / scrub controls that lets the user replay the SAG event log of the current session.
   - Filter by `studio_id`, by `kind`, by free-text search over `payload`.

3. **Session resume.**
   - On Hub launch, read `?session_id=` from the URL (or restore the last session from localStorage).
   - Replay the SAG event log to reconstruct the user's working state — which studios were loaded, which nodes were focused, which canvas pane layout was active.
   - All studios get their own `session_id`-scoped event replay on mount.

4. **Compose-graph view (the patch bay).**
   - A live graph view of cross-studio signal routing. Nodes are studios; edges are signal flows (one studio's output → another studio's input) sourced from SAG events with `kind: sag.signal_routed` (or equivalent — see SAG spec §3 for the canonical kind name).
   - Read-only in v1. No edge editing; the user wires studios together by sending operation calls inside individual studios.

5. **Chat-as-event-log rendering.**
   - The chat UI is **not** a separate persistence concept. Chat history IS the SAG event log filtered by `session_id` and by user-facing event kinds (the `meta.*` namespace per SAG spec §3.4).
   - The chat panel renders chat-turn events as chat turns. **The SAG spec v1.0 reserves the `meta.*` namespace but does not yet enumerate concrete chat-turn kinds.** For this build, declare the following Hub-facing kinds and note in build notes that they require promotion to the SAG spec before v1 ships:
     - `meta.user_message` — payload `{ text: string }`, intent slots permitted.
     - `meta.assistant_message` — payload `{ text: string, model?: string }`, intent slots permitted.
     - `meta.system_notice` — payload `{ text: string, severity: "info"|"warn"|"error" }`.
   - Sending a chat message issues an operation call that the backend records as the appropriate `meta.*` event. The endpoint for this call is **listed as a gap in §5.4** — if it does not exist when you build, report and stub.

### 2.2 v1 Non-Goals (do NOT build)

Do not build any of the following in v1. Each is explicitly out of scope:

- **No edits inside the patch bay.** Routing is observed, not authored, in v1.
- **No per-studio settings UI generation.** Each studio renders its own settings inside its own canvas pane.
- **No multi-database registry UI.** The kg-factory backend has multiple KG databases (`backend/kg_databases.json`); v1 reads only the currently active one.
- **No AI proposal review UI.** That surface stays in the legacy kg-factory frontend, which becomes one of the loaded studios.
- **No GGUF runtime profile selectors.** Backend-side concern.
- **No real-time multi-user collaboration.** Single-user, single-session for v1.
- **No "freeze" / snapshot caching.** Defer to v1.1.
- **No drag-to-rewire patch bay edges.** Defer to v1.1.
- **No node-level Monaco editor in the Hub itself.** Studios that need Monaco embed it inside their own canvas; the Hub does not provide a global Monaco surface.

### 2.3 Out of Scope Permanently

These never belong in the Hub at any version:

- Per-studio internal logic (the Hub hosts; it does not execute studio logic).
- Custom telemetry channels (everything observable goes through SAG — see SAG spec §1.3).
- Direct DB writes from the frontend (every mutation crosses SAG via API).
- Frontend-side event mutation (SAG events are immutable — see SAG spec §1.3).

---

## 3. Architectural Constraints (MUST / MUST NOT)

These constraints carry RFC 2119 semantics. Your build is conformant only if it satisfies every clause.

### 3.1 SAG is the only mutation surface

- The Hub **MUST** route every state-changing action through a SAG operation call (POST `/api/sag/operation`).
- The Hub **MUST NOT** call any backend mutation endpoint directly. Read endpoints (`GET /api/...`) are permitted.
- The Hub **MUST NOT** maintain a separate frontend state that diverges from SAG events; the SAG event log is the source of truth for session state.

### 3.2 SAG events are immutable

- The Hub **MUST NOT** edit, delete, or hide SAG events.
- The Hub **MAY** filter the view to a subset of events; filtering is presentation, not mutation.
- The Hub **MUST** render compensating events (which point at an original via `trace_id`) as **new** events, not as edits to the original.

### 3.3 Studio boundaries are opaque

- The Hub **MUST NOT** inspect or modify studio internal state.
- The Hub **MUST** treat each studio as a black box that declares its inputs, outputs, and event kinds via NOF.
- The Hub **MUST** discover studio capabilities only from NOF declarations, never by introspecting studio code.

### 3.4 Chat is the event log

- The Hub **MUST NOT** maintain a separate chat history persistence layer.
- The Hub **MUST** render chat as a filtered view of SAG events scoped by `session_id` and `kind` in the `meta.*` namespace.
- The Hub **MUST NOT** allow the user to "delete a chat message" — that would be an event mutation. A user-issued retraction is a new compensating event.

### 3.5 Deictic references resolve via SAG

- When the user types a deictic reference in chat (e.g., "the node I just touched", "that one", "the previous result"), the Hub **MUST** issue a deictic query to SAG (per SAG spec §7) to resolve the referent.
- The Hub **MUST NOT** guess at the referent locally.
- If SAG cannot resolve the referent, the Hub **MUST** surface the failure to the user — it MUST NOT silently fall back to a heuristic.

### 3.6 Hard-block on SAG failure

- If the SAG endpoint is unreachable, the Hub **MUST** block all mutation attempts and surface the failure clearly.
- The Hub **MUST NOT** queue mutations locally for later replay. (Queuing would create a parallel mutation log that drifts from SAG.)
- Read-only browsing of cached events is permitted in degraded mode.

### 3.7 No invented endpoints

- The Hub **MUST** only call endpoints that exist in the OpenAPI export at `/openapi.json`.
- If a capability the Hub needs has no endpoint, the Hub **MUST** report the gap in build notes. Do not invent a fictional endpoint to make the build complete.

---

## 4. Referenced Sources of Truth

The following artifacts are **facts of record**. When this prompt and these artifacts disagree, the artifacts win.

| Artifact | Path | Role |
|---|---|---|
| SAG Event Protocol | `modules/SAG/SAG-EVENT-PROTOCOL.md` | The event schema, the operation call mechanism, the deictic query API |
| NOF Format Spec | `modules/agentic-studio/NOF-FORMAT-SPEC.md` | The format studios use to declare their inputs, outputs, and event kinds |
| OpenAPI export | `GET /openapi.json` from the running backend | The wire contract for every endpoint the Hub may call |
| kg-factory CLAUDE.md | `CLAUDE.md` | Backend architecture, mutation boundaries, environment loading order |
| Hub-as-DAW memory | `project_hub_as_daw_studios_as_vst.md` | The operational model (informs UX conventions in §6) |

Before writing code, you **MUST** read at minimum:

1. The full SAG spec — every section is load-bearing.
2. The NOF spec §1–§4 — enough to parse studio manifests.
3. The OpenAPI export — to know which endpoints exist.

You **MAY** skip reading other docs if your build does not need them. Report which docs you read in build notes.

---

## 5. Studio Registration and Discovery

### 5.1 Studio manifest

Each studio is a directory under `modules/*/` containing at minimum a NOF file (`*.nof.md` or named `manifest.nof.md`) that declares:

- The studio's `studio_id` (matches the directory name).
- The studio's display name and description.
- The studio's input set (operations callable on this studio — per SAG spec §5).
- The studio's output set (event kinds this studio emits — per SAG spec §4).
- A pointer to the studio's canvas component (URL or local path).

### 5.2 Discovery flow

On Hub launch:

1. The Hub calls `GET /api/studios` (backend lists registered studios — endpoint MUST exist per §3.7; if absent, report the gap).
2. For each registered studio, the Hub fetches its NOF manifest (`GET /api/studios/{studio_id}/manifest`).
3. The Hub parses each manifest, validates against the NOF schema, and either:
   - Adds the studio to the "loadable" list (parsed successfully), or
   - Logs the failure to a `meta.studio_load_failure` SAG event and excludes from the list.
4. The user selects which studios to load into the current session via the session pane (see §6.2).

### 5.3 Loading and unloading

When the user loads a studio:

1. The Hub mounts the studio's canvas component in a new pane.
2. The Hub issues a `sag.studio_loaded` event (or whichever event kind the SAG spec §8.4 declares for the registration handshake) with the studio's `studio_id` and `session_id`.
3. The studio receives the `session_id` and begins replaying its own event history.

When the user unloads a studio:

1. The Hub emits a `sag.studio_unloaded` event.
2. The Hub unmounts the canvas pane.
3. The studio's event history remains in the SAG log; only the runtime presence is removed.

### 5.4 Backend endpoint status

The Hub needs the following backend endpoints. Verified against `backend/main.py` as of this prompt version:

| Endpoint | Hub need | Status |
|---|---|---|
| `GET /api/events` | Read SAG event log | **EXISTS** — verify shape matches SAG spec §2 |
| `WS /ws/collaboration` | Live event stream | **EXISTS** — verify it emits SAG events |
| `GET /api/health` | Backend liveness | **EXISTS** |
| `GET /openapi.json` | OpenAPI export | **EXISTS** (FastAPI default) |
| `GET /api/studios` | List registered studios | **GAP — does not exist** |
| `GET /api/studios/{id}/manifest` | Fetch NOF manifest | **GAP — does not exist** |
| `POST /api/sag/operation` | Issue SAG operation call (chat send, mutations) | **GAP — does not exist; nearest existing is `/api/command`** |
| `POST /api/sag/deictic-query` | Resolve deictic referent (SAG spec §7) | **GAP — does not exist** |

When you encounter a GAP endpoint during build:

1. Do **not** call it (it will 404).
2. Stub the corresponding client function with a `TODO: backend endpoint not yet implemented` comment.
3. List the gap in build notes (§11).
4. Where the Hub feature depends on the gap, render a placeholder UI with a clear "backend not ready" indicator — do not silently degrade.

The expectation is that these gaps will be closed by the backend team (the Claude-backend agent) **before** the Hub build is exercised end-to-end. The Hub build itself is correct if it cleanly waits on the gaps rather than papering over them.

---

## 6. UX Conventions (DAW Model Applied)

The DAW analogy is operational. Apply DAW UX conventions wherever a Hub-level feature has a DAW analogue.

### 6.1 Transport bar

A horizontal strip across the top or bottom of the Hub containing:

- **Play / Pause / Stop** — controls SAG event replay across all loaded studios.
- **Scrub bar** — a draggable timeline showing event density over the session. Dragging the playhead replays state at that point in time.
- **Speed control** — 0.5x, 1x, 2x, 4x replay speed.
- **Now button** — jumps the playhead to the live edge (end of event log).

When the playhead is at the live edge, the Hub is in **live mode** — new events stream in. When the playhead is behind the live edge, the Hub is in **replay mode** — studios render the state as of the playhead position; new events do not update the view.

### 6.2 Session pane

A sidebar (collapsible on mobile) showing:

- **Loaded studios** — list of currently loaded studio panes with load/unload toggles.
- **Available studios** — list of registered-but-not-loaded studios.
- **Session metadata** — `session_id`, event count, start timestamp.
- **Session controls** — switch session (loads a different `session_id`), new session (starts a fresh one).

### 6.3 Patch bay view

A dedicated pane (toggleable) showing the cross-studio signal routing graph:

- Each loaded studio is a node.
- Each cross-studio signal (from SAG events of kind `sag.signal_routed` or equivalent — verify against SAG spec §3) is an edge from source studio to target studio.
- Hover/tap an edge to see the carried payload type and recent flow rate.
- Read-only in v1.

### 6.4 Mixer / event stream

A pane showing SAG events as they arrive:

- One row per event, descending by `ts`.
- Columns: `ts`, `studio_id`, `kind`, summary of `payload`, summary of `intent_user` / `intent_ai`.
- Click a row to open a detail view with the full event record.
- Filter controls at the top (by `studio_id`, by `kind`, by free-text payload search).
- Auto-scroll toggle (default on when in live mode).

### 6.5 Browser

A pane (toggleable) surfacing the catalog of registered event kinds, their NOF-declared schemas, and their declared intent slots. Useful for discoverability when the user asks "what can this studio do?"

### 6.6 Chat panel

A dedicated chat-style pane:

- Rendered from `meta.user_message` and `meta.assistant_message` SAG events scoped by `session_id`.
- Input field at the bottom; sending a message issues a SAG operation call that creates a `meta.user_message` event.
- The backend dispatches the message to the appropriate AI handler, which responds via a `meta.assistant_message` event.
- The chat panel re-renders from SAG events; it does not maintain a local message list.

### 6.7 Deictic input affordances

When the user types a phrase that looks deictic ("the node I just selected", "that one", "the previous", "the second-to-last"), the Hub **SHOULD** offer to resolve it via SAG before sending the message.

Suggested UI (open to alternatives — propose better patterns in build notes if you have them):

- A small inline chip appears under the input showing the resolved referent.
- The user can confirm (sends with the resolved referent attached as a structured field) or dismiss (sends as plain text).

This is the deictic addressing system surfaced as UX. The mechanical behavior matters more than the specific chip pattern; if you have a stronger UI idea, propose it in build notes and implement it.

---

## 7. Visual Language

### 7.1 Theme

- **Dark background** — `#0a0a0f` or similar near-black.
- **Dotted grid background** on all canvas panes (subtle, low opacity).
- **Indigo / purple accents** for primary interactive elements.
- **Teal / emerald** for state indicators (live mode, healthy SAG connection).
- **Amber / rose** for warnings, replay mode, drift.
- **Mono font** (e.g., JetBrains Mono, IBM Plex Mono) for labels, IDs, code.
- **Sans font** (e.g., Inter) for body text.

### 7.2 Node cards (when the Hub renders nodes — e.g., in the patch bay)

- Rounded rectangle, ~12px border radius.
- Subtle border (1px, 20% opacity accent color).
- Icon + label + one-line description.
- Hover state: slight glow on the border, label color brightens.

### 7.3 Mobile-first

- The Hub **MUST** be usable on a mobile portrait viewport (375×667 minimum).
- Sidebars collapse to swipe-in drawers on narrow viewports.
- The transport bar stacks vertically on mobile if necessary.
- Touch targets ≥ 44×44px.

### 7.4 Suggested lifts from Synapse Knowledge Studio

The Synapse project at `/storage/emulated/0/Download/Gemini-projects/synapse-knowledge-studio/` (readable from the build host's filesystem) is a precursor sketch of a single-studio canvas. Its visual language is good. Specific patterns worth lifting:

- The node card design (rounded, glow on selection, icon-label-description layout).
- The mode-switcher UI pattern (toggle pill near the top of a sidebar) — though in the Hub it applies *inside* an individual studio, not at Hub level.
- Focus Mode as a presentation pattern — useful inside studios; in the Hub it could dim non-focused panes.
- The Chat / Preview bottom-tab pattern — applies to mobile layout of chat vs. canvas focus.

Do **not** lift Synapse's data model. It is single-user, client-side, no backend. The Hub is the opposite.

---

## 8. Tech Stack

These are non-negotiable:

- **React 18+** with TypeScript (strict mode).
- **Vite** as the build tool.
- **@xyflow/react** (React Flow) as the canvas render engine — matches the existing kg-factory frontend and Synapse, keeps studio canvases interoperable.
- **Axios or fetch** for HTTP (consistent with the existing kg-factory `apiClient.ts` pattern is preferred).
- **Native WebSocket** (or socket.io-client if the backend uses it — check OpenAPI) for live SAG event streaming.
- **Tailwind CSS** or a CSS-in-JS solution; pick one and stick with it.
- **Mobile-first responsive** (see §7.3).

These are preferred but not required:

- **Zustand** or **Jotai** for client-side ephemeral UI state (which panes are open, which filters are active). Do **not** put any data that belongs in SAG into client state.
- **Monaco editor** (`@monaco-editor/react`) only inside studios that need it, not at Hub level.

---

## 9. Build Deliverables

Produce a single Vite + React + TypeScript project with the following structure (this is a target, not a strict mandate — deviations are fine if they serve the goals):

```
hub/
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
├── README.md                       (build notes — what you read, what you skipped, what gaps you found)
├── src/
│   ├── main.tsx
│   ├── App.tsx                     (top-level layout, transport bar, panes)
│   ├── api/
│   │   ├── client.ts               (HTTP client, OpenAPI-derived types)
│   │   ├── sag.ts                  (SAG operation calls, deictic queries, event stream subscription)
│   │   └── studios.ts              (studio discovery, manifest fetch)
│   ├── components/
│   │   ├── TransportBar.tsx
│   │   ├── SessionPane.tsx
│   │   ├── PatchBayView.tsx
│   │   ├── EventStreamView.tsx
│   │   ├── BrowserPane.tsx
│   │   ├── ChatPanel.tsx
│   │   └── StudioPane.tsx          (renders an individual loaded studio's canvas)
│   ├── hooks/
│   │   ├── useSAGEvents.ts         (live event stream subscription)
│   │   ├── useDeicticResolve.ts
│   │   └── useSessionReplay.ts
│   ├── state/
│   │   └── uiStore.ts              (Zustand or equivalent; UI-only state)
│   ├── types/
│   │   ├── sag.ts                  (mirrors SAG event schema from spec §2)
│   │   ├── nof.ts                  (mirrors NOF declaration shape from spec §4)
│   │   └── openapi.ts              (generated from OpenAPI export)
│   └── styles/
│       └── index.css
```

In the `README.md` build notes, include:

1. The list of source-of-truth docs you read.
2. Any gaps in the OpenAPI export (endpoints the Hub needs but that don't exist).
3. Any ambiguities in this prompt you resolved with a judgment call (so the maintainer can verify).
4. Known limitations of the v1 build.
5. The acceptance criteria from §10 marked as Passed / Failed / Skipped (with reasons for non-passes).

---

## 10. Acceptance Criteria

The build is accepted if and only if every criterion below holds. Each is verifiable.

1. **Studio loading.** The Hub discovers studios from `/api/studios`, fetches their manifests, parses them, and lists them in the session pane. At least one studio can be loaded into a pane.
2. **SAG event stream.** With the backend running and a SAG event emitted, the event appears in the mixer pane within 1 second.
3. **Session resume.** Closing the Hub mid-session and reopening with the same `session_id` reconstructs the loaded-studio set and pane layout.
4. **Chat = event log.** Sending a chat message creates a `meta.user_message` SAG event (verifiable via direct DB or `/api/sag/events` query). The chat panel renders from those events with no separate persistence.
5. **Patch bay live.** Cross-studio signal events render as edges in the patch bay view within 1 second of arrival.
6. **Transport replay.** Scrubbing the transport playhead to a past timestamp causes loaded studios to render state as of that timestamp.
7. **Deictic resolution.** Typing "the node I just touched" in the chat input triggers a deictic query to SAG; the resolved referent appears as an inline chip before sending.
8. **Mobile usable.** All six panes (transport, session, patch bay, event stream, browser, chat) are reachable and operable on a 375×667 viewport.
9. **No invented endpoints.** Every backend call the Hub makes corresponds to an endpoint in the OpenAPI export. Verifiable by diffing the Hub's API surface against `/openapi.json`.
10. **No frontend mutation persistence.** The Hub does not write to localStorage or IndexedDB except for ephemeral UI state (open panes, filter selections). No SAG events, no chat messages, no session data is persisted client-side.

---

## 11. Build Notes Template

Fill this section in the `README.md` of the produced build:

```markdown
# Hub Build Notes

## Sources of Truth Read
- [ ] modules/SAG/SAG-EVENT-PROTOCOL.md
- [ ] modules/agentic-studio/NOF-FORMAT-SPEC.md
- [ ] /openapi.json
- [ ] CLAUDE.md
- [ ] project_hub_as_daw_studios_as_vst.md

## Gaps in OpenAPI
List endpoints the Hub needs that did not exist in the OpenAPI export.

## Ambiguities Resolved
For each ambiguity in HUB-BUILD-PROMPT.md you encountered, list:
- The ambiguity
- Your interpretation
- Why you chose it

## Known Limitations
What the v1 build cannot yet do.

## Acceptance Criteria Status
- [ ] 1. Studio loading
- [ ] 2. SAG event stream
- [ ] 3. Session resume
- [ ] 4. Chat = event log
- [ ] 5. Patch bay live
- [ ] 6. Transport replay
- [ ] 7. Deictic resolution
- [ ] 8. Mobile usable
- [ ] 9. No invented endpoints
- [ ] 10. No frontend mutation persistence
```

---

## 12. Versioning and Updates

This prompt is versioned. When this prompt is updated, increment the version in the header, summarize the change in a CHANGELOG section at the bottom, and rebuild against the new version. Do not hand-edit a build produced from a prior version to bring it into compliance with a newer version — regenerate. The prompt is the source of truth; the build is the artifact.

---

## CHANGELOG

- **1.0** (2026-06-10) — Initial draft. Defines the Hub shell as host-of-studios with SAG as patch bay. v1 scope: studio loading, SAG event stream, session resume, patch bay view, chat-as-event-log. Constraints in §3 enforce fact-arbitration methodology at frontend level.
