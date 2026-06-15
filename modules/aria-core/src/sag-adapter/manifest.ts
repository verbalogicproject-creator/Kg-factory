/**
 * aria-core manifest — declares the studio's identity and event catalog.
 *
 * The shape matches what /api/sag/catalog/register expects (Pydantic
 * SAGCatalogRegisterRequest in backend/main.py). Same shape as node-studio's
 * manifest so the Hub's bootstrap helper works for both.
 *
 * Owned namespace: 'aria_core'. Every kind below MUST live in that
 * namespace (sag.py:_validate_kind_for_emit enforces this).
 *
 * The 10 kinds below cover Aria's lifecycle:
 *   - studio_ready / studio_shutdown — AriaCore mount/unmount
 *   - status_changed — AriaStatus transitions (idle → listening → thinking → speaking)
 *   - user_transcript / aria_transcript — STT result and Aria's reply text
 *   - command_invoked / command_completed / command_failed — wraps every
 *     CommandRouter.route() call; this is the load-bearing piece that turns
 *     Aria into Atlas (every AI action is a declared, gated, replayable event)
 *   - provider_connected / provider_disconnected — provider WebSocket state
 *   - context_switched — ContextEngine active-context change
 */

export interface AriaCoreKind {
  kind: string
  schema_version: string
  payload_schema: Record<string, { type: string; required: boolean }>
}

export const STUDIO_ID = "aria_core"
export const STUDIO_NAMESPACE = "aria_core"
export const STUDIO_DISPLAY_NAME = "Aria Core"

export const ARIA_CORE_KINDS: AriaCoreKind[] = [
  {
    kind: "aria_core.studio_ready",
    schema_version: "1.0",
    payload_schema: {
      persona_name: { type: "string", required: true },
      initial_context: { type: "string", required: true },
    },
  },
  {
    kind: "aria_core.studio_shutdown",
    schema_version: "1.0",
    payload_schema: {
      reason: { type: "string", required: false },
    },
  },
  {
    kind: "aria_core.status_changed",
    schema_version: "1.0",
    payload_schema: {
      from: { type: "string", required: true },
      to: { type: "string", required: true },
    },
  },
  {
    kind: "aria_core.user_transcript",
    schema_version: "1.0",
    payload_schema: {
      text: { type: "string", required: true },
    },
  },
  {
    kind: "aria_core.aria_transcript",
    schema_version: "1.0",
    payload_schema: {
      text: { type: "string", required: true },
    },
  },
  {
    kind: "aria_core.command_invoked",
    schema_version: "1.0",
    payload_schema: {
      name: { type: "string", required: true },
      args: { type: "object", required: true },
      call_id: { type: "string", required: true },
    },
  },
  {
    kind: "aria_core.command_completed",
    schema_version: "1.0",
    payload_schema: {
      name: { type: "string", required: true },
      call_id: { type: "string", required: true },
      duration_ms: { type: "number", required: true },
      result_type: { type: "string", required: false },
    },
  },
  {
    kind: "aria_core.command_failed",
    schema_version: "1.0",
    payload_schema: {
      name: { type: "string", required: true },
      call_id: { type: "string", required: true },
      duration_ms: { type: "number", required: true },
      message: { type: "string", required: true },
    },
  },
  {
    kind: "aria_core.provider_connected",
    schema_version: "1.0",
    payload_schema: {
      provider_name: { type: "string", required: true },
    },
  },
  {
    kind: "aria_core.provider_disconnected",
    schema_version: "1.0",
    payload_schema: {
      provider_name: { type: "string", required: true },
      code: { type: "number", required: false },
      reason: { type: "string", required: false },
    },
  },
  {
    kind: "aria_core.context_switched",
    schema_version: "1.0",
    payload_schema: {
      from: { type: "string", required: false },
      to: { type: "string", required: true },
    },
  },
]

export const manifest = {
  studio_id: STUDIO_ID,
  namespace: STUDIO_NAMESPACE,
  display_name: STUDIO_DISPLAY_NAME,
  kinds: ARIA_CORE_KINDS,
} as const
