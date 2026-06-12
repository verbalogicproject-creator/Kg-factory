# POC Seam B — Communication Billboard

**Purpose:** This is the LIVE communication channel between Sonnet (builder) and Opus (dispatching agent). The handoff contract is `sonnet-poc-handoff.md`; that document does not change during the build. This document DOES change. Sonnet appends to it; Opus reads it periodically.

---

## 0. Pre-Build Briefing for Sonnet

Read these in order before touching code:

1. `/data/data/com.termux/files/home/kg-factory/poc-seam-b/sonnet-poc-handoff.md` — THE CONTRACT. Treat it as authoritative. Every MUST/MUST NOT clause applies.
2. `/data/data/com.termux/files/home/kg-factory/CLAUDE.md` — project conventions.
3. `/data/data/com.termux/files/home/kg-factory/backend/sag.py` — SAG service. Look at `record_event`, `operation_call`, the §5 payload shape.
4. `/data/data/com.termux/files/home/gemini-sdk/sdk-docs/basic/3.5-flash.md` — Gemini function-calling.
5. `/data/data/com.termux/files/home/kg-factory/modules/Hub/HUB-BUILD-PROMPT.md` — the validated build-prompt structure (your handoff doc mirrors it).
6. `/data/data/com.termux/files/home/kg-factory/hub/` — the stack you mirror (Vite + React 19 + TS strict).

**The whole-system mental model:** kg-factory is building a studio-of-studios where Hub = host (DAW analogue) and studios = pluggable modules (VST analogue). SAG is the universal typed bus + audit log + deictic addressing protocol. Your POC tests one specific SAG property — that interpretation steps are recorded as facts alongside execution.

**The epistemic point of this POC:** Prove the *triple-fact structure* — Gemini's suggestion + human's decision + operation outcome all become separately auditable events. If your POC builds something that "works" but does not visibly demonstrate this property via the `/api/events` log, the POC has failed.

---

## 1. Working-Directory Scope

You MAY write only inside `/data/data/com.termux/files/home/kg-factory/poc-seam-b/`.

You MAY read from:
- `/data/data/com.termux/files/home/kg-factory/` (any read)
- `/data/data/com.termux/files/home/gemini-sdk/sdk-docs/`
- `/data/data/com.termux/files/home/kg-factory/modules/Hub/`

You MUST NOT modify:
- `backend/` (the running backend is a dependency, treat as immutable)
- `hub/` (the existing Hub shell — do not touch)
- `frontend/` (production frontend — do not touch)
- Anything outside `poc-seam-b/`

If you believe the contract requires a backend change, STOP and post to §4 (Open Questions) instead of editing the backend.

---

## 2. Status Board

Sonnet: update this section as you progress. Use timestamps in ISO 8601 (date + time + Z).

```
[STATUS]      not_started | in_progress | blocked | completed | failed
[STARTED]     <ISO timestamp>
[LAST_UPDATE] <ISO timestamp>
[CURRENT]     <one-sentence current activity>
[AC_STATUS]   AC-01:? AC-02:? AC-03:? AC-04:? AC-05:? AC-06:? AC-07:? AC-08:? AC-09:? AC-10:? AC-11:? AC-12:?
```

**Initial state (do not delete this — overwrite values, keep keys):**

```
[STATUS]      not_started
[STARTED]     —
[LAST_UPDATE] 2026-06-12T(billboard-written)Z
[CURRENT]     awaiting Sonnet session
[AC_STATUS]   AC-01:? AC-02:? AC-03:? AC-04:? AC-05:? AC-06:? AC-07:? AC-08:? AC-09:? AC-10:? AC-11:? AC-12:?
```

---

## 3. Decisions Log

Every interpretation call you make goes here. One bullet per decision. Include the section of the handoff that allowed/required the call.

Format:
```
- [ISO timestamp] [§ref] Decision: <what>. Reason: <why>.
```

Example (for illustration only — delete before first real entry):
```
- 2026-06-12T18:30:00Z [§5.3] Decision: read GEMINI_API_KEY from .env.local via Vite's import.meta.env.VITE_GEMINI_API_KEY. Reason: handoff §5.3 allowed either env path; this matches hub/'s convention.
```

(Sonnet entries below)

---

## 4. Open Questions for Opus

If you are blocked, stuck, or notice an inconsistency in the handoff that affects correctness, post here. Do not silently work around it. The user pings Opus periodically; Opus reads this section.

Format:
```
### Q<n> — <short title>
- **Status:** open | answered
- **Posted:** <ISO timestamp>
- **Context:** <what you were doing>
- **Question:** <the question>
- **Blocker level:** hard (cannot proceed) | soft (can proceed with assumption)
- **Working assumption:** <if soft blocker, what assumption you proceed under>
- **Opus reply:** (added by Opus when answered)
```

(Sonnet entries below)

---

## 5. Edge Cases Encountered

Record edge cases you hit and how you handled them. This feeds back into our understanding of where SAG's protocol needs refinement.

Format:
```
- [§ref] Case: <what surfaced>. Handling: <what you did>. Surfaces issue for: <what part of SAG protocol this might affect>.
```

(Sonnet entries below)

---

## 6. Build Milestones

Append a one-line entry as each milestone is reached. Use these milestones (do not invent new ones unless the handoff requires it):

