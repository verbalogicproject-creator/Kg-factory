/**
 * StudioEmitter — thin wrapper around SagClient.emit that binds the studio's
 * session_id once. Every interaction handler in nodes/ and edges/ uses this
 * to record a typed SAG event.
 */

import type { SagClient, SagEmitOptions, SagEmittedEvent } from './types';

// Class declared with conventional fields (no parameter properties) so
// `erasableSyntaxOnly` (hub's tsconfig) is happy. The constructor
// argument is unused for `session_id` at this layer — the field is held
// in case future Hub-side interceptors need it, and to keep the call
// shape `new StudioEmitter(client, session_id)` symmetric.
export class StudioEmitter {
  private client: SagClient;
  private session_id: string;

  constructor(client: SagClient, session_id: string) {
    this.client = client;
    this.session_id = session_id;
  }

  /** Emit a node-studio-owned kind (kind MUST be in the SAG catalog). */
  async emit(
    kind: string,
    payload: Record<string, unknown>,
    opts?: SagEmitOptions,
  ): Promise<SagEmittedEvent> {
    const result = await this.client.emit(kind, payload, opts);
    return result.event;
  }

  getSessionId(): string {
    return this.session_id;
  }
}
