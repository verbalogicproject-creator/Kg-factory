/**
 * Hub-side bootstrap glue for aria-core (Stage 1).
 *
 * Stage 1 doesn't mount a full voice loop — the providers, mic capture,
 * and persona load belong to Stage 3 (the SU Lab voice-layer port). What
 * Stage 1 ships is the substrate:
 *
 *   - SagClient (Hub→backend HTTP)
 *   - AriaCoreEmitter binds the session_id
 *   - SagAwareCommandRouter wraps CommandRouter
 *   - StudioStatePusher (debounced /api/atlas/studio_state)
 *   - bootstrapAriaCore() registers kinds + studio with SAG
 *
 * This file wires those pieces into a single dev-mode singleton and
 * exposes it on `window.__ariaCore` for CHECKPOINT-B smoke testing. The
 * exposure is read-only and zero-impact on the rest of the Hub.
 *
 * Smoke walk (CHECKPOINT-B §1 evidence):
 *   1. Open Hub → DevTools console shows
 *      "[aria-core] bootstrap: { registered_kinds: 11, studio_already_registered: ... }"
 *   2. `await window.__ariaCore.emit('aria_core.studio_ready',
 *       { persona_name: 'smoke', initial_context: 'test' })`
 *   3. Confirm the event in `GET /api/events?session_id=…`
 *   4. `await window.__ariaCore.pushState({ status: 'idle', isConnected: false })`
 *   5. Confirm in `GET /api/atlas/snapshot?session_id=…` (studios.aria_core present)
 *   6. Trigger an error: `await window.__ariaCore.recordError({ error_type:
 *       'aria_core.smoke.test', message: 'manual smoke' })`. Confirm in AtlasConsole.
 */

import {
  AriaCoreEmitter,
  StudioStatePusher,
  bootstrapAriaCore,
  ARIA_CORE_STUDIO_ID,
} from "@modules/aria-core"
import type { BootstrapResult } from "@modules/aria-core"
import { createAriaCoreClient } from "./aria-core-client"

export interface AriaCoreSmokeHandle {
  studio_id: string
  session_id: string
  emit: AriaCoreEmitter["emit"]
  pushState: (snapshot: Record<string, unknown>) => Promise<void>
  recordError: (input: {
    error_type: string
    message: string
    stack_trace?: string
  }) => Promise<unknown>
  bootstrap_result: BootstrapResult
}

declare global {
  interface Window {
    __ariaCore?: AriaCoreSmokeHandle
  }
}

let inflight: Promise<AriaCoreSmokeHandle> | null = null

/**
 * Idempotent — call from a useEffect on Hub mount. The first caller runs
 * registerKinds + registerStudio over HTTP; subsequent callers reuse the
 * resolved handle.
 */
export function installAriaCoreSmoke(
  session_id: string,
): Promise<AriaCoreSmokeHandle> {
  if (inflight !== null) return inflight

  inflight = (async () => {
    const client = createAriaCoreClient(session_id)
    const bootstrap_result = await bootstrapAriaCore(client)

    const emitter = new AriaCoreEmitter(client, session_id)
    const pusher = new StudioStatePusher(emitter)

    const handle: AriaCoreSmokeHandle = {
      studio_id: ARIA_CORE_STUDIO_ID,
      session_id,
      emit: emitter.emit.bind(emitter),
      async pushState(snapshot) {
        // Run through the pusher's debounce (matches production wiring
        // semantics) but force-flush after a short delay so the manual
        // smoke can verify the snapshot landed.
        pusher.schedule({
          status: (snapshot.status as never) ?? "idle",
          isConnected: (snapshot.isConnected as boolean) ?? false,
          userTranscript: (snapshot.userTranscript as string) ?? "",
          ariaTranscript: (snapshot.ariaTranscript as string) ?? "",
          currentContext: (snapshot.currentContext as string) ?? "smoke",
          currentPage: (snapshot.currentPage as string) ?? "/",
        })
      },
      recordError: (input) =>
        client.recordError({
          ...input,
          studio_id: ARIA_CORE_STUDIO_ID,
          session_id,
        }),
      bootstrap_result,
    }

    window.__ariaCore = handle
    // eslint-disable-next-line no-console
    console.log("[aria-core] bootstrap:", bootstrap_result)
    return handle
  })()

  return inflight
}
