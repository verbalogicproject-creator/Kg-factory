<!-- last-verified: 2026-06-16 -->
<!-- status: scaffold — source lift pending Stage 1 follow-up commits. Component sections fill in as each subdir lands. -->

# aria-core/ — Voice/Audio/Persona/Knowledge Orchestrator

## Manifest

| Field | Value |
|---|---|
| **Library** | `modules/aria-core/src/` |
| **Purpose** | Voice/audio/persona/knowledge orchestrator. Same engine that ships at aria.verbalogix.com, augmented with a SAG adapter that routes every command through `POST /api/sag/operation`. This is the layer that turns Aria into Atlas. |
| **Framework** | React 19 + TypeScript + Zustand 5 |
| **Entry point** | `AriaCore.ts` orchestrator + `index.ts` barrel exports |
| **External runtime deps** | `zustand`, `@google/genai`, `zod`, `idb` (added to hub/package.json when source lifts) |
| **Hub consumption** | tsconfig path alias `@modules/aria-core` (no npm dep, no symlink) |
| **Stage 1 status** | Scaffold only — ctx docs + alias wiring committed. Source lift in follow-up commits. |

---

## File Tree (target)

```
modules/aria-core/
├── concept.md           # one-line module purpose
├── start-here.md        # routing index (this is the routing entry)
├── aria-core.ctx        # local cluster topology (ctx/1.0 format)
├── aria-core.md         # this file — full node reference with anchors
└── src/
    ├── AriaCore.ts      # orchestrator (lifted from ARIA-Therapeutic, ~339 lines)
    ├── index.ts         # barrel re-exports (~123 lines)
    ├── audio/
    │   ├── index.ts
    │   ├── micCapture.ts
    │   ├── pcmHelpers.ts
    │   └── playbackScheduler.ts
    ├── commands/
    │   ├── builtinCommands.ts
    │   ├── commandRegistry.ts
    │   └── commandRouter.ts
    ├── context/
    │   ├── contextEngine.ts
    │   └── promptBuilder.ts
    ├── devhub/
    │   ├── auditTrail.ts
    │   └── logger.ts
    ├── knowledge/
    │   ├── bm25.ts
    │   ├── config.ts
    │   ├── graphScorer.ts
    │   ├── hashEmbedder.ts
    │   ├── hybridFusion.ts
    │   ├── intentRouter.ts
    │   ├── memoryFusion.ts
    │   ├── memoryParser.ts
    │   ├── queryCache.ts
    │   ├── tokenizer.ts
    │   └── weightProfiles.ts
    ├── persona/
    │   ├── cartridgeLoader.ts
    │   ├── cartridgeSchema.ts
    │   ├── cartridgeTypes.ts
    │   ├── personaLoader.ts
    │   └── personaSchema.ts
    ├── providers/
    │   ├── base.ts
    │   ├── geminiLive.ts
    │   ├── geminiLiveSDK.ts
    │   ├── types.ts
    │   ├── webllm.ts            # NEW (Stage 2)
    │   └── gguf.ts              # NEW (Stage 2)
    ├── state/
    │   ├── ariaStateMachine.ts
    │   ├── kgStore.ts
    │   ├── reportPadStore.ts
    │   ├── sessionStore.ts
    │   ├── sqliteSessionStore.ts
    │   └── suggestionStore.ts
    ├── types/
    │   ├── audio.ts
    │   ├── command.ts
    │   ├── context.ts
    │   ├── index.ts
    │   ├── knowledge.ts
    │   ├── persona.ts
    │   ├── provider.ts
    │   └── state.ts
    └── sag-adapter/             # NEW (Stage 1 mid-commits)
        ├── index.ts             # barrel
        ├── adapter.ts           # routes commands through POST /api/sag/operation
        ├── studio-state.ts      # debounced POST /api/atlas/studio_state
        └── error-reporter.ts    # try/catch → POST /api/atlas/errors
```

---

## Component Index

> Most sections below are placeholders — they fill in as each subdir's source lifts in a Stage 1 follow-up commit. Anchors are stable so cross-references in `start-here.md` and `aria-core.ctx` resolve.

---

<a id="AriaCore"></a>
### AriaCore.ts

