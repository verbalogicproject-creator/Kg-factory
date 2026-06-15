/**
 * AriaCoreEmitter — thin wrapper around SagClient.emit that binds the
 * studio's session_id once. Every aria-core sag-adapter primitive
 * (router-wrapper, status pusher, error reporter) uses this to record a
 * typed SAG event.
 *
 * Mirrors the shape of node-studio's StudioEmitter so the two studios
 * present the same observable surface in the events table.
 */

import type { SagClient, SagEmitOptions, SagEmittedEvent } from "./types"

export class AriaCoreEmitter {
  // Fields + assignments instead of parameter properties — required by
  // hub's erasableSyntaxOnly tsconfig.
  private client: SagClient
  private session_id: string

  constructor(client: SagClient, session_id: string) {
    this.client = client
    this.session_id = session_id
  }

  /** Emit an aria_core-owned kind (kind MUST be in the SAG catalog). */
  async emit(
    kind: string,
    payload: Record<string, unknown>,
    opts?: SagEmitOptions,
  ): Promise<SagEmittedEvent> {
    const result = await this.client.emit(kind, payload, opts)
    return result.event
  }

  getSessionId(): string {
    return this.session_id
  }

  getClient(): SagClient {
    return this.client
  }
}
