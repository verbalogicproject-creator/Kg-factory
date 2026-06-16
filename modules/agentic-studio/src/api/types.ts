/**
 * API types — shape of GET /api/agentic/workflows and
 * /api/agentic/workflows/{id}/graph (Stage 5 commit 2).
 *
 * Mirrors backend/agentic_studio.py and modules/agentic-studio/nof_parser.py
 * dataclasses (WorkflowNode, WorkflowEdge, Workflow). Kept narrow at the
 * field shape level so backend field additions don't ripple.
 */

export interface WorkflowItem {
  id: string
  name: string
  path: string
  parse_status: "valid" | "parse_error"
  node_count?: number
  edge_count?: number
  error?: string
}

export interface WorkflowListPayload {
  workflows: WorkflowItem[]
  root: string
  message?: string
}

export interface WorkflowNode {
  id: string
  name: string
  agent: string
  model: string
  inputs: string[]
  outputs: string[]
  prompt_template: string
  color: string
  config: Record<string, unknown>
}

export type EdgeType = "sequential" | "conditional" | "parallel"

export interface WorkflowEdge {
  source: string
  target: string
  condition: string
  edge_type: EdgeType
}

export type RoutingMode = "sequential" | "hierarchical" | "dynamic"

export interface WorkflowGraphPayload {
  id: string
  name: string
  description: string
  version: string
  routing: RoutingMode
  nodes: WorkflowNode[]
  edges: WorkflowEdge[]
  state_schema: Record<string, unknown>
  metadata: Record<string, unknown>
  _meta?: {
    workflow_id: string
    source_path: string
    root: string
  }
}
