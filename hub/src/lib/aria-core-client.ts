/**
 * Adapter that bridges aria-core's narrow SagClient interface to the
 * Hub's actual api/sag.ts + api/atlas.ts helpers.
 *
 * Mirrors hub/src/lib/node-studio-client.ts (Stage 0 pattern). The studio
 * doesn't know about Hub-specific concerns (base URL, error formatting);
 * it just calls methods on a SagClient. This file is the single place the
 * Hub-side wiring for aria-core is named.
 */

import type {
  SagClient,
  SagEmitOptions,
  SagEmittedEvent,
} from "@modules/aria-core"
import { issueOperation, registerCatalog, registerStudio } from "../api/sag"
import { pushStudioState, recordError } from "../api/atlas"

export function createAriaCoreClient(session_id: string): SagClient {
  return {
    async emit(kind, payload, opts?: SagEmitOptions) {
      // Use the system='sag' branch since aria-core's kinds are
      // catalog-registered but not dispatched through another studio.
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
      // aria-core's AriaCoreKind[] shape matches SAGCatalogKindEntry
      // field-for-field (kind, schema_version, payload_schema); pass through.
      return registerCatalog(studio_id, kinds)
    },
    async registerStudio(input) {
      return registerStudio(input)
    },
  }
}
