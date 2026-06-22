# Build Plan — Case Study 2: Step-Sequencer Studio (Declarum dogfood)

**Date:** 2026-06-20
**Author:** Opus 4.7 (kg-factory session)
**Status:** Draft — awaits AskUserQuestion lock before Stage 1
**Carrier:** A 16-step drum sequencer plugged into kg-factory's existing Hub.
**Cargo:** Targeted Declarum dogfood data for **deictic addressing**, **studio lifecycle kinds**, and **`target_node` resolution at high event rate**.

---

## 1. Decision summary

This case study is one of four committed in the 2026-06-20 dogfood planning session. It is being built **inside kg-factory** (not as a standalone repo) because:

- The studio-of-studios architecture (`modules/`) and the Hub (`hub/`) already implement the carrier; the sequencer is one more studio module that drops into the same loader.
- The existing SAG event protocol (`modules/SAG/SAG-EVENT-PROTOCOL.md`) already declares the four-role substrate; the sequencer exercises three of those roles without inventing new infrastructure.
- It dogfoods the Hub-as-DAW thesis (`project_hub_as_daw_studios_as_vst` in memory) **simultaneously** with generating Declarum metrics. One build, two architectural claims under test.

Sibling case study CS1 (Chess Puzzle Trainer) goes to a separate Sonnet session via handoff at `~/eyal-stack/session-handoff-case-study-chess-2026-06-20T1902.md`.

---

## 2. What Declarum gets from this build (cargo)

| Primitive | How the sequencer exercises it | Volume |
|---|---|---|
| **Deictic addressing** (`target_node`) | Every cell click emits `target_node="cell:r{row}:c{col}"`. `sag_query_focus` becomes "what cell is selected?" | ~50–200 events/min of use |
| **Studio lifecycle kinds** (`sag.studio_registered`, `sag.studio_loaded`, `sag.studio_unloaded`) | Mounting/unmounting the sequencer in the Hub fires all three. Currently unused in events.db. | 3 per mount cycle |
| **Signal routing** (`sag.signal_routed`) | Transport → sequencer (play/stop), sequencer → Hub mixer (audio level) | Every transport action |
| **Payload validation** | Cell-toggle payload schema (`{row, col, state, velocity?}`) — malformed → auto `sag.payload_validation_failed` | Every emission |
| **Mechanical ground truth** | Audio output either matches the intended pattern or it doesn't. Tape recording = falsifiable ground truth. | Per playback |

**Falsifiable claim this build will support:** "`sag_query_focus` correctly resolves 'fix THAT cell' in ≥95% of natural use, vs. AI-guess at ~70%." After ~30 minutes of dogfood use we will have enough events to compute this empirically.

---

## 3. Architecture — where this fits

Existing pattern, verified by reading `modules/node-studio/src/`:

```
modules/
├── SAG/                       # protocol spec (read-only reference)
├── node-studio/               # reference studio (existing, working)
│   └── src/
│       ├── bootstrap.ts       # ← mirror this
│       ├── manifest.ts        # ← mirror this
│       ├── studio.tsx         # ← mirror this
│       ├── sag-adapter/       # ← mirror this
│       ├── canvas/
│       ├── nodes/
│       └── edges/
└── sequencer-studio/          # ★ NEW — this build
    └── src/
        ├── bootstrap.ts
        ├── manifest.ts
        ├── studio.tsx
        ├── sag-adapter/
        │   ├── bootstrap.ts
        │   ├── emitter.ts
        │   ├── manifest.ts
        │   └── types.ts
        ├── grid/              # 16-step cells, toggle handler
        ├── transport/         # play/stop/tempo
        └── audio/             # Tone.js wiring
```

Hub side:

```
hub/src/
├── App.tsx                    # add SequencerStudio to studio registry
├── components/
│   └── StudioPane.tsx         # already loads studios dynamically — no change expected
└── api/
    └── studios.ts             # may need a sequencer-studio entry
```

**Confirmed by Read/Grep:** `agentic-studio/src/sag-adapter/` is the canonical sag-adapter layout (4 files: `bootstrap.ts`, `emitter.ts`, `manifest.ts`, `types.ts`). Copy that shape.

---

## 4. Declarum schema additions

