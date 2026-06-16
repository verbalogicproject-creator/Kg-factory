/**
 * Emitter — binds session_id once; mirrors StudioEmitter (node-studio),
 * AriaCoreEmitter (aria-core), RagGraphPipelineEmitter (rag-graph-pipeline).
 */

import type { SagClient, SagEmitOptions, SagEmittedEvent } from "./types"

export class AgenticStudioEmitter {
  // Fields + assignments instead of parameter properties — required by
  // hub's erasableSyntaxOnly tsconfig.
  private client: SagClient
  private session_id: string

  constructor(client: SagClient, session_id: string) {
    this.client = client
    this.session_id = session_id
  }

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
