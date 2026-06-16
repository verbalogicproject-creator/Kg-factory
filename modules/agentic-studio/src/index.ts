// modules/agentic-studio — public barrel.
// Stage 5 (in progress) — scaffold + sag-adapter shipped; canvas + file
// picker + studio root land in commits 4-6. See agentic-studio.md
// §"Stage 5 commit plan" for the sequence.

// SAG adapter — commit 3
export {
  AgenticStudioEmitter,
  bootstrapAgenticStudio,
  STUDIO_ID as AGENTIC_STUDIO_STUDIO_ID,
  STUDIO_NAMESPACE as AGENTIC_STUDIO_STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME as AGENTIC_STUDIO_STUDIO_DISPLAY_NAME,
  AGENTIC_STUDIO_KINDS,
  manifest as agenticStudioManifest,
} from "./sag-adapter"
export type {
  SagClient,
  SagEmitOptions,
  SagEmittedEvent,
  BootstrapResult,
  AgenticStudioKind,
} from "./sag-adapter"

// Stage-5 scaffold marker — remove when studio.tsx lands in commit 5.
export const AGENTIC_STUDIO_SCAFFOLD = "stage-5-sag-adapter-lifted-2026-06-16" as const
