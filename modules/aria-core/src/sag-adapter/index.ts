/**
 * sag-adapter — the load-bearing addition that turns Aria into Atlas.
 *
 * Every aria-core command routes through POST /api/sag/operation; every
 * status change pushes a snapshot to /api/atlas/studio_state; every runtime
 * failure records to /api/atlas/errors. The wrapped CommandRouter preserves
 * Aria's existing in-process dispatch behavior — this layer is observation
 * + declaration, not interception.
 *
 * Public surface:
 *   - SagClient (interface the Hub implements)
 *   - AriaCoreEmitter (binds session_id once)
 *   - SagAwareCommandRouter (wraps CommandRouter)
 *   - StudioStatePusher (debounced session-state push)
 *   - bootstrapAriaCore (registers kinds + studio on first mount)
 *   - manifest constants (STUDIO_ID, ARIA_CORE_KINDS, …)
 */

export type {
  SagClient,
  SagEmitOptions,
  SagEmittedEvent,
} from "./types"

export {
  STUDIO_ID,
  STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME,
  ARIA_CORE_KINDS,
  manifest,
} from "./manifest"
export type { AriaCoreKind } from "./manifest"

export { AriaCoreEmitter } from "./emitter"

export { SagAwareCommandRouter } from "./sag-router"
export type { SagRouterOptions } from "./sag-router"

export { StudioStatePusher } from "./studio-state-pusher"
export type { StudioStatePusherOptions } from "./studio-state-pusher"

export { bootstrapAriaCore } from "./bootstrap"
export type { BootstrapResult } from "./bootstrap"
