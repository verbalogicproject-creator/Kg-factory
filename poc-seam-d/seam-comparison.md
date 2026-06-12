# Seam B vs C vs D — Three-POC Synthesis

**Date:** 2026-06-12
**Supersedes:** `poc-seam-c/seam-comparison.md` (which compared only B and C).

Three parallel/sequential POCs explored "where does the LLM sit relative to the SAG dispatch path?" and "what does the studios architecture actually need?". The variables tested:

| Seam | LLM placement | Cross-studio mechanism | Catalog mechanism |
|---|---|---|---|
| **B** | Above the bus (advisory) | N/A (single studio) | direct SQLite |
| **C** | Inside one studio, peers via reserved-namespace emission | `target.system=sag` + namespace ownership | direct SQLite |
| **D** | Inside one studio, peers via SAG dispatch | `target.studio` + `sag.signal_routed` | `POST /api/sag/catalog/register` |

All three POCs share the same backend, same Gemini integration, same Vite stack, same UI layout. Differences are the seam itself and the protocol surface exercised. This is the isolated-variable design that makes the comparison meaningful.

---

## 1. What all three POCs proved (converging signal)

### 1.1 Triple-fact structure holds at every scale tested

- **B** proved it within one studio (suggestion + decision + result, all auditable)
- **C** proved it across two studios (interpretation event in studio A, action event in studio B, shared trace_id)
- **D** proved it across two studios with the routing layer itself auditable (interpretation + routing-fact + action, three studios' worth of events at one trace including SAG itself)

The fact-arbitration property of SAG scales. Predicted to hold for 3+ studio compositions.

### 1.2 `trace_id` propagation is friction-free across all three

Identical pattern: client generates UUIDv4 at user-input time, reuses through every downstream event. No protocol gap surfaced. Works for both reserved-namespace emit (C) and dispatch (D) — the backend respects the client-supplied trace_id and propagates it to its own auto-emitted events (`sag.signal_routed`).

### 1.3 `crypto.randomUUID()` + React state for session_id is correct

All three POCs use the same pattern. Session isolation worked in B's 12-AC verify, C's 8 sessions of evidence, and D's single-session run.

### 1.4 Failure-as-fact is the right pattern

B: `suggestion_rejected`. C: same + `suggestion_ambiguous` + `api_error`. D: same. Rejections and errors are first-class events with their own trace_ids. The bus survives. Other studios stay loaded.

---

## 2. Per-POC unique contributions

### 2.1 B's contribution

- Surfaced and fixed `collaboration.py:get_events_since()` SAG-columns gap. Without this fix, neither C nor D could verify trace_id linkage from the polling UI.
- Surfaced the "Gemini prefers acting over admitting uncertainty" pattern — `"do something useful"` maps to `record_note` with confidence 1, not Path 3 Ambiguous. For systems that include Gemini-style models in the loop, ambiguous-trigger logic must catch "confidence=1.0 paired with implausible action," not just `confidence < threshold`.

### 2.2 C's contribution

- Surfaced the `tsc --noEmit` vacuous-pass issue (project root `tsconfig.json` has `files:[]`; real check is `tsc -p tsconfig.app.json` or `npm run build`). Triggered re-verification of B's AC-11.
- Surfaced the `bootstrap.py` `setdefault` first-wins dotenv bug. Fixed in both B's and C's bootstraps.
- Proved encapsulation E1–E5 (LLM non-determinism contained, peer-studio symmetry, interpretation-as-fact, lifecycle observability, bus survives encapsulated failure).
- **Independently confirmed** the headline gap from B: `POST /api/sag/catalog/register` is needed. Two independent surfacings = strong signal.

### 2.3 D's contribution

- **Closed the `POST /api/sag/catalog/register` gap** — built, tested, used in D's bootstrap.py. The endpoint validates kind regex, rejects reserved namespaces, enforces namespace/owner match, returns structured `registered`/`skipped`/`errors` arrays.
- **Closed the `sag.signal_routed` emission gap** — the kind was declared in the bootstrap catalog since SAG v1 but was never emitted. Now emitted by `operation_call`'s studio-dispatch branch, with payload `{from_studio, to_studio, input}`.
- **Closed the `operation_call` over-constraint** — pure studio-only dispatch (no `deictic` / `node_id`) failed with a misleading error. Added the `elif "studio" in target` branch. Pure cross-studio messaging now works.
- **Proved encapsulation E6 — routing is independently auditable** as a first-class fact, not inferred from event neighbors.
- Surfaced the next gap: dispatch doesn't validate against `sag_studios` table. Any string can be passed as `target.studio` and an event is recorded. v1.2 work.

---

## 3. Protocol gaps — current state

| Gap | B surfaced | C surfaced | D status |
|---|---|---|---|
| `GET /api/events` missing SAG columns | yes | inherits B's fix | inherits |
| `POST /api/sag/catalog/register` missing | yes | yes | **CLOSED** |
| DB-path divergence on stale `backend/.env` | (masked by shell env) | yes | inherits C's fix |
| `tsc --noEmit` vacuous from project root | (false-pass risk) | yes | inherits documentation |
| `sag.signal_routed` declared but not emitted | unrelated | flagged | **CLOSED** |
| `operation_call` over-constrained for studio-only dispatch | unrelated | unrelated | **CLOSED** |
| `from_studio` not in operation_call signature | unrelated | unrelated | **CLOSED** |
| Dispatch path doesn't validate `sag_studios` membership | unrelated | unrelated | **OPEN** — flagged for v1.2 |
| No handler dispatch on studio target | unrelated | unrelated | **OPEN** — flagged for v1.2 |
| `activationEvents` not in studio manifest schema | unrelated | flagged | **OPEN** |
| No payload schema validation at catalog registration time | yes | yes | **OPEN** — endpoint exists, validation deferred |
| No WebSocket subscription per studio (polling only) | yes | flagged | **OPEN** |

---

## 4. The two main outcomes that change the next phase

### 4.1 The studios architecture has a working bus

C + D together prove: two studios (one LLM, one deterministic) can be addressed as peers, communicate via typed events with shared trace_ids, route through SAG with the routing itself a fact, and survive encapsulated failure without bringing down the bus. The Hub-as-DAW model is no longer speculative — `App.tsx` in C and D is the proto-Hub.

### 4.2 The next gaps are concrete and narrow

Three open gaps remain for production-grade studios:

1. **Studio-registration enforcement in dispatch** (1-2 hours): `operation_call` should look up `sag_studios.namespace` and reject unregistered studios. Closes the typo-tolerance issue.
2. **Server-side handler dispatch** (several hours to days): when `target.studio` resolves, dispatch to a registered handler in the studio's process. Allows real cross-process / remote studios. v1.2.
3. **Payload schema validation at register time** (a few hours): the `payload_schema` field is stored but never validated against. Strict mode would catch malformed events at emit time.

None of these block "build the first real studio." They block "build the seventh real studio." The first one teaches us which gap actually bites first.

---

## 5. Combined recommendation for what to build next

**Build one studio against the validated foundation.** Not seven, not three. One.

The dogfood criterion: pick the studio you'd miss most if it disappeared. Test the architecture against real work, not against another POC. Discover which of the open gaps (§3) bites in real use vs which stays theoretical. **Then** close the gap that actually bit, and move on.

The "which studio to build first" question gets its own session.

---

## 6. The combined headline

> *"Across three parallel POCs we tested whether the studios-on-a-bus architecture survives the hardest cases. It does. Triple-fact across studios works (C). Routing-as-a-fact works (D). All five encapsulation sub-claims hold empirically. Three SAG protocol gaps got fixed in-flight: `POST /api/sag/catalog/register`, `sag.signal_routed` emission, studio-only dispatch. Three more are documented for v1.2. The architecture is no longer paper — there is a working proto-Hub in App.tsx and a verified event log proving the property. Next: build one real studio."*

---

*End of synthesis. The studios deep-dive resumes now from grounded data.*
