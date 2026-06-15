<!-- last-verified: 2026-06-16 -->
> Parent: [../main-concept.md](../main-concept.md)
> Repo entry: [../../CLAUDE.md](../../CLAUDE.md)

# aria-core — Start Here

> Read this first. Drill into [aria-core.ctx](aria-core.ctx) for local topology, [aria-core.md](aria-core.md) only for the component you need.

aria-core is the voice/audio/persona/knowledge orchestrator. It lifts the production-validated `src/lib/aria-core/` from ARIA-Therapeutic (live at aria.verbalogix.com) and augments it with a SAG adapter that routes every command through `POST /api/sag/operation`. This is the layer that turns **Aria** into **Atlas**: same engine, equipped with the map.

## Status

| Stage | What | When |
|---|---|---|
| **Scaffold** | This file + ctx + alias wiring in hub/tsconfig + vite.config | 2026-06-16 (current commit) |
| Source lift | 47 .ts files from ARIA-Therapeutic into `src/` | Stage 1 follow-up commits |
| sag-adapter | Routes commands through `POST /api/sag/operation` | Stage 1 follow-up commits |
| Mount in Hub | StudioPane / direct import wiring | Stage 1 follow-up commits |
| Exit gate | `docs/plans/checkpoints/CHECKPOINT-B.md` | Stage 1 close |

## Component Index (target — fills in as source lifts)

| Component | What it will be | aria-core.md anchor | aria-core.ctx node |
|---|---|---|---|
| **AriaCore** | Orchestrator: provider + registry + engine + router + stores | [AriaCore](aria-core.md#AriaCore) | AriaCore |
| **audio/** | Gemini Live audio path (MicCapture + PlaybackScheduler + pcmHelpers) | [audio](aria-core.md#audio) | audio dir |
| **commands/** | CommandRegistry + CommandRouter + builtinCommands | [commands](aria-core.md#commands) | commands dir |
| **context/** | ContextEngine + PromptBuilder | [context](aria-core.md#context) | context dir |
| **devhub/** | Logger + audit trail | [devhub](aria-core.md#devhub) | devhub dir |
| **knowledge/** | BM25 + GraphScorer + HybridFusion + IntentRouter + QueryCache + MemoryFusion | [knowledge](aria-core.md#knowledge) | knowledge dir |
| **persona/** | Persona schema + cartridge loader (4D persona) | [persona](aria-core.md#persona) | persona dir |
| **providers/** | BaseProvider + GeminiLiveProvider + GeminiLiveSDK + (NEW) WebLLM + GGUF | [providers](aria-core.md#providers) | providers dir |
| **state/** | Zustand stores: session, reportPad, suggestion, kg, ariaStateMachine, sqliteSessionStore | [state](aria-core.md#state) | state dir |
| **types/** | Shared types: audio, command, context, knowledge, persona, provider, state | [types](aria-core.md#types) | types dir |
| **sag-adapter/** | NEW: routes commands through `POST /api/sag/operation`; replaces direct-call paths | [sag-adapter](aria-core.md#sag-adapter) | sag-adapter dir |

## Hub integration

The Hub consumes aria-core via the tsconfig path alias `@modules/aria-core` (no npm dep, no symlink — same model as `@modules/node-studio`).

```ts
import { AriaCore, GeminiLiveProvider, loadPersona } from "@modules/aria-core"
```

Alias wired in `hub/tsconfig.app.json` paths + include and `hub/vite.config.ts` resolve.alias.

## Backend Counterpart

> aria-core's sag-adapter calls the existing `/api/sag/*` and `/api/atlas/*` endpoints. No new backend endpoints required for Stage 1 (the awareness backend shipped in Stage 0 already covers contexts, snapshot, errors, studio_state).

| Router | What aria-core uses it for | Entry point |
|---|---|---|
| **sag** | `POST /api/sag/operation` — every aria-core command routes through this; `POST /api/sag/catalog/register` for kinds; `POST /api/sag/register_studio` for studio lifecycle | `backend/main.py` `/api/sag/*` |
| **atlas** | `GET /api/atlas/snapshot` — read self-state into prompt; `POST /api/atlas/contexts/*` — chat track persistence; `POST /api/atlas/studio_state` — push state snapshots; `POST /api/atlas/errors` — error reporting | `backend/main.py` `/api/atlas/*` |

## Provenance

- Source: `/storage/emulated/0/Download/claude-projects/ARIA-Therapeutic--main/src/lib/aria-core/`
- 47 .ts files, ~462 lines in `AriaCore.ts` + `index.ts`, fully relative imports (no `@/` aliases to rewrite)
- "use client" Next.js directive present in some files — no-op in Vite
- External runtime deps required when source lifts: `zustand`, `@google/genai`, `zod`, `idb` (for sqliteSessionStore)

## Plan reference

[docs/plans (checkpoints) — Atlas canonical substrate](../../docs/plans/) — Stage 1 follow-up commits lift the source and add the sag-adapter. CHECKPOINT-B.md gates Stage 1 close.
