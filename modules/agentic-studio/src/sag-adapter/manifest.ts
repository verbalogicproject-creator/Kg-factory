/**
 * agentic-studio manifest — declares the studio's identity and event catalog.
 *
 * Owned namespace: 'agentic_studio'. Every kind below MUST live in that
 * namespace (sag.py:_validate_kind_for_emit enforces this).
 *
 * Stage 5 ships 6 kinds covering the read-only viz lifecycle.
 * Cycle 5.5 adds 4 kinds covering the .agent.md template lifecycle:
 *   template_opened / subgraph_entered / subgraph_exited / template_exported.
 *
 * Cycle 5.5 note: these 4 new kinds carry FULL payload_schemas (the
 * existing 6 ship with the same structured schemas but the catalog table
 * captured them as {} during initial registration — schema_version bump
 * is the documented path to refresh them; deferred to a backfill cycle).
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
  // ── Cycle 5.5 additions — template lifecycle (kg-factory/1.0 format) ──
  {
    kind: "agentic_studio.template_opened",
    schema_version: "1.0",
    payload_schema: {
      template_path: { type: "string", required: true },
      template_kind: { type: "string", required: true },
    },
  },
  {
    kind: "agentic_studio.subgraph_entered",
    schema_version: "1.0",
    payload_schema: {
      from_template: { type: "string", required: true },
      into_ref: { type: "string", required: true },
      depth: { type: "number", required: true },
    },
  },
  {
    kind: "agentic_studio.subgraph_exited",
    schema_version: "1.0",
    payload_schema: {
      back_to_template: { type: "string", required: true },
      depth: { type: "number", required: true },
    },
  },
  {
    kind: "agentic_studio.template_exported",
    schema_version: "1.0",
    payload_schema: {
      template_path: { type: "string", required: true },
      target_path: { type: "string", required: true },
      dirty: { type: "boolean", required: true },
    },
  },
  // ── recursive-graph v0.1.1 T01 — cross-file cycle guard ──
  // Emitted when drillInto() detects that the resolved ref path is
  // already in the current navStack. Prevents WebView-OOM infinite-drill.
  {
    kind: "agentic_studio.drill_cycle_blocked",
    schema_version: "1.0",
    payload_schema: {
      cycle_path: { type: "list", required: true },
      blocked_at: { type: "string", required: true },
    },
  },
]

export const manifest = {
  studio_id: STUDIO_ID,
  namespace: STUDIO_NAMESPACE,
  display_name: STUDIO_DISPLAY_NAME,
  kinds: AGENTIC_STUDIO_KINDS,
} as const
