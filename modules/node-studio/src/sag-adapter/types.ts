/**
 * SagClient — the minimal SAG / Atlas HTTP surface node-studio depends on.
 *
 * The Hub passes one of these to <NodeStudio> at mount time. Same interface
 * works for tests with a mock client. Keeping this interface narrow (not
 * the whole SAG API) lets future studios import the same shape without
 * pulling Hub-specific concerns.
 */

import type { NodeStudioKind } from '../manifest';

export interface SagEmitOptions {
  trace_id?: string;
  intent_user?: Record<string, unknown>;
  intent_ai?: Record<string, unknown>;
}

export interface SagEmittedEvent {
  id: string;
  kind: string;
  timestamp: string;
  trace_id: string;
}

export interface SagClient {
  /**
   * Emit a registered kind into the SAG event log.
   *
   * Uses POST /api/sag/operation with target={system:'sag', kind}. The
   * kind MUST be in the catalog (the backend rejects unknown kinds with
   * sag.input_not_declared per SAG spec §5.5).
   */
  emit(
    kind: string,
    payload: Record<string, unknown>,
    opts?: SagEmitOptions,
  ): Promise<{ event: SagEmittedEvent }>;

  /** Push a studio-state snapshot (POST /api/atlas/studio_state). */
  pushStudioState(input: {
    studio_id: string;
    session_id: string;
    state_data: Record<string, unknown>;
  }): Promise<{ studio_id: string; session_id: string; updated_at: number }>;

  /** Record an error (POST /api/atlas/errors). Deduped on the backend. */
  recordError(input: {
    error_type: string;
    message: string;
    studio_id?: string;
    session_id?: string;
    stack_trace?: string;
  }): Promise<{
    id: number;
    deduped: boolean;
    occurrences: number;
    first_seen?: number;
    last_seen: number;
  }>;

  /** Bootstrap-only: register kinds with the SAG catalog. */
  registerKinds(
    studio_id: string,
    kinds: NodeStudioKind[],
  ): Promise<{
    studio_id: string;
    registered: unknown[];
    skipped: unknown[];
    errors: unknown[];
  }>;

  /** Bootstrap-only: register the studio with sag_studios. */
  registerStudio(input: {
    studio_id: string;
    namespace: string;
    display_name?: string;
    manifest_path?: string;
  }): Promise<{
    studio_id: string;
    namespace: string;
    registered_at: string;
  }>;
}
