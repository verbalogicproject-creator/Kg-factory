/**
 * node-studio bootstrap.
 *
 * Called once when the Hub first mounts <NodeStudio>. Idempotent: re-calling
 * is safe — register_kind reports the (kind, schema_version) as `skipped`
 * if already present; register_studio uses INSERT OR REPLACE so a second
 * call with the same (studio_id, namespace) is a no-op rewrite.
 *
 * Returns a summary the Hub logs so the human can verify
 * "the studio came up and announced itself."
 *
 * AC-S0-01: after this completes, `SELECT * FROM sag_studios WHERE
 * studio_id='node_studio'` returns a row.
 */

import { manifest, NODE_STUDIO_KINDS, STUDIO_ID, STUDIO_NAMESPACE, STUDIO_DISPLAY_NAME } from './manifest';
import type { SagClient } from './sag-adapter';

export interface BootstrapSummary {
  studio_id: string;
  registered_kinds: number;
  skipped_kinds: number;
  errors: unknown[];
  studio_registered_at: string;
}

export async function bootstrap(client: SagClient): Promise<BootstrapSummary> {
  // 1. Catalog: register the 9 kinds. Idempotent on (kind, schema_version).
  const catalogResult = await client.registerKinds(STUDIO_ID, NODE_STUDIO_KINDS);
  // 2. Studio: register the studio_id → namespace mapping in sag_studios.
  //    Required so operation_call's dispatch path will accept
  //    target.studio='node_studio' (closes the v1.2 gap from A3).
  const studioResult = await client.registerStudio({
    studio_id: STUDIO_ID,
    namespace: STUDIO_NAMESPACE,
    display_name: STUDIO_DISPLAY_NAME,
  });
  return {
    studio_id: STUDIO_ID,
    registered_kinds: catalogResult.registered.length,
    skipped_kinds: catalogResult.skipped.length,
    errors: catalogResult.errors,
    studio_registered_at: studioResult.registered_at,
  };
}

// Re-export so the Hub can log the manifest alongside the bootstrap call.
export { manifest };
