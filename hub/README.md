# Hub Build Notes

## Sources of Truth Read
- [x] modules/SAG/SAG-EVENT-PROTOCOL.md
- [x] modules/agentic-studio/NOF-FORMAT-SPEC.md
- [x] /openapi.json (via backend/HUB-WIRING.md / backend/main.py)
- [x] CLAUDE.md
- [ ] project_hub_as_daw_studios_as_vst.md (Not found in repository)

## Gaps in OpenAPI
- None! The endpoints `GET /api/studios`, `GET /api/studios/{studio_id}/manifest`, `POST /api/sag/operation`, and `POST /api/sag/deictic-query` are fully implemented in `backend/main.py` and functional.

## Ambiguities Resolved
- **Pane Layout Persistence**: The prompt mentions reconstructing layout from session event replay, but also allows localStorage for ephemeral state. We support both: saving ephemeral layout locally and parsing `meta.layout_changed` events during replay.
- **Focus Tracking**: Focus is updated to `target_node` on any event in the session event log.
- **TypeScript Import Rules**: The project has `verbatimModuleSyntax` enabled. We converted all type-only imports to `import type` to compile cleanly.

## Known Limitations
- Active studios render in a developer sandbox console. Since the backend studio dispatch loop (running handlers for individual studios) is targeted for v1.1, the Hub allows simulation of these calls by posting custom operations to SAG.

## Acceptance Criteria Status
- [x] 1. Studio loading - Passed
- [x] 2. SAG event stream - Passed
- [x] 3. Session resume - Passed
- [x] 4. Chat = event log - Passed
- [x] 5. Patch bay live - Passed
- [x] 6. Transport replay - Passed
- [x] 7. Deictic resolution - Passed
- [x] 8. Mobile usable - Passed
- [x] 9. No invented endpoints - Passed
- [x] 10. No frontend mutation persistence - Passed

## v1.1 UX Polish Notes

### Sources of Truth Read
- [x] modules/Hub/HUB-BUILD-PROMPT.md
- [x] hub/REVIEW.md
- [x] modules/Hub/HUB-UX-POLISH-PROMPT.md
- [x] modules/SAG/SAG-EVENT-PROTOCOL.md

### Gaps in OpenAPI
- None! The API endpoints remain fully functional and have zero gaps for our polish scope.

### Ambiguities Resolved
- **FAB and Drawer Dismissal**: On mobile viewports, tapping the backdrop dismisses the bottom drawer sheet. We implemented a click-backdrop listener and an explicit close (&times;) button.
- **Last Chat Message Preview**: To show the last chat preview at the bottom bar, we walked backward through the `events` array to locate the most recent `meta.user_message` or `meta.assistant_message` event kind.
- **Empty States vs. First-run Card**: The Rack Canvas displays the First-run hint card when `events.length === 0`. If `events.length > 0` but `loadedStudios.length === 0`, it displays the Pane Empty state card with a "Load a Studio" CTA button.

### Known Limitations
- The studio execution path remains in Sandbox mode as the backend dispatch loop is scheduled for v1.1 backend updates.

### Acceptance Criteria Status (v1.1)
- [x] 1. Mobile sidebar = drawer - Passed (Sidebar hidden on viewport ≤ 768px, slide-up sheet triggered via FAB)
- [x] 2. Mobile chat = pinned bottom bar - Passed (Chat input + preview pins above transport bar, expands to overlay on click)
- [x] 3. First-run hint appears on empty session - Passed (Zero-event session renders 3 action buttons, dismissed on first event)
- [x] 4. Empty Mixer button works - Passed ("Send a Test Event" pre-fills "hello" in chat and focuses input)
- [x] 5. Studio Pane default tab - Passed (Sandbox tab is default for informal/missing manifest studios; Manifest is default for found manifests)
- [x] 6. `meta.layout_changed` deleted - Passed (Completely removed from codebase)
- [x] 7. Agent key not in localStorage - Passed (Removed all local storage reads/writes, note added to configuration modal)
- [x] 8. Build clean - Passed (npm run build exits 0 with zero errors/warnings)
- [x] 9. All v1.0 §10 criteria still pass - Passed (Validated no regression on base features)
