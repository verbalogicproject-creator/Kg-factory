# Observable Checkpoints — a working pattern

**Originating session:** SAG implementation, 2026-06-05.
**Status:** Validated twice in one session; adopted as a project working norm.

---

## The pattern

In any multi-stage build, insert **observable dogfood checkpoints** between the most behaviorally-disruptive stages. Each checkpoint does two things at once:

1. **Verify** that the just-shipped stage works end-to-end from the user's perspective.
2. **Create a deliberate moment of system observability** where the user can name *unprompted* insights about architecture, scope, or possibility.

The second is the high-leverage part. Smoke tests verify; observable checkpoints *expose what the implementer's plan missed*.

---

## Why it works (validated)

The SAG session surfaced two architectural reframes during checkpoints — neither was in the original plan, both shifted the project significantly:

| Checkpoint | User observation | What it became |
|---|---|---|
| A (after Stage 3 auth) | "this is the doorway to runtime frontend for claude-code, do you see the potential?" | §2 of `future-SAG-deepdive.md` — reframed SAG from a workbench feature to a visual runtime layer for any agent system |
| B (after Stage 6 profiles) | "ai-less simple agents... could be something we should add" (hedged) | §2.4 of the deepdive — intelligence-neutrality as a first-class architectural property + §4.6 expanded + Q9/Q10 added |

Without these breaks, the architecture would have shipped ~30% structurally worse. The implementer (Claude) had blind spots in both cases that only became visible when the user watched the system live.

The hedged observation in Checkpoint B is the most instructive case: the user almost didn't share it. Validating it strongly turned out to be one of the most valuable judgment calls of the session.

---

## Checkpoint anatomy

A checkpoint is **not** a smoke test. Smoke tests answer "does it work?"; checkpoints answer "what do you notice now that you can see it?"

A good checkpoint contains:

1. **Concrete dogfood scenarios** — specific actions to run, with expected results.
2. **Reflection prompts** — pre-written questions inviting evaluation of *design assumptions*, not correctness. Examples:
   - "Is this UX shape right, or does it want to be different?"
   - "Anything surprising?"
   - "What is this *not* doing that you wish it did?"
3. **An open invitation** — "tell me anything that felt wrong" alongside the structured prompts.
4. **Explicit pause** — do NOT auto-advance to the next stage. Wait for user input.

The combination matters: concrete scenarios give the user something to do; reflection prompts give them something to evaluate; the open invitation gives them permission to say things that aren't on the rubric.

---

## When to insert them

- **Yes:** between stages that change *visible behavior* — auth landing, transport changing, review semantics shifting, a new UI surface arriving.
- **No:** between pure internal refactors that don't surface in the user's view (a `_emit_event` refactor; a test fixture cleanup).

For SAG specifically: Checkpoint A landed after Stage 3 (auth becomes user-visible the moment `kg_execute.py` needs a key); Checkpoint B after Stage 6 (the Profile dropdown is the first new UI element of the project); Checkpoint C is planned after Stage 8 (command approval is the largest behavioral shift in the project).

---

## When the user names something unprompted

The most valuable signal a checkpoint can produce. When it happens:

1. **Validate strongly, especially if they hedge.** Hedged insights are the ones the plan missed *and* the user almost didn't share — losing them costs the most.
2. **Bake it into the durable doc immediately.** Don't nod and move on. Edit `future-SAG-deepdive.md` (or whatever the project's design memo is) in the same conversation, while the framing is still fresh.
3. **Credit the user in the commit message.** Future-you and future-the-user both want to know whose observation produced the change.

---

## Anti-patterns

- **Framing the checkpoint as a smoke test.** "Verify this works" gets a thumbs-up and moves on. "What do you notice?" surfaces architecture.
- **Auto-advancing through the checkpoint.** Defeats the purpose. The pause IS the value.
- **Skipping checkpoints under time pressure.** Both SAG checkpoints felt like "interruptions" in the moment. They were the most valuable hours of the session.
- **Treating reflection prompts as optional.** Without them, the user defaults to "yeah it works" — which is the floor, not the ceiling, of what they could tell you.

---

## Generalization

This pattern applies beyond SAG. Any project with:
- Multi-stage architectural work
- A user who can *see* the system live (UI, replay, observable telemetry)
- A possibility of architectural reframes the implementer hasn't considered

...benefits from observable checkpoints. They are cheap to insert and high-variance in payoff — most produce useful verification, some produce architectural pivots.

For an LLM implementing the work: this pattern is in persistent memory under `feedback_observable_checkpoints`. Apply it proactively in future projects; do not wait to be asked.
