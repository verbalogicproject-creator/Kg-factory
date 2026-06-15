// modules/aria-core — public barrel.
// Lifted from ARIA-Therapeutic 2026-06-16 (Stage 1). The orchestrator is
// AriaCore; the sag-adapter (load-bearing Aria → Atlas addition) ships in
// the next commit.
//
// Consumers import via `@modules/aria-core` (alias wired in
// hub/tsconfig.app.json and hub/vite.config.ts).

// Orchestrator — lifted 2026-06-16 (commit 11 of Stage 1)
export { AriaCore } from "./AriaCore"
export type {
  AriaCoreConfig,
  ReportPadAdapter,
} from "./AriaCore"

// SAG adapter — the load-bearing Aria → Atlas addition (commit 12 of Stage 1).
// SagAwareCommandRouter wraps CommandRouter so every FunctionCall routes
// through POST /api/sag/operation; StudioStatePusher pushes session-state
// snapshots to /api/atlas/studio_state; bootstrap registers kinds + studio
// on first mount.
export {
  // types
  AriaCoreEmitter,
  SagAwareCommandRouter,
  StudioStatePusher,
  bootstrapAriaCore,
  // manifest
  STUDIO_ID as ARIA_CORE_STUDIO_ID,
  STUDIO_NAMESPACE as ARIA_CORE_STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME as ARIA_CORE_STUDIO_DISPLAY_NAME,
  ARIA_CORE_KINDS,
  manifest as ariaCoreManifest,
} from "./sag-adapter"
export type {
  SagClient,
  SagEmitOptions,
  SagEmittedEvent,
  SagRouterOptions,
  StudioStatePusherOptions,
  BootstrapResult,
  AriaCoreKind,
} from "./sag-adapter"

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

// State — lifted 2026-06-16 (commit 3 of Stage 1; kgStore deferred until knowledge/ + persona/ land)
export {
  canTransition,
  transition,
  validNextStates,
  isActive,
  isListening,
} from "./state/ariaStateMachine"

export { useAriaSession } from "./state/sessionStore"

export { useReportPad } from "./state/reportPadStore"
export type { EntryType, ReportEntry } from "./state/reportPadStore"

export { useAriaSuggestion } from "./state/suggestionStore"
export type { GhostSection } from "./state/suggestionStore"

export { SqliteSessionStore } from "./state/sqliteSessionStore"
export type {
  MessageRole,
  MessageRow,
  SessionRow,
  SessionAdapter,
} from "./state/sqliteSessionStore"

// Commands — lifted 2026-06-16 (commit 4 of Stage 1)
export { CommandRegistry } from "./commands/commandRegistry"
export { CommandRouter } from "./commands/commandRouter"
export type { RouterCallbacks } from "./commands/commandRouter"
export { createBuiltinCommands, BUILTIN_COMMANDS } from "./commands/builtinCommands"

// Context — lifted 2026-06-16 (commit 5 of Stage 1)
export { ContextEngine } from "./context/contextEngine"
export { PromptBuilder } from "./context/promptBuilder"

// Persona — lifted 2026-06-16 (commit 6 of Stage 1)
export { personaSchema } from "./persona/personaSchema"
export { loadPersona, mergePersonaOverrides } from "./persona/personaLoader"
export { cartridgeSchema } from "./persona/cartridgeSchema"
export type { AriaPersonaJSON } from "./persona/cartridgeTypes"
export {
  validateCartridge,
  personaFromCartridge,
  enabledTools,
} from "./persona/cartridgeLoader"

// Providers — lifted 2026-06-16 (commit 7 of Stage 1)
export { BaseProvider } from "./providers/base"
export { GeminiLiveProvider } from "./providers/geminiLive"
export type { GeminiLiveConfig } from "./providers/geminiLive"

// Audio — lifted 2026-06-16 (commit 8 of Stage 1)
export {
  floatTo16BitPCM,
  toBase64,
  fromBase64,
  encodeAudioChunk,
  decodeAudioChunk,
} from "./audio/pcmHelpers"
export { PlaybackScheduler } from "./audio/playbackScheduler"
export type { PlaybackCallbacks } from "./audio/playbackScheduler"
export { MicCapture } from "./audio/micCapture"
export type { AudioChunkHandler } from "./audio/micCapture"

// Knowledge — lifted 2026-06-16 (commit 9 of Stage 1)
export { defaultRetrievalConfig } from "./knowledge/config"
export { tokenizeAndFilter } from "./knowledge/tokenizer"
export { BM25Index } from "./knowledge/bm25"
export { HashEmbedder } from "./knowledge/hashEmbedder"
export { GraphScorer } from "./knowledge/graphScorer"
export { HybridFusion } from "./knowledge/hybridFusion"
export { QueryIntent, getWeights, INTENT_WEIGHTS } from "./knowledge/weightProfiles"
export type { WeightProfile } from "./knowledge/weightProfiles"
export { IntentRouter } from "./knowledge/intentRouter"
export { QueryCache } from "./knowledge/queryCache"
export type { CacheMetrics } from "./knowledge/queryCache"
export { MemoryFusion } from "./knowledge/memoryFusion"
export { parseMarkdownContent, parseMarkdownSections } from "./knowledge/memoryParser"

// kgStore — deferred from commit 3 until knowledge/ + persona/ landed
export { KGStore } from "./state/kgStore"
export type {
  KGNodeRow,
  KGEdgeRow,
  KGAdapter,
} from "./state/kgStore"

// DevHub — lifted 2026-06-16 (commit 10 of Stage 1)
export { RingBufferLogger } from "./devhub/logger"
export type { LogSourceConfig, GenericLogEntry } from "./devhub/logger"
export { CommandAuditTrail } from "./devhub/auditTrail"
export type { AuditRecord } from "./devhub/auditTrail"