**(Lift pending — Stage 1 next commit.)**

Source: `/storage/emulated/0/Download/claude-projects/ARIA-Therapeutic--main/src/lib/aria-core/AriaCore.ts` (339 lines).

Will wire: AriaProvider + CommandRegistry + CommandRouter + ContextEngine + session/reportPad stores. Adds: SagAdapter wrapping the CommandRouter so every FunctionCall routes through `POST /api/sag/operation`.

**Connects to:** `./types/*`, `./commands/*`, `./context/contextEngine`, `./state/sessionStore`, `./state/reportPadStore`, `./sag-adapter/adapter`

---

<a id="audio"></a>
### audio/

**(Lift pending.)** MicCapture (one-way ownership coordination), PlaybackScheduler (base64 PCM playback), pcmHelpers (float↔16-bit PCM, base64 codec).

---

<a id="commands"></a>
### commands/

**(Lift pending.)** CommandRegistry (Map<string, FunctionDeclaration>), CommandRouter (dispatches FunctionCalls), builtinCommands (defaults like `set_status`, `get_state`).

---

<a id="context"></a>
### context/

**(Lift pending.)** ContextEngine (multi-context manager), PromptBuilder (system-prompt assembly from persona + active context + injectors).

---

<a id="providers"></a>
### providers/