These kinds need to be registered in the substrate's catalog before the studio emits them. Registration happens once at studio bootstrap via `sag.studio_registered`.

```ts
// modules/sequencer-studio/src/sag-adapter/manifest.ts
export const SEQUENCER_KINDS = [
  {
    kind: "sequencer.cell_toggled",
    schema_version: "1.0",
    payload_schema: {
      row: { type: "number", required: true },
      col: { type: "number", required: true },
      state: { type: "enum", values: ["on", "off"], required: true },
      velocity: { type: "number", required: false },
    },
    owner_studio: "sequencer",
  },
  {
    kind: "sequencer.transport_changed",
    schema_version: "1.0",
    payload_schema: {
      state: { type: "enum", values: ["play", "stop", "pause"], required: true },
      bpm: { type: "number", required: false },
    },
    owner_studio: "sequencer",
  },
  {
    kind: "sequencer.pattern_loaded",
    schema_version: "1.0",
    payload_schema: {
      pattern_id: { type: "string", required: true },
      cells: { type: "list", required: true },
    },
    owner_studio: "sequencer",
  },
  {
    kind: "sequencer.playback_tick",
    schema_version: "1.0",
    payload_schema: {
      step: { type: "number", required: true },
    },
    owner_studio: "sequencer",
  },
];
```

**`target_node` convention:** for every `cell_toggled` event, `target_node = "sequencer:cell:r{row}:c{col}"`. This is what makes `sag_query_focus("session-xyz")` return the most-recent cell touched.

---

## 5. Build sequence

Each stage produces a mechanically verifiable artifact. Don't move forward without the verification command passing.

### Stage A — Skeleton studio
- [ ] Create `modules/sequencer-studio/` with the file layout from §3.
- [ ] Copy node-studio's `bootstrap.ts` shape, swap names, leave behavior as no-op.
- [ ] Register the studio in Hub's studio registry.
- **Verify:** open the Hub, see the sequencer tile appear in StudioPane, click LOAD, observe `sag.studio_loaded` event with `studio_id="sequencer"` in events.db. Command: `sag_query_state(kinds=["sag.studio_loaded"], limit=5)`.

### Stage B — 16-step grid UI
- [ ] Render a 4-row × 16-col grid. Rows = kick / snare / hat / perc.
- [ ] Each cell is a button with on/off state held in zustand.
- [ ] Cell click toggles state but does not emit yet.
- **Verify:** UI responds, state visible in React DevTools. No tests required at this stage.

### Stage C — Declarum wiring
- [ ] Register `SEQUENCER_KINDS` at studio bootstrap.
- [ ] Each cell click emits `sequencer.cell_toggled` with the payload shape above and `target_node` set.
- [ ] Wrap emission in the existing sag-adapter `emitter.ts` so it goes through validation.
- **Verify:**
  1. Toggle 10 cells. Run `sag_query_state(kinds=["sequencer.cell_toggled"], limit=20)`. Confirm 10 events.
  2. Run `sag_query_focus(session_id)`. Confirm the most-recent cell is returned.
  3. Deliberately emit a malformed payload (missing `row`). Confirm `sag.payload_validation_failed` lands with the right `violations[]`.

### Stage D — Transport + audio
- [ ] Add Tone.js (npm dep). Wire kick/snare/hat samples (royalty-free; bundle locally).
- [ ] Transport bar: play/stop/bpm. Emits `sequencer.transport_changed`.
- [ ] Playback emits `sequencer.playback_tick` on every step.
- **Verify:** play a pattern, hear the audio, observe `transport_changed` + 16× `playback_tick` per loop in events.db.

### Stage E — Pattern save/load
- [ ] Save current grid as a named pattern (LocalStorage, no backend).
- [ ] Load → reconstructs grid AND emits `sequencer.pattern_loaded` with the cells array.
- **Verify:** save pattern "A", clear grid, load "A", confirm grid matches AND `pattern_loaded` event present.

### Stage F — Deictic dogfood
- [ ] In the Hub's ChatPanel, say: "make the kick on step 5 louder." Claude resolves "the kick on step 5" via `sag_query_focus` OR `sag_query_state(target_node="sequencer:cell:r0:c4")`.
- [ ] Repeat the dogfood loop 30+ times with natural phrasings ("that snare", "the last cell I clicked", "kill the hat").
- **Verify:** compute resolution accuracy by hand (correct cell? yes/no). Goal ≥95%. This is the falsifiable claim.

