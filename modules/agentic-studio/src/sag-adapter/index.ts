/**
 * sag-adapter — agentic-studio's SAG protocol surface.
 *
 * Mirrors the shape of node-studio's, aria-core's, and rag-graph-pipeline's
 * sag-adapters byte-for-byte modulo namespace.
 */

export type { SagClient, SagEmitOptions, SagEmittedEvent } from "./types"

export {
  STUDIO_ID,
  STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME,
  AGENTIC_STUDIO_KINDS,
  manifest,
} from "./manifest"
export type { AgenticStudioKind } from "./manifest"

export { AgenticStudioEmitter } from "./emitter"

export { bootstrapAgenticStudio } from "./bootstrap"
export type { BootstrapResult } from "./bootstrap"
