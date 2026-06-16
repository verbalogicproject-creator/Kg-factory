/**
 * rag-graph-pipeline bootstrap — registers kinds + studio with SAG on first mount.
 *
 * Idempotent: backend silently skips kinds it already knows; the helper
 * surfaces what was newly registered vs already-present. Mirrors
 * node-studio's bootstrap and aria-core's bootstrapAriaCore.
 */

import type { SagClient } from "./types"
import {
  STUDIO_ID,
  STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME,
  RAG_GRAPH_PIPELINE_KINDS,
} from "./manifest"

export interface BootstrapResult {
  studio_id: string
  registered_kinds: unknown[]
  skipped_kinds: unknown[]
  errors: unknown[]
  studio_already_registered: boolean
}

export async function bootstrapRagGraphPipeline(
  client: SagClient,
): Promise<BootstrapResult> {
  const kindResult = await client.registerKinds(STUDIO_ID, RAG_GRAPH_PIPELINE_KINDS)

  let studio_already_registered = false
  try {
    await client.registerStudio({
      studio_id: STUDIO_ID,
      namespace: STUDIO_NAMESPACE,
      display_name: STUDIO_DISPLAY_NAME,
    })
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err)
    if (/already|409|duplicate/i.test(message)) {
      studio_already_registered = true
    } else {
      throw err
    }
  }

  return {
    studio_id: STUDIO_ID,
    registered_kinds: kindResult.registered,
    skipped_kinds: kindResult.skipped,
    errors: kindResult.errors,
    studio_already_registered,
  }
}
