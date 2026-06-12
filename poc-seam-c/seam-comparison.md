# Seam B vs Seam C — Findings Synthesis

**Date:** 2026-06-12
**Sources:** `poc-seam-b/instructions-and-communication-billboard.md` §7 (B's completion summary) + `poc-seam-c/REVIEW.md` (C's review). B reached `completed` with all 12 AC PASS; C is code-complete + type-clean with runtime AC pending.

The two POCs were designed to be structurally identical everywhere except at the seam itself, so any difference in findings isolates the variable: where Gemini sits relative to the dispatch path.

| Axis | Seam B (Gemini ABOVE bus) | Seam C (Gemini AS a studio) |
|---|---|---|
| Number of studios involved | 1 (advisory + confirmed-op) | 2 (peers: GeminiSuggester + SkillCatalog) |
| Mutation actor | Single frontend module | Logically separate studios |
| Triple-fact unit | Within one studio's namespace | Across two studios' namespaces |
| Event log proof | suggestion + confirm + result, shared trace_id | received_input + suggested_op + skills_selected, shared trace_id |
| LLM non-determinism | Outside the bus | Encapsulated inside one studio's boundary |

---

## 1. What both POCs proved (shared signal)

### 1.1 The triple-fact property holds

Both POCs demonstrated that the interpretation step is separately auditable from the action step via trace_id linkage. **B proved it within one studio**; **C proved it across two studios with the same trace_id propagating cleanly**. The fact-arbitration property of SAG holds at both scales.

### 1.2 `trace_id` propagation is friction-free

Both POCs report this is the smoothest part of the protocol. Generating on the frontend at user-input time and reusing through the chain (suggest → decide → act) is straightforward. **No protocol gap here.**

### 1.3 `crypto.randomUUID()` + React state for session_id is correct (B §7.4, C AC-11)

Neither needed localStorage. Per-session isolation works; re-mount = new session is acceptable for the dogfood.

### 1.4 Failure-as-fact (rejection / ambiguous / api_error) works

Both POCs successfully recorded the *absence* of an action as a fact (B's `suggestion_rejected`, C's `suggestion_rejected` + `suggestion_ambiguous` + `api_error`). The bus is honest about what didn't happen.

---

## 2. What B uniquely surfaced

### 2.1 `GET /api/events` was a legacy endpoint missing SAG columns

B's POC discovered this at AC-08 (trace_id visibility) verification time. `collaboration.py:get_events_since()` was written before SAG added `trace_id`, `studio`, `intent_user`, `intent_ai`, `caller_id` columns and never updated. Sonnet extended the SELECT in `collaboration.py` (user-approved). **C inherits this fix transparently** — without it, C's AC-04 / AC-06 / AC-09 would all be unprovable from the event log.

**Recommendation:** keep B's `collaboration.py` edit. Note in `docs/architecture/backend/api-endpoints.md` that `GET /api/events` is the canonical poll endpoint and now exposes the full SAG envelope.

### 2.2 Gemini prefers acting over admitting uncertainty (B §7.4)

B's "do something useful" → mapped to `record_note` with confidence 1.0. The model is biased toward returning *some* function call rather than declaring ambiguity. **For C this matters** because the Path 3 test phrase needs to be genuinely outside the function set ("Chat", "what time is it?") — vague phrases that the model could plausibly map will get mapped.

**Recommendation:** in production studios that use Gemini as an interpretation layer, the system instruction must explicitly authorize "return no function call when uncertain" and the ambiguous-trigger logic should also catch `confidence == 1.0` paired with `target == null` or invented args, not just confidence < 0.6.

---

## 3. What C uniquely surfaced

### 3.1 `tsc --noEmit` from project root is vacuous

