<!-- last-verified: 2026-06-16 -->
> Parent: [../main-concept.md](../main-concept.md)
> Repo entry: [../../CLAUDE.md](../../CLAUDE.md)

# agentic-studio — Start Here

> Read this first. Drill into [agentic-studio.ctx](agentic-studio.ctx) for local topology, [agentic-studio.md](agentic-studio.md) only for the component you need.

`agentic-studio` is the Atlas studio that visualizes existing `.nof.md` workflow definitions as node-edge graphs on a node-studio-style canvas. Reads workflows via the existing `nof_parser.py` (already in this folder) and renders nodes (agents / models / prompts) + edges (sequential / conditional / parallel).

Per `modules/main-concept.md`: every studio outputs either a file or a node. agentic-studio's planned output: round-trip `.nof.md` ↔ visual edit. Stage 5 ships the read-only viz first; editing + write-back arrives when Stage 2's per-node model selector + library vocabulary land.

## Status

| Stage | What | When |
|---|---|---|
| **Pre-existing** | `nof_parser.py` (340 lines, NOFParser.parse / parse_file / to_nof / validate) + `NOF-FORMAT-SPEC.md` + `NOF-CASCADE-DIALECT.md` | shipped before Stage 5 — kept as-is |
| **Scaffold** | This file + ctx + Hub alias | 2026-06-16 (current commit) |
| Backend workflow discovery + `/api/agentic/workflows/{id}/graph` | New endpoints expose nof_parser output | Stage 5 follow-up commits |
| Frontend manifest + SAG bootstrap | Studio registers `agentic_studio` namespace with 6 kinds | Stage 5 follow-up commits |
| Workflow canvas (read-only) | React Flow renderer with model-coded node colors + edge_type-coded edges | Stage 5 follow-up commits |
| File picker + studio root | Lists discovered .nof.md files, on-select renders | Stage 5 follow-up commits |
| Hub mount via StudioPane | `studio_id === 'agentic_studio'` branch | Stage 5 follow-up commits |
| Exit gate | `docs/plans/checkpoints/CHECKPOINT-F.md` | Stage 5 close |

**Out of Stage 5 scope (waits for Stage 2):**
- Per-node model selector (3-tier Gemini/WebLLM/GGUF)
- In-node chat (inline agent invocation)
- Editing / write-back of `.nof.md` (Stage 5b — visual graph → `to_nof()` → file write)
- Atlas-gemini library vocabulary (17-node Agentic / Routing / Visual RAG categories)

## Component Index (target — fills in as code lands)

| Component | What it will be | agentic-studio.md anchor |
|---|---|---|
| **nof_parser.py** | Existing Python parser — kept as-is, exposed via new backend endpoints | [nof-parser](agentic-studio.md#nof-parser) |
| **NOF-FORMAT-SPEC.md** | Format reference; not loaded by code | [nof-format-spec](agentic-studio.md#nof-format-spec) |
| **NOF-CASCADE-DIALECT.md** | Dialect notes; not loaded by code | [nof-cascade-dialect](agentic-studio.md#nof-cascade-dialect) |
| **manifest** | SAG kinds + studio identity (`agentic_studio` namespace) | [manifest](agentic-studio.md#manifest) |
| **sag-adapter/** | Mirrors node-studio + aria-core + rag-graph-pipeline patterns | [sag-adapter](agentic-studio.md#sag-adapter) |
| **api/** | Typed wrappers around `GET /api/agentic/workflows` + `/{id}/graph` | [api](agentic-studio.md#api) |
| **canvas/** | React Flow read-only viz: model-colored agent nodes + typed edges | [canvas](agentic-studio.md#canvas) |
| **file-picker/** | Lists discovered .nof.md, highlights valid ones | [file-picker](agentic-studio.md#file-picker) |
| **studio.tsx** | Root: bootstrap, file picker, canvas mount, lifecycle SAG emits | [studio](agentic-studio.md#studio) |

## Hub integration

Consumed via the tsconfig path alias `@modules/agentic-studio` (same model as `@modules/node-studio`, `@modules/aria-core`, `@modules/rag-graph-pipeline`).

```ts
import { AgenticStudio, bootstrapAgenticStudio } from "@modules/agentic-studio"
```

## Backend Counterpart

| Router | What agentic-studio uses it for | Entry point |
|---|---|---|
| **agentic** (NEW in Stage 5) | `GET /api/agentic/workflows` (discovery) + `GET /api/agentic/workflows/{id}/graph` (parse) | `backend/main.py` `/api/agentic/*` + `backend/agentic_studio.py` (new helper module wrapping nof_parser.py) |
| **sag** | `POST /api/sag/operation` for every emit; bootstrap registers kinds + studio | `backend/main.py` `/api/sag/*` |
| **atlas** | `POST /api/atlas/studio_state` + `POST /api/atlas/errors` | `backend/main.py` `/api/atlas/*` |

## Aria-core touches: minimal

Stage 5 inherits the Stage 4 posture — uses node-studio's canvas patterns + the SAG protocol directly. No aria-core handlers wired. Aria-core integration (e.g. "summarize this workflow's intent" voice command) deferred to a later stage.

## Plan reference

[docs/plans/atlas-build-tracker.md](../../docs/plans/atlas-build-tracker.md) — Task #5. Strategic-plan reference: `~/.claude/plans/polymorphic-finding-hamming.md`.
