// modules/aria-core — Stage 1 lift in progress.
// See modules/aria-core/aria-core.md §"Stage 1 commit plan" for the sequence.
// Each subdir is exposed here as it lifts; consumers import via `@modules/aria-core`.

// Types — lifted 2026-06-16 (commit 2 of Stage 1)
export type {
  AriaProvider,
  AriaProviderConfig,
  FunctionDeclaration,
  FunctionParameters,
  FunctionParameterProperty,
  FunctionCall,
  ProviderEvent,
  ProviderEventHandler,
} from "./types/provider"

export type {
  CommandHandler,
  CommandContext,
  CommandResult,
  CommandResultType,
  UICommand,
} from "./types/command"

export type {
  PersonaConfig,
  VoiceConfig,
  ResponseStyle,
  ChangelogEntry,
  GreetingMap,
  SilenceLevel,
} from "./types/persona"

export type {
  ContextDefinition,
  ContextInjector,
} from "./types/context"

export type {
  KnowledgeNode,
  KnowledgeEdge,
  RetrievalResult,
  RetrievalConfig,
  MemoryChunk,
  KnowledgeSource,
} from "./types/knowledge"

export type {
  AriaStatus,
  AriaSessionState,
} from "./types/state"
export { ARIA_TRANSITIONS } from "./types/state"

export type {
  AudioConfig,
  AudioConstraints,
} from "./types/audio"
export { DEFAULT_AUDIO_CONFIG } from "./types/audio"

// Stage-1 scaffold marker — remove when AriaCore.ts lifts in commit 11.
export const ARIA_CORE_SCAFFOLD = "stage-1-types-lifted-2026-06-16" as const
