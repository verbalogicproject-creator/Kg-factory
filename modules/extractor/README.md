# Extractor — Declarum substrate enrichment from existing artifacts

**Module type:** Python batch CLI. **NOT** a runtime Hub studio. Deliberate precedent break from kg-factory's TS-only `modules/` convention — see `docs/plans/build-plan-extractor-2026-06-21.md` §3.1.

## What it does

Walks allowlisted projects + reads existing artifacts (markdown plans, YAML handoffs, git commit history, Claude Code transcripts) → emits **pure-declared** Declarum events to `~/glassbox-os/.glassbox/events.db`.

Pure-declared = every event traces to a literal source quote. No inference. No synthesis.

## Run

```sh
cd ~/kg-factory/modules/extractor
python cli.py register              # Stage A: register 4 studios + 11 kinds in the catalog
python cli.py stats                 # show extractor's state DB summary
python cli.py run                   # all 4 studios (Stages B-E)
python cli.py run --studio=plan     # one studio
```

## Output

- Events → `~/glassbox-os/.glassbox/events.db` (the Declarum substrate; shared with other studios)
- State → `~/glassbox-os/.glassbox/extractor-state.db` (this module's own bookkeeping)

## Source locks

All 8 structural decisions locked in `~/eyal-stack/merge-context-2026-06-21.md` §9. The build plan that translates those locks into stages is at `~/kg-factory/docs/plans/build-plan-extractor-2026-06-21.md`. Both are required reading before contributing.

## Layout

```
extractor/
├── cli.py                       # entrypoint
├── config.py                    # paths, allowlist, defaults
├── register_all_kinds.py        # Stage A: bulk catalog registration
├── core/                        # shared infrastructure
│   ├── state.py                 # extractor-state.db CRUD (sha tracking)
│   ├── emitter.py               # wraps declarum.record_event with extractor metadata
│   └── allowlist.py             # path-matching policy (transcripts only)
└── studios/                     # one micro-studio per source type
    ├── git/manifest.py          # 2 kinds
    ├── plan/manifest.py         # 3 kinds
    ├── handoff/manifest.py      # 3 kinds
    └── transcript/manifest.py   # 3 kinds
```

Studio-of-studios pattern applied internally: each source type owns its own micro-studio with `manifest.py`. Stages B–E add `parser.py` + `extractor.py` per studio.

## Stop-condition

See `~/kg-factory/docs/plans/build-plan-extractor-2026-06-21.md` §11.