---

## 6. Verification commands (mechanical)

Run after each stage. None require human judgment.

```bash
# Are the new kinds registered?
# (via MCP) sag_catalog → grep for "sequencer."
# Expect: 4 kinds, schema_version 1.0

# Did the studio actually load?
# (via MCP) sag_query_state(kinds=["sag.studio_loaded"], session_id=<hub_session>)

# How many cell toggles in the last session?
# (via MCP) sag_query_state(kinds=["sequencer.cell_toggled"], limit=200)

# Build still green?
cd ~/kg-factory/hub && npm run build
cd ~/kg-factory/hub && node node_modules/typescript/bin/tsc --noEmit
```

---

## 7. Open questions to lock before Stage A

These need an AskUserQuestion round with Eyal before code:

1. **Audio source.** Bundle samples (~500KB) vs. synthesized (Tone.js MembraneSynth/NoiseSynth)? Trade-off: sample = realistic; synth = zero bundle cost + parametric.
2. **Grid dimensions.** Fixed 4×16 (classic), or configurable rows/cols? Fixed = simpler dogfood; configurable = more `target_node` shapes.
3. **`session_id` strategy for the sequencer.** One per Hub session (matches the assistant-turn hook), one per pattern, or one per "song"? Affects how the 95% deixis-resolution rate is bucketed.
4. **Where does the deictic dogfood happen — Hub ChatPanel or Claude Code?** ChatPanel needs the Hub's Claude bridge to route via `sag_query_focus`; Claude Code (this session) can do it today without code changes.
5. **Do we add `meta.ui_directive` flow (bidirectional control plane) in this build?** It's the one Declarum role not covered by CS1+CS2+CS3. If yes, +0.5 day for "Claude sends a `set_cell` directive → sequencer applies it." If no, rolls to CS4 or v0.2.

---

## 8. Out of scope for this build (do not add)

- MIDI export
- Multiple-pattern song chaining
- Mixer / per-track volume (use Tone.js master out for v1)
- Backend persistence (LocalStorage only — patterns are toy data)
- Mobile-responsive layout (desktop Hub only for v1)
- Any auth or multi-user state
- The Stop-hook (`~/.claude/hooks/declarum-record-turn.py`) — that ships orthogonally per the 2026-06-20 hook draft; keep it out of this plan

---

## 9. References

- `~/kg-factory/modules/SAG/SAG-EVENT-PROTOCOL.md` — canonical event spec, read §2 + §5 + §6 + §7 before coding the sag-adapter
- `~/kg-factory/modules/node-studio/src/` — the working studio to mirror
- `~/kg-factory/modules/agentic-studio/src/sag-adapter/` — sag-adapter reference
- `~/eyal-stack/session-handoff-pre-Declarum-register-2026-06-20.yaml` — substrate state at start of dogfood window
- `~/eyal-stack/session-handoff-case-study-chess-2026-06-20T1902.md` — sibling case study handoff (CS1 → Sonnet)
- Declarum MCP: `claude mcp get declarum` returns `Connected`; events land in `~/glassbox-os/.glassbox/events.db`

---

## 10. Estimated build cost

- Stages A–C: ~half day (skeleton + wiring + verification of the substrate path)
- Stages D–E: ~one day (Tone.js + save/load — Tone.js has a learning ramp if unfamiliar)
- Stage F: ~half day of natural dogfood use spread across normal work

**Total: ~2 build days + ~half day of organic use to hit the 30+ deixis-trial threshold.**

---

## 11. Stop-condition for "this case study is done"

All four conditions must be mechanically verifiable from events.db:

1. ≥4 distinct `sequencer.*` kinds present.
2. ≥3 `sag.studio_loaded` events for `studio_id="sequencer"`.
3. ≥200 `sequencer.cell_toggled` events across ≥3 distinct `session_id`s.
4. Hand-tallied deictic resolution log shows ≥95% correct on ≥30 trials.

When (1)–(4) hold, write a 1-page completion note at `docs/plans/case-study-sequencer-completion-<date>.md` summarizing the 4 numbers, and move CS3 (Decision Diary) into the queue.
