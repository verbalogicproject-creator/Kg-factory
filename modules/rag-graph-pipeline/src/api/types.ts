/**
 * API types — the shape backend GET /api/rag/projects/{id}/graph returns,
 * and the project-list shape consumed by ProjectPicker.
 *
 * Kept narrow so the frontend can survive backend field additions without
 * needing to widen everywhere.
 */

export interface GraphNode {
  id: string
  label: string
  type: string
  confidence: number
  source_chunk_ids: string[]
  description: string
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  type: string
  confidence: number
  description: string
}

export interface GraphStats {
  entity_count: number
  relation_count: number
  provider: string
  run_id: string
  message?: string
}

export interface ProjectGraphPayload {
  nodes: GraphNode[]
  edges: GraphEdge[]
  stats: GraphStats
}

/** Subset of /api/rag/projects entries that ProjectPicker actually consumes. */
export interface ProjectListItem {
  id: string
  name: string
  template?: string
  kind?: string
  path?: string
  source_count?: number
  run_count?: number
  last_run_at?: string | null
}

export interface ProjectListPayload {
  projects: ProjectListItem[]
}
