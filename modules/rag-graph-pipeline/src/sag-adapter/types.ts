/**
 * SagClient — the minimal SAG / Atlas HTTP surface rag-graph-pipeline depends on.
 *
 * Mirrors modules/node-studio/src/sag-adapter/types.ts and modules/aria-core/
 * src/sag-adapter/types.ts (Stage 0/1 patterns). A single Hub-side
 * implementation (hub/src/lib/) can satisfy all three studios since the
 * shapes match.
 */

import type { RagGraphPipelineKind } from "./manifest"

export interface SagEmitOptions {
  trace_id?: string
  intent_user?: Record<string, unknown>
  intent_ai?: Record<string, unknown>
}

export interface SagEmittedEvent {
  id: string
  kind: string
  timestamp: string
  trace_id: string
}

export interface SagClient {
  emit(
    kind: string,
    payload: Record<string, unknown>,
    opts?: SagEmitOptions,
  ): Promise<{ event: SagEmittedEvent }>

  pushStudioState(input: {
    studio_id: string
    session_id: string
    state_data: Record<string, unknown>
  }): Promise<{ studio_id: string; session_id: string; updated_at: number }>

  recordError(input: {
    error_type: string
    message: string
    studio_id?: string
    session_id?: string
    stack_trace?: string
  }): Promise<{
    id: number
    deduped: boolean
    occurrences: number
    first_seen?: number
    last_seen: number
  }>

  registerKinds(
    studio_id: string,
    kinds: RagGraphPipelineKind[],
  ): Promise<{
    studio_id: string
    registered: unknown[]
    skipped: unknown[]
    errors: unknown[]
  }>

  registerStudio(input: {
    studio_id: string
    namespace: string
    display_name?: string
    manifest_path?: string
  }): Promise<{
    studio_id: string
    namespace: string
    registered_at: string
  }>
}
