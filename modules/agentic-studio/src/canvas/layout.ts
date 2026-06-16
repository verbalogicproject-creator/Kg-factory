/**
 * Layout helper — places workflow nodes deterministically on a 2D grid.
 *
 * Borrowed pattern from modules/rag-graph-pipeline/src/canvas/layout.ts.
 * Higher-degree (more connected) nodes are placed earlier in iteration
 * order, which lands them near the grid center by construction. Hash
 * jitter (±30px) breaks the grid up so adjacent cells are visually
 * separable.
 *
 * Future stages can swap to dagre or elk via the same `Map<id, {x,y}>`
 * return shape — call sites won't change.
 */

import type { WorkflowNode, WorkflowEdge } from "../api/types"

export interface NodePos {
  x: number
  y: number
}

const GRID_PITCH = 220
const JITTER_RANGE = 30

export function layoutWorkflow(
  nodes: WorkflowNode[],
  edges: WorkflowEdge[],
): Map<string, NodePos> {
  const degree = new Map<string, number>()
  for (const node of nodes) degree.set(node.id, 0)
  for (const edge of edges) {
    degree.set(edge.source, (degree.get(edge.source) ?? 0) + 1)
    degree.set(edge.target, (degree.get(edge.target) ?? 0) + 1)
  }

  const sorted = [...nodes].sort((a, b) => {
    const dDiff = (degree.get(b.id) ?? 0) - (degree.get(a.id) ?? 0)
    if (dDiff !== 0) return dDiff
    return a.id.localeCompare(b.id)
  })

  const cols = Math.max(1, Math.ceil(Math.sqrt(sorted.length || 1)))

  const positions = new Map<string, NodePos>()
  sorted.forEach((node, idx) => {
    const row = Math.floor(idx / cols)
    const col = idx % cols
    const jitterX = (hash(node.id) % (2 * JITTER_RANGE)) - JITTER_RANGE
    const jitterY = (hash(node.id + "y") % (2 * JITTER_RANGE)) - JITTER_RANGE
    positions.set(node.id, {
      x: col * GRID_PITCH + jitterX,
      y: row * GRID_PITCH + jitterY,
    })
  })

  return positions
}

function hash(str: string): number {
  let h = 0
  for (let i = 0; i < str.length; i++) {
    h = ((h << 5) - h + str.charCodeAt(i)) | 0
  }
  return Math.abs(h)
}
