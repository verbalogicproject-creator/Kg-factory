<!-- last-verified: 2026-06-18 -->
> Parent: [docs/plans/checkpoints/](.) · Closes: SESSION 3 of the formalization arc

# CHECKPOINT-I — SESSION 3 closeout

```yaml
ai_card:
  id: checkpoint-i
  kind: stage-closeout
  status: provisional (awaiting user §2-§6 fill)
  closes: SESSION 3 — Roadmap + Rename
  artifact_root: ~/declarum-substrate/ (renamed from ~/sag-substrate/)
  related:
    - docs/methodology/sag-roadmap-and-rename.md (Session 3 paper)
    - docs/methodology/sag-core-extraction.md (Session 2 paper)
    - docs/methodology/sag-substrate-methodology.md (Session 1 paper)
    - docs/research/sag-rename-tm-sector-check-2026-06-18.md (name verification)
    - docs/research/sag-strategy-monetization-ip-2026-06-18.md
    - docs/research/sag-israel-innovation-authority-funding-2026-06-18.md
    - docs/research/sag-pain-point-validation-2026-06-18.md
    - docs/research/how-to-address-weaknesses.md
```

## §1 — Acceptance criteria table

| AC | Subject | Status | Evidence |
|---|---|---|---|
| AC-S3-01 | Name locked after evidence-based sector check | PASS | Sonnet sector-check at `docs/research/sag-rename-tm-sector-check-2026-06-18.md` returned 2026-06-18; Declarum CLEAR (no software/AI/dev-tooling conflict), SAGE blocked by Sage Intacct + Rubrik SAGE. Architect selected Declarum |
| AC-S3-02 | Soft-rename scope honored | PASS | `~/declarum-substrate/` renamed; kg-factory `backend/sag.py` + Sessions 1+2 papers + `sag.*` namespace identifier preserved |
| AC-S3-03 | Substrate repo file rename applied cleanly | PASS | `find ~/declarum-substrate -name "*sag*"` returns 0 unexpected matches; remaining `sag` references are namespace-string preservation per design |
| AC-S3-04 | Python package smoke-tested under new name | PASS | `pip install -e .` → `declarum-substrate-1.0.0a1`; `python -m declarum.transport` starts; `/healthz` returns `declarum-protocol/1.0`; catalog returns 18 kinds |
| AC-S3-05 | TypeScript client recompiles under new name | PASS | `npx tsc -p tsconfig.json` exit 0 in `~/declarum-substrate/typescript/declarum-client/`; dist regenerated |
| AC-S3-06 | Session 3 paper exists with two-section structure | PASS | `docs/methodology/sag-roadmap-and-rename.md`; PART 1 briefing + PART 2 canonical paper; banner-separated |
| AC-S3-07 | §4 v0.1 protocol roadmap covers 5 WITH-EXTENSION items | PASS | §4.1 (file.* kinds), §4.2 (subagent role), §4.3 (prerequisites), §4.4 (intent-scoped approval), §4.5 (legacy schema backfill); each has rationale + AC + effort |
| AC-S3-08 | §5 public release path includes Anthropic angle | PASS | §5.3 names Humanloop precedent + Anthropic application sequence + the Show HN gating condition |
| AC-S3-09 | §6 license commit identifies recommendation + boundary | PASS | FSL-2.0 per Sonnet's report; commercial-use boundary defined; spec recommended for CC0 |
| AC-S3-10 | §7 trademark filing path documented | PASS | ILPO Class 9 + 42 + ~NIS 800-1,200 + trade-secret discipline on catalog schema |
| AC-S3-11 | §8 Tnufa application timeline + budget | PASS | 60-90 day timeline + permissible budget categories + incorporation guidance + verification flag |
| AC-S3-12 | Hedge 3 (external reproduction) carries through all public-release items | PASS | §5, §6, §7, §8 all gate on or reference Hedge 3 explicitly |
| AC-S3-13 | Memory updated with Declarum lock + Session 3 deliverables | PENDING | To be done after this checkpoint commits |
| AC-S3-14 | This CHECKPOINT-I exists with AC table populated | PASS | This document |
| AC-S3-15 | Hedged-insight surface populated | OPEN (USER) | See §4 below |
| AC-S3-16 | Next-stage gate decision recorded | OPEN (USER) | See §6 below |

