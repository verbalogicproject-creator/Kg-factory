/**
 * StudioEmitter — thin wrapper around SagClient.emit that binds the studio's
 * session_id once. Every interaction handler in nodes/ and edges/ uses this
 * to record a typed SAG event.
 */

import type { SagClient, SagEmitOptions, SagEmittedEvent } from './types';

export class StudioEmitter {
  constructor(private client: SagClient, private session_id: string) {}

  /** Emit a node-studio-owned kind (kind MUST be in the SAG catalog). */
  async emit(
    kind: string,
    payload: Record<string, unknown>,
    opts?: SagEmitOptions,
  ): Promise<SagEmittedEvent> {
    const result = await this.client.emit(kind, payload, opts);
    return result.event;
  }
}
