/**
 * aria-core bootstrap — registers kinds + studio with SAG on first mount.
 *
 * Mirrors node-studio's bootstrap pattern (HTTP register_kinds + register_studio
 * over POST /api/sag/catalog/register and POST /api/sag/register_studio).
 * Idempotent: backend silently skips kinds it already knows; the helper
 * surfaces what was newly registered vs already-present.
 *
 * Called once by the Hub immediately after constructing the SagClient and
 * before any AriaCore instance starts emitting.
 */

import type { SagClient } from "./types"
import {
  STUDIO_ID,
  STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME,
  ARIA_CORE_KINDS,
} from "./manifest"

export interface BootstrapResult {
  studio_id: string
  registered_kinds: unknown[]
  skipped_kinds: unknown[]
  errors: unknown[]
  studio_already_registered: boolean
}

export async function bootstrapAriaCore(
  client: SagClient,
): Promise<BootstrapResult> {
  const kindResult = await client.registerKinds(STUDIO_ID, ARIA_CORE_KINDS)

  let studio_already_registered = false
  try {
    await client.registerStudio({
      studio_id: STUDIO_ID,
      namespace: STUDIO_NAMESPACE,
      display_name: STUDIO_DISPLAY_NAME,
    })
  } catch (err) {
    // sag_studios uses INSERT OR IGNORE — a duplicate is a 409 (or whatever
    // the backend chooses to return). Treat that as "already registered."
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
