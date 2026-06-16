/**
 * Adapter that bridges agentic-studio's narrow SagClient interface to the
 * Hub's actual api/sag.ts + api/atlas.ts helpers.
 *
 * Mirrors hub/src/lib/node-studio-client.ts (Stage 0), aria-core-client.ts
 * (Stage 1), and rag-graph-pipeline-client.ts (Stage 4). Single Hub-side
 * implementation shape across all four studios.
 */

import type {
  SagClient,
  SagEmitOptions,
  SagEmittedEvent,
} from "@modules/agentic-studio"
import { issueOperation, registerCatalog, registerStudio } from "../api/sag"
import { pushStudioState, recordError } from "../api/atlas"

export function createAgenticStudioClient(session_id: string): SagClient {
  return {
    async emit(kind, payload, opts?: SagEmitOptions) {
      const result = await issueOperation({
        target: { system: "sag", kind },
        input: "_emit",
        payload,
        session_id,
        intent_user: opts?.intent_user,
        intent_ai: opts?.intent_ai,
        trace_id: opts?.trace_id,
      })
      return { event: result.event as SagEmittedEvent }
    },
    async pushStudioState(input) {
      return pushStudioState(input)
    },
    async recordError(input) {
      return recordError(input)
    },
    async registerKinds(studio_id, kinds) {
      return registerCatalog(studio_id, kinds)
    },
    async registerStudio(input) {
      return registerStudio(input)
    },
  }
}
