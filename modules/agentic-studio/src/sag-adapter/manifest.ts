/**
 * agentic-studio manifest — declares the studio's identity and event catalog.
 *
 * Owned namespace: 'agentic_studio'. Every kind below MUST live in that
 * namespace (sag.py:_validate_kind_for_emit enforces this).
 *
 * Stage 5 ships 6 kinds covering the read-only viz lifecycle.
 */

export interface AgenticStudioKind {
  kind: string
  schema_version: string
  payload_schema: Record<string, { type: string; required: boolean }>
}

export const STUDIO_ID = "agentic_studio"
export const STUDIO_NAMESPACE = "agentic_studio"
export const STUDIO_DISPLAY_NAME = "Agentic Studio"

export const AGENTIC_STUDIO_KINDS: AgenticStudioKind[] = [
  {
    kind: "agentic_studio.studio_ready",
    schema_version: "1.0",
    payload_schema: {
      canvas_id: { type: "string", required: true },
    },
  },
  {
    kind: "agentic_studio.studio_shutdown",
    schema_version: "1.0",
    payload_schema: {
      reason: { type: "string", required: false },
    },
  },
  {
    kind: "agentic_studio.workflow_selected",
    schema_version: "1.0",
    payload_schema: {
      workflow_id: { type: "string", required: true },
      workflow_name: { type: "string", required: true },
    },
  },
  {
    kind: "agentic_studio.graph_loaded",
    schema_version: "1.0",
    payload_schema: {
      workflow_id: { type: "string", required: true },
      node_count: { type: "number", required: true },
      edge_count: { type: "number", required: true },
      routing: { type: "string", required: true },
    },
  },
  {
    kind: "agentic_studio.node_clicked",
    schema_version: "1.0",
    payload_schema: {
      node_id: { type: "string", required: true },
      node_name: { type: "string", required: true },
      agent: { type: "string", required: false },
      model: { type: "string", required: false },
    },
  },
  {
    kind: "agentic_studio.edge_clicked",
    schema_version: "1.0",
    payload_schema: {
      edge_source: { type: "string", required: true },
      edge_target: { type: "string", required: true },
      edge_type: { type: "string", required: true },
    },
  },
]

export const manifest = {
  studio_id: STUDIO_ID,
  namespace: STUDIO_NAMESPACE,
  display_name: STUDIO_DISPLAY_NAME,
  kinds: AGENTIC_STUDIO_KINDS,
} as const
