/**
 * rag-graph-pipeline manifest — declares the studio's identity and event catalog.
 *
 * Owned namespace: 'rag_graph_pipeline'. Every kind below MUST live in that
 * namespace (sag.py:_validate_kind_for_emit enforces this).
 *
 * Stage 4 ships 5 kinds covering the read-only viz lifecycle. Future stages
 * (editing, export-as-node, live re-extraction) extend with additional kinds.
 */

export interface RagGraphPipelineKind {
  kind: string
  schema_version: string
  payload_schema: Record<string, { type: string; required: boolean }>
}

export const STUDIO_ID = "rag_graph_pipeline"
export const STUDIO_NAMESPACE = "rag_graph_pipeline"
export const STUDIO_DISPLAY_NAME = "RAG / Graph-RAG Pipeline"

export const RAG_GRAPH_PIPELINE_KINDS: RagGraphPipelineKind[] = [
  {
    kind: "rag_graph_pipeline.studio_ready",
    schema_version: "1.0",
    payload_schema: {
      canvas_id: { type: "string", required: true },
    },
  },
  {
    kind: "rag_graph_pipeline.studio_shutdown",
    schema_version: "1.0",
    payload_schema: {
      reason: { type: "string", required: false },
    },
  },
  {
    kind: "rag_graph_pipeline.project_selected",
    schema_version: "1.0",
    payload_schema: {
      project_id: { type: "string", required: true },
      project_name: { type: "string", required: true },
    },
  },
  {
    kind: "rag_graph_pipeline.graph_loaded",
    schema_version: "1.0",
    payload_schema: {
      project_id: { type: "string", required: true },
      run_id: { type: "string", required: true },
      entity_count: { type: "number", required: true },
      relation_count: { type: "number", required: true },
    },
  },
  {
    kind: "rag_graph_pipeline.node_clicked",
    schema_version: "1.0",
    payload_schema: {
      entity_id: { type: "string", required: true },
      entity_name: { type: "string", required: true },
      entity_type: { type: "string", required: true },
    },
  },
]

export const manifest = {
  studio_id: STUDIO_ID,
  namespace: STUDIO_NAMESPACE,
  display_name: STUDIO_DISPLAY_NAME,
  kinds: RAG_GRAPH_PIPELINE_KINDS,
} as const
