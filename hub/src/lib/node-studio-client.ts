/**
 * Adapter that bridges node-studio's narrow SagClient interface to the
 * Hub's actual api/sag.ts + api/atlas.ts helpers.
 *
 * The studio doesn't know about Hub-specific concerns (agent key, base
 * URL, error formatting); it just calls methods on a SagClient. This
 * file is the single place the Hub-side wiring is named.
 */

import type {
  SagClient,
  SagEmitOptions,
  SagEmittedEvent,
} from '@modules/node-studio';
import { issueOperation, registerCatalog, registerStudio } from '../api/sag';
import { pushStudioState, recordError } from '../api/atlas';

export function createNodeStudioClient(session_id: string): SagClient {
  return {
    async emit(kind, payload, opts?: SagEmitOptions) {
      // Use the system='sag' branch since node-studio's kinds are
      // catalog-registered but not dispatched through another studio.
      // owner_namespace=None on the backend → no ownership check.
      const result = await issueOperation({
        target: { system: 'sag', kind },
        input: '_emit',
        payload,
        session_id,
        intent_user: opts?.intent_user,
        intent_ai: opts?.intent_ai,
        trace_id: opts?.trace_id,
      });
      return { event: result.event as SagEmittedEvent };
    },
    async pushStudioState(input) {
      return pushStudioState(input);
    },
    async recordError(input) {
      return recordError(input);
    },
    async registerKinds(studio_id, kinds) {
      // Map node-studio's NodeStudioKind[] to the backend's
      // SAGCatalogKindEntry shape. The shapes already match field-for-field
      // (kind, schema_version, payload_schema); pass through.
      return registerCatalog(studio_id, kinds);
    },
    async registerStudio(input) {
      return registerStudio(input);
    },
  };
}