**(Lift pending — Gemini Live arrives in Stage 1; WebLLM + GGUF arrive in Stage 2 alongside node-studio's per-node model selector.)**

BaseProvider interface, GeminiLiveProvider (WebSocket adapter with tokenProvider for ephemeral-token refresh), GeminiLiveSDK (@google/genai wrapper). Stage 2 adds: WebLLMProvider (Browser WebGPU local model), GGUFProvider (local llama-server REST adapter).

---

<a id="persona"></a>
### persona/

**(Lift pending.)** personaSchema (Zod for 4D persona: emotional/linguistic/relational/temporal), cartridgeSchema (Zod for cartridges), personaLoader (validation + override merging), cartridgeLoader (loads + validates cartridge JSON).

---

<a id="knowledge"></a>
### knowledge/

**(Lift pending.)** BM25Index, HashEmbedder (deterministic pseudo-embeddings), GraphScorer (topology-aware), HybridFusion (combines BM25 + embeddings + graph via weight profiles), IntentRouter (classifies query → weight profile), QueryCache (LRU + metrics), MemoryFusion (server-side combiner), weightProfiles (QueryIntent enum + INTENT_WEIGHTS).

---

<a id="state"></a>
### state/

**(Lift pending.)** Zustand stores: `useAriaSession`, `useReportPad`, `useSuggestion`, `useKgStore`; `ariaStateMachine` (idle→listening→thinking→speaking transitions); `sessionStore` + `sqliteSessionStore` (idb-backed despite name).

---

<a id="types"></a>
### types/

**(Lift pending.)** Shared type modules: `provider.ts` (AriaProvider, FunctionCall, ProviderEvent), `command.ts` (CommandContext, UICommand), `context.ts` (ContextDefinition, ContextInjector), `persona.ts` (PersonaConfig), `state.ts` (AriaStatus, ARIA_TRANSITIONS), `audio.ts`, `knowledge.ts`.

---

<a id="sag-adapter"></a>
### sag-adapter/  **(NEW — does not exist in ARIA-Therapeutic; the load-bearing addition.)**

**(Build pending — Stage 1 mid-commits.)**

The piece that turns Aria into Atlas. Wraps the CommandRouter so every FunctionCall routes through `POST /api/sag/operation` instead of direct in-process call. This makes every AI action a declared, gated, replayable event.

- `adapter.ts` — wraps `CommandRouter.routeAll(calls, ctx)`; before each handler invocation, POSTs an `operation_call` to `/api/sag/operation` with `target.studio` + `kind` + `payload` + `intent_user/intent_ai`. Backend's existing dispatch validation (Stage 0 v1.2 closure) rejects unregistered studios with HTTP 400. On accept, dispatches the local handler.
- `studio-state.ts` — Zustand subscription to `useAriaSession`; on state change debounce 250ms then POST `/api/atlas/studio_state` with `{ studio_id: 'aria-core', session_id, state_data }`.
- `error-reporter.ts` — try/catch wrapper around each command handler; on throw, POST `/api/atlas/errors` with `{ error_type: 'aria-core.<command_name>.runtime', studio_id: 'aria-core', message, stack_trace, session_id }`. Dedup is handled server-side.

**Connects to:** `../commands/commandRouter`, `../state/sessionStore`. **HTTP:** `/api/sag/operation`, `/api/atlas/studio_state`, `/api/atlas/errors`.

---

<a id="devhub"></a>
### devhub/

**(Lift pending.)** Structured logger with levels + topic filters, auditTrail (wraps command handlers with input/output/duration capture).

---

## External Dependencies Summary

### Stores (Zustand)

| Store | Purpose | Added to hub deps |
|---|---|---|
| `useAriaSession` | Session state: messages, status, transitions | Stage 1 source-lift commit |
| `useReportPad` | Report-pad entries | Same |
| `useSuggestion` | Suggestion entries | Same |
| `useKgStore` | In-memory KG with retrieval | Same |

Runtime dep: `zustand` (add to `hub/package.json` when state/ lifts).

### Provider runtime

Runtime dep: `@google/genai` (add to `hub/package.json` when providers/ lifts; required by GeminiLiveSDK).

### Schema validation

Runtime dep: `zod` (add to `hub/package.json` when persona/ lifts; required by personaSchema + cartridgeSchema).

### Session persistence

Runtime dep: `idb` (add to `hub/package.json` when state/sqliteSessionStore lifts).

### Backend (from hub via fetch / SagClient)

| Endpoint | Method | Router | Purpose |
|---|---|---|---|
| `/api/sag/operation` | POST | sag | sag-adapter wraps every command call |
| `/api/sag/catalog/register` | POST | sag | aria-core bootstrap registers its `kind` set |
| `/api/sag/register_studio` | POST | sag | aria-core bootstrap registers studio_id='aria-core' |
| `/api/atlas/snapshot` | GET | atlas | ContextEngine reads self-state into prompt |
| `/api/atlas/studio_state` | POST | atlas | studio-state pusher (debounced 250ms) |
| `/api/atlas/errors` | POST | atlas | error-reporter |
| `/api/atlas/contexts/*` | POST/GET/DELETE | atlas | chat-track persistence |

---

## Stage 1 commit plan

Approximate order; each verifiable independently. Detailed AC table will land in `docs/plans/checkpoints/CHECKPOINT-B.md` at Stage 1 close.

1. **`chore(aria-core): scaffold module dir + ctx docs + Hub alias`** ← *current commit*
2. `feat(aria-core): lift types/ + index.ts barrel`
3. `feat(aria-core): lift state/ (Zustand stores)` — adds `zustand` to hub/package.json
4. `feat(aria-core): lift commands/ (registry + router + builtins)`
5. `feat(aria-core): lift context/ (engine + promptBuilder)`
6. `feat(aria-core): lift persona/ (schema + loader)` — adds `zod`
7. `feat(aria-core): lift providers/base + geminiLive + geminiLiveSDK` — adds `@google/genai`
8. `feat(aria-core): lift audio/ (mic + playback + pcm helpers)`
9. `feat(aria-core): lift knowledge/ (BM25 + HybridFusion + IntentRouter etc.)`
10. `feat(aria-core): lift devhub/ (logger + auditTrail)`
11. `feat(aria-core): lift AriaCore.ts orchestrator`
12. `feat(aria-core): sag-adapter (Aria → Atlas)`
13. `chore(hub): mount aria-core demo in StudioPane`
14. `docs(checkpoint-b): Stage 1 AC table populated`

Each commit ends with `cd hub && npx tsc -p tsconfig.app.json --noEmit && npm run build` clean and `./test_backend.sh` green.

---

## Plan reference

- Strategic lock: `~/.claude/plans/polymorphic-finding-hamming.md` — Atlas Canonical Substrate Build Plan
- Predecessor: `docs/plans/checkpoints/CHECKPOINT-A.md` — Stage 0 close
- Reference: `~/atlas-gemini/Atlas-Aria-integration.md` — the Jarvis singleton + kill-switch pattern (read once at AriaCore.ts lift)