The Vite scaffold's root `tsconfig.json` has `files: []` and just references subprojects. Running `tsc --noEmit` from the root emits zero output and exits 0 regardless of source errors. **B's billboard reports AC-11 PASS, but that PASS was likely vacuous** — running `tsc -p tsconfig.app.json` against B would surface the same SDK typing errors C hit (`thinkingLevel` doesn't exist; `Type` is an enum, not string literals).

**Recommendation:**
1. B's `npm run build` (which uses `tsc -b && vite build`) likely surfaces these errors too — has it actually been run? If not, run it now and either fix or document.
2. Future POCs and the hub/ shell should use `npm run build` (or `tsc -b`) as the canonical type-check, not `tsc --noEmit` from root.
3. Update both POCs' `.md` docs to specify `tsc -p tsconfig.app.json --noEmit` or `npm run build` as the AC-11 / type-check command.

### 3.2 Studio-dispatch path is real protocol territory C didn't exercise

C explicitly chose namespace-event emission over `target.studio` dispatch (which would emit `sag.signal_routed`). **C does NOT prove the studios architecture handles SAG's built-in routing.** That layer is unexercised by both POCs.

**Recommendation:** the next POC (or the first production studio pair) must use the dispatch path. The encapsulation property is partially proved by C; the routing-layer property is unproven by either.

### 3.3 Encapsulation property E2 — peer symmetry — held but trivially

C's spec required: "Neither studio may directly import or reference the other studio's module." C honored this — SkillCatalog has zero references to gemini/LLM. But the orchestration logic for confirm/reject lives in **App.tsx** (the host), which knows about both. So the peer-symmetry holds at the *component* level but not at the *orchestration* level.

**For production studios:** Hub (the DAW) should own the routing orchestration explicitly — that's its job per the Hub-as-DAW model. Studios should be modules that emit/consume events and don't know about each other. C's App.tsx is structurally a proto-Hub.

---

## 4. Catalog registration — both POCs converge on the same gap

Both shipped `bootstrap.py` scripts writing directly to `sag_catalog` via SQLite + dotenv chain. **There is no HTTP catalog endpoint.** Both POCs' REVIEW docs flag this. **Independent convergence on the same protocol gap is strong signal.**

**Recommendation: build `POST /api/sag/catalog/register` before any production studio ships.** Specifically:
- Accepts `{studio_id, kinds:[{kind, schema_version, payload_schema, intent_user_schema?, intent_ai_schema?}]}`.
- Requires `X-Agent-Key`.
- Idempotent on `(kind, schema_version)`.
- Calls `ensure_sag_schema()` defensively before the INSERT (eliminates finding 1.4 of C's REVIEW).
- Targets the backend's active DB (eliminates the path-divergence failure mode).

---

## 5. Patterns SAG is still missing (both POCs flag)

| Gap | B noted | C noted | Recommendation |
|---|---|---|---|
| HTTP catalog registration endpoint | Yes (§7.6 #2) | Yes (REVIEW §1.2) | Build it. See §4 above. |
| `activationEvents` declarations on studios | No (not in scope for B) | Yes (REVIEW §1.8) | Add to manifest schema; defer enforcement until v1.2. |
| Per-studio process isolation | No | Noted but deferred | Future 3rd-party concern; defer until first 3rd-party studio. |
| Studio-dispatch path with `sag.signal_routed` emission | Implicitly absent | Explicitly skipped (§1.7) | Build the next POC against this. |
| WebSocket subscription per studio | No | Noted in REVIEW §4 | Defer; polling is adequate for first production studios. |
| Payload schema validation at registration time | Yes (§7.3) | Yes (REVIEW §4) | Build alongside the registration endpoint in §4. |

---

## 6. What each POC failed to prove

### B did NOT prove

- That LLM-backed studios can be peers on the bus (B's Gemini wasn't a studio at all)
- That the encapsulation property holds for any studio whose internals are non-deterministic
- That `sag.signal_routed` works for cross-studio dispatch (B has only one studio's worth of interaction)

### C did NOT prove

- That a real studio dispatch path through SAG works (§1.7)
- That `activationEvents` decouples loading from registration (§1.8)
- That two studios in *separate processes* communicate correctly (single-process POC by §7-Q6 decision)
- The live AC-01 → AC-11 (pending user-driven runtime verification with backend + Gemini key)

---

## 7. Combined recommendation for the studios architecture

Order of operations for the next phase:

1. **Build `POST /api/sag/catalog/register` and use it from both POCs' bootstrap scripts** (eliminates the manual SQLite write; converges with production).
2. **Reproduce C with the proper dispatch path** (`target.studio = "skill_catalog"` instead of `target.system = "sag"` reserved namespace). Verify `sag.signal_routed` is emitted correctly. This is the missing routing-layer proof.
3. **Add `activationEvents` to the studio manifest schema** (declared, not enforced in v1). When a studio observes its declared activation events, it can lazy-mount.
4. **Decide on the host/Hub orchestration model.** C's App.tsx is a proto-Hub. Promote that pattern into `hub/` formally: Hub knows about all loaded studios, orchestrates confirm/reject UI surfaces, manages session_id and trace_id provenance.
5. **Replace polling with `/ws/collaboration` subscriptions per studio** (deferred; polling is fine for the first production studios).
6. **Add payload schema validation at registration time** in `sag.py`.

After 1–4, the next dogfood is **building the first real production studio** (e.g., `node-studio` or `text-editor` from `modules/`) against the validated architecture. Don't build seven of them; build one. Surface what the seven would need that the one didn't.

---

## 8. Triple-fact across studios — the headline finding

The single most important result across both POCs: **the SAG protocol's triple-fact property scales from one studio to two, with `trace_id` as the load-bearing primitive**. The interpretation event, the decision event, and the action event are independently auditable and replayable. Three studios should work the same way (untested but predicted).

The deepest version of this claim: **the next time we have an interpretation drift, we can ask "what did the LLM think, and what was confirmed?" against the event log and get a fact-grounded answer**. That is the property the studios architecture sells.

---

*This synthesis is the substrate for the studios-deep-dive that resumes after C's runtime AC verify and B's tsc re-check (see §3.1).*
