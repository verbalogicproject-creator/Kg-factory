/**
 * SagAwareCommandRouter — the load-bearing piece that turns Aria into Atlas.
 *
 * Wraps the existing CommandRouter so every FunctionCall the provider emits
 * routes through SAG before reaching the local handler:
 *
 *   1. Emit `aria_core.command_invoked` (declares intent before action)
 *   2. Dispatch to the wrapped CommandRouter
 *   3. On return: emit `aria_core.command_completed` with duration_ms
 *   4. On throw: emit `aria_core.command_failed` AND post to /api/atlas/errors
 *
 * The wrapped router's behavior is unchanged — this is observation +
 * declaration, not interception. Handlers still execute in-process and
 * still see exactly the CommandContext they expect.
 *
 * Failure mode: if SAG is unreachable (HTTP error from emit/recordError),
 * the wrapper logs and continues. Aria's voice loop is not blocked on the
 * map being up.
 */

import type { FunctionCall } from "../types/provider"
import type { CommandContext } from "../types/command"
import type { CommandRouter } from "../commands/commandRouter"
import type { AriaCoreEmitter } from "./emitter"

export interface SagRouterOptions {
  /** Studio id used for error reports (defaults to STUDIO_ID from manifest). */
  studio_id?: string
}

export class SagAwareCommandRouter {
  private inner: CommandRouter
  private emitter: AriaCoreEmitter
  private studio_id: string

  constructor(
    inner: CommandRouter,
    emitter: AriaCoreEmitter,
    opts: SagRouterOptions = {},
  ) {
    this.inner = inner
    this.emitter = emitter
    this.studio_id = opts.studio_id ?? "aria_core"
  }

  /** Route a batch of function calls — preserves CommandRouter.routeAll shape. */
  async routeAll(
    calls: FunctionCall[],
    ctx: Omit<CommandContext, "dispatchUI">,
  ): Promise<void> {
    await Promise.all(calls.map((call) => this.route(call, ctx)))
  }

  /** Route a single function call, wrapping with SAG emissions + error capture. */
  async route(
    call: FunctionCall,
    ctx: Omit<CommandContext, "dispatchUI">,
  ): Promise<void> {
    const t0 = Date.now()

    // 1. Declare intent before action.
    void this.safeEmit("aria_core.command_invoked", {
      name: call.name,
      args: call.args,
      call_id: call.id,
    })

    try {
      await this.inner.route(call, ctx)

      // 3. Declare completion after action.
      void this.safeEmit("aria_core.command_completed", {
        name: call.name,
        call_id: call.id,
        duration_ms: Date.now() - t0,
      })
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err)
      const stack = err instanceof Error ? (err.stack ?? "") : ""

      // 4a. Emit failure event (declarative side).
      void this.safeEmit("aria_core.command_failed", {
        name: call.name,
        call_id: call.id,
        duration_ms: Date.now() - t0,
        message,
      })

      // 4b. Record the error for the AtlasConsole / dedup surface.
      void this.safeRecordError({
        error_type: `aria_core.${call.name}.runtime`,
        message,
        studio_id: this.studio_id,
        session_id: this.emitter.getSessionId(),
        stack_trace: stack,
      })

      // Preserve original throw behavior — the provider's tool-response
      // path expects the existing CommandRouter to handle it.
      throw err
    }
  }

  // ── private helpers ──────────────────────────────────────────────────

  /**
   * Fire-and-forget emit. Swallows network errors so SAG outages do not
   * break Aria's voice loop. The error is still observable via the
   * browser console.
   */
  private async safeEmit(
    kind: string,
    payload: Record<string, unknown>,
  ): Promise<void> {
    try {
      await this.emitter.emit(kind, payload)
    } catch (err) {
      // eslint-disable-next-line no-console
      console.warn(`[aria-core] sag emit failed for ${kind}:`, err)
    }
  }

  private async safeRecordError(input: {
    error_type: string
    message: string
    studio_id?: string
    session_id?: string
    stack_trace?: string
  }): Promise<void> {
    try {
      await this.emitter.getClient().recordError(input)
    } catch (err) {
      // eslint-disable-next-line no-console
      console.warn("[aria-core] sag recordError failed:", err)
    }
  }
}
