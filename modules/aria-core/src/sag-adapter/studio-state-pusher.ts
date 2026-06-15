/**
 * StudioStatePusher — pushes Aria's session state to /api/atlas/studio_state.
 *
 * Mirrors node-studio's state-push pattern (250ms debounce, fire-and-forget,
 * studio_id-scoped). The Hub's AtlasConsole / snapshot endpoint reads from
 * sag_studio_states and sees aria-core's current view (active status, last
 * transcripts, active context, connected state).
 *
 * Lifecycle: AriaCoreEmitter passes the SagClient; AriaCore subscribes the
 * pusher to useAriaSession at construction time and unsubscribes on
 * disconnect. The pusher is fire-and-forget — a network failure logs and
 * continues so the voice loop is not blocked.
 */

import type { AriaCoreEmitter } from "./emitter"
import type { AriaSessionState } from "../types/state"

export interface StudioStatePusherOptions {
  studio_id?: string
  debounce_ms?: number
}

export class StudioStatePusher {
  private emitter: AriaCoreEmitter
  private studio_id: string
  private debounce_ms: number
  private timer: ReturnType<typeof setTimeout> | null = null
  private last_snapshot: Record<string, unknown> | null = null

  constructor(emitter: AriaCoreEmitter, opts: StudioStatePusherOptions = {}) {
    this.emitter = emitter
    this.studio_id = opts.studio_id ?? "aria_core"
    this.debounce_ms = opts.debounce_ms ?? 250
  }

  /**
   * Schedule a push. If called repeatedly within `debounce_ms`, only the
   * last call wins. Snapshot is the serializable AriaSessionState (no
   * functions, no class instances).
   */
  schedule(state: AriaSessionState): void {
    this.last_snapshot = snapshotFromSession(state)

    if (this.timer !== null) {
      clearTimeout(this.timer)
    }
    this.timer = setTimeout(() => {
      this.timer = null
      void this.flush()
    }, this.debounce_ms)
  }

  /** Cancel any pending push and forget the last snapshot. */
  cancel(): void {
    if (this.timer !== null) {
      clearTimeout(this.timer)
      this.timer = null
    }
    this.last_snapshot = null
  }

  // ── private helpers ──────────────────────────────────────────────────

  private async flush(): Promise<void> {
    if (this.last_snapshot === null) return
    const state_data = this.last_snapshot
    this.last_snapshot = null

    try {
      await this.emitter.getClient().pushStudioState({
        studio_id: this.studio_id,
        session_id: this.emitter.getSessionId(),
        state_data,
      })
    } catch (err) {
      // eslint-disable-next-line no-console
      console.warn("[aria-core] pushStudioState failed:", err)
    }
  }
}

/**
 * Pull a serializable snapshot out of AriaSessionState. Strips function
 * fields and any class instance values so the payload survives a
 * round-trip through JSON.
 */
function snapshotFromSession(
  state: AriaSessionState,
): Record<string, unknown> {
  return {
    status: state.status,
    isConnected: state.isConnected,
    userTranscript: state.userTranscript,
    ariaTranscript: state.ariaTranscript,
    currentContext: state.currentContext,
    currentPage: state.currentPage,
  }
}