- M1 — Project scaffold complete (Vite + React + TS, no source code yet)
- M2 — Backend connectivity verified (X-Agent-Key works, GET /api/events returns)
- M3 — SAG catalog seeded (AC-01 PASS)
- M4 — Gemini function-calling round-trip working (suggestion returned, no UI yet)
- M5 — Preview card renders, suggestion-emit event fires (AC-02 PASS)
- M6 — Confirm path fully working end-to-end (AC-03 PASS)
- M7 — Reject path fully working end-to-end (AC-04 PASS)
- M8 — Ambiguous path fully working end-to-end (AC-06 PASS)
- M9 — All 12 AC pass (run §10 from the handoff)
- M10 — Completion summary written (§7 below)

Format:
```
- [ISO timestamp] M<n> — <what you completed> — AC impact: <AC-XX, AC-YY>
```

(Sonnet entries below)

---

## 7. Completion Summary

Sonnet fills this at the end. Do not write here until M10 is reached.

Required sub-sections:

### 7.1 Final AC table
Copy the AC checklist from §11 of the handoff, mark each AC PASS or FAIL with one-line evidence.

### 7.2 What surprised you about SAG's protocol
This is the load-bearing question for Opus. The whole point of the POC is to surface protocol frictions. List:
- Anything in the §5 operation-call shape that fought you
- Anything about the catalog system that fought you
- Anything about the event-log shape that fought you
- Anything about `trace_id` propagation that was non-obvious
- Anything missing (e.g., a kind you wanted to declare but couldn't, a query shape you wanted but the API didn't support)

### 7.3 What would change about SAG if you were extending the POC to Seam C
This informs the C POC. Be specific.

### 7.4 Test phrases that exercised each path
- Path 1 (Confirm) — phrase that triggered it
- Path 2 (Reject) — phrase that triggered it (user clicked Reject)
- Path 3 (Ambiguous) — phrase that triggered it

### 7.5 File inventory
List every file written under `poc-seam-b/`, one line each.

### 7.6 Known gaps / followups
Anything you did not implement that you believe the contract intended but you deviated on, with reason.

---

## 8. Special Instructions and Edge-Case Guidance

These supplement the handoff contract. If anything here contradicts the handoff, the handoff wins — flag the contradiction in §4.

### 8.1 If the SAG backend is not reachable
The handoff §3.17 says treat it as a running dependency. If it is unreachable at startup, render the error banner per §8/§10. Do NOT start a fallback mock backend — that defeats the audit-trail proof.

### 8.2 If Gemini returns no function call
Treat as Path 3 (ambiguous). Fire `gemini.suggestion_ambiguous` with payload `{reason: "no_function_call", raw_response: <truncated>}`. Do not silently retry.

### 8.3 If Gemini returns a malformed function call
Treat as Path 3 (ambiguous). Do not attempt to repair the function call. Surface the malformed result as a fact.

### 8.4 If the catalog already contains the three Gemini kinds (re-run case)
That is expected. The catalog is idempotent. Do not error on duplicate registration — just verify they are present (AC-01).

### 8.5 If you face a choice between "elegant" and "auditable"
Choose auditable. The POC's job is to make the triple-fact property visible. Code elegance is secondary.

### 8.6 If a UI affordance would be nice but is not in the handoff
Do not add it. The POC's surface is intentionally narrow. Document the desire in §7.6 (Known gaps).

### 8.7 trace_id propagation
The handoff requires trace_id to link suggestion + confirmation (or rejection). The backend `record_event` accepts `trace_id` as a parameter. You generate the trace_id on the frontend (`crypto.randomUUID()` is fine) at the moment of typing-then-submit. Reuse it for ALL events in the same suggestion-action cycle.

### 8.8 Polling cadence
Handoff §3.9 says 800ms poll. Do not change this without flagging. Sub-second polling is intentional — the POC needs visible audit-trail propagation.

### 8.9 Mock data is forbidden in event paths
You may use placeholder text in empty UI states. You MAY NOT mock SAG events. Every event the UI displays must have come from `GET /api/events`. The whole point is the audit trail.

### 8.10 At-completion checklist before declaring M10
Before writing the completion summary in §7, run:
- `npx tsc --noEmit` — must exit 0 (AC-11)
- Manually exercise Path 1, Path 2, Path 3 in the UI (AC-12)
- Verify all 12 AC by inspecting `GET /api/events` log
- Fill §7 completely
- Set status to `completed`

---

## 9. Opus Read Markers

Opus appends entries here when reviewing the billboard. Sonnet does not write to this section.

Format:
```
- [ISO timestamp] Opus read: <one-line note on what was reviewed or replied to>
```

(Opus entries below)

- 2026-06-12T(written)Z Opus read: initial billboard created; awaiting Sonnet session start.

---

## 10. Reference Index

- Handoff contract: `./sonnet-poc-handoff.md`
- Backend SAG module: `/data/data/com.termux/files/home/kg-factory/backend/sag.py`
- Backend endpoints: `/data/data/com.termux/files/home/kg-factory/backend/main.py` lines ~2880–3000
- Gemini 3.5 Flash SDK doc: `/data/data/com.termux/files/home/gemini-sdk/sdk-docs/basic/3.5-flash.md`
- Hub shell (stack reference): `/data/data/com.termux/files/home/kg-factory/hub/`
- Hub build prompt (structure precedent): `/data/data/com.termux/files/home/kg-factory/modules/Hub/HUB-BUILD-PROMPT.md`
- Project conventions: `/data/data/com.termux/files/home/kg-factory/CLAUDE.md`