**Pass count:** 12 PASS + 1 PENDING (memory update, mechanical) + 2 OPEN (user-side) = 14/16 (with pending = 15/16).

## §2 — Manual exercise script (user-filled)

5-minute walkthrough to verify the rename + roadmap before unlocking the post-Session-3 phase:

1. `ls ~/declarum-substrate/` — confirm structure.
2. `cat ~/declarum-substrate/README.md` — confirm Declarum branding.
3. `python3 -m declarum.transport --db /tmp/test.db --port 8001` — confirm server starts; verify `/healthz` returns `declarum-protocol/1.0`.
4. Open `docs/methodology/sag-roadmap-and-rename.md` — read §2 (rename rationale) + §4 (v0.1 roadmap).
5. Open `docs/research/sag-rename-tm-sector-check-2026-06-18.md` — read the executive recommendation.
6. **Decision:** do the 15-minute manual OEPM/EUIPO string check Sonnet recommended before ILPO trademark filing.

**Architect notes:**

> _(empty — to be filled by Eyal)_

## §3 — Reflection prompts (user-filled)

- Does "Declarum" feel right as you read it aloud and write it in conversation?
- Of the four roadmap strands (v0.1 protocol / public release + Anthropic / license + trademark / Tnufa), which feels most urgent? Which most uncertain?
- The soft-rename scope keeps kg-factory under "SAG" — does that match your intent, or do you want a fuller migration after a few weeks?
- The Sonnet reports gave you concrete next steps. What surprised you in their findings?

> _(empty — to be filled by Eyal)_

## §4 — Hedged insights surface (user-filled, LOAD-BEARING)

Per `feedback_observable_checkpoints.md` — hedged user observations are the highest-leverage architectural reframes.

> _(empty — to be filled by Eyal)_

## §5 — Plan revisions captured

Deltas between the SESSION 3 plan and what shipped:

- **Name decision deferred to Sonnet evidence.** The plan initially had Declarum as the recommended name; the architect flagged the Spain conflict, which forced a Sonnet sector-check pass. Verdict: Declarum cleared, SAGE blocked. The verdict re-confirmed the original recommendation through evidence rather than overriding it.
- **Soft-rename scope chosen over full migration.** The architect's "minimal until im positive about the name" stance translated to: substrate repo only gets renamed; kg-factory + Sessions 1+2 papers stay under SAG. Net effect: cleaner provenance, lower risk of breaking the operational kg-factory backend.
- **Protocol namespace `sag.*` preserved by design.** The reserved namespace string in the catalog stays as `sag.*` because (a) kg-factory's running substrate depends on it, (b) renaming would force a v2.0 protocol bump, (c) the Declarum name applies to the *project*, not the *namespace identifier*. Documented in the spec + the rename §3 table.
- **Sessions 1 + 2 papers retain "SAG" without retroactive edit.** A one-paragraph naming-note may be added to each as a separate small commit, but the body text stays under the historical name.

## §6 — Next-stage gate (user decision)

SESSION 3 closes when §2, §3, §4, §6 are filled.

After SESSION 3 closes, the post-formalization queue:

- **Cycle 5.5 Step 7 — Export round-trip button in agentic-studio.** Code work in kg-factory's frontend + backend endpoint addition. Not done in Session 3 due to depth + remaining cycle scope; ready for the next session.
- **Cycle 5.5 Step 8 — CHECKPOINT-G closeout.** Short doc; pending Step 7 evidence.
- **The two Sonnet reports await Eyal discussion.** Eyal explicitly named this as the next conversation: monetization options + the Anthropic angle.
- **15-minute manual OEPM/EUIPO Declarum check** before trademark filing.
- **Show HN post drafting** — first concrete public-release action, gated on Eyal's commit.
- **Tnufa application timeline starts** when the architect decides to begin the 60-90 day path.

**Architect decision:**

> _(empty — to be filled by Eyal)_

---

## Provenance

Written 2026-06-18 after Sonnet's name sector-check returned and the architect picked Declarum. All AC verification performed during the session; user-side sections await fill. The soft-rename scope was honored throughout; kg-factory remains under "SAG" vocabulary; the `sag.*` reserved namespace identifier remains in the protocol by design.
