/**
 * agentic-studio bootstrap — registers kinds + studio with SAG on first mount.
 *
 * Idempotent: backend silently skips kinds it already knows; the helper
 * surfaces what was newly registered vs already-present. Mirrors the
 * Stage 0/1/4 bootstrap helpers.
 */

import type { SagClient } from "./types"
import {
  STUDIO_ID,
  STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME,
  AGENTIC_STUDIO_KINDS,
} from "./manifest"

export interface BootstrapResult {
  studio_id: string
  registered_kinds: unknown[]
  skipped_kinds: unknown[]
  errors: unknown[]
  studio_already_registered: boolean
}

export async function bootstrapAgenticStudio(
  client: SagClient,
): Promise<BootstrapResult> {
  const kindResult = await client.registerKinds(STUDIO_ID, AGENTIC_STUDIO_KINDS)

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
