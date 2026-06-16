/**
 * Layout helper — places KG nodes deterministically on a 2D grid.
 *
 * Stage 4 ships a simple grid-with-jitter layout that scales reasonably
 * for 8-100 entities. The grid is sized so the dominant cluster (entities
 * with the most relations) lands roughly in the middle; relation count
 * drives "centrality" via a deterministic sort.
 *
 * No external layout dependency — keeps Stage 4 lean. If a project's KG
 * starts looking spaghetti-shaped, Stage 4+ can plug in dagre or elk via
 * the same NodePos return shape.
 */

import type { GraphNode, GraphEdge } from "../api/types"

export interface NodePos {
  x: number
  y: number
}

const GRID_PITCH = 220
const JITTER_RANGE = 30

/**
 * Compute a deterministic position per node. Higher-degree nodes are placed
 * earlier in the iteration order, which lands them near the center of the
 * grid by construction.
 */
export function layoutGraph(
  nodes: GraphNode[],
  edges: GraphEdge[],
): Map<string, NodePos> {
  // Degree per node id.
  const degree = new Map<string, number>()
  for (const node of nodes) degree.set(node.id, 0)
  for (const edge of edges) {
    degree.set(edge.source, (degree.get(edge.source) ?? 0) + 1)
    degree.set(edge.target, (degree.get(edge.target) ?? 0) + 1)
  }

  // Sort by degree desc, then by id for determinism.
  const sorted = [...nodes].sort((a, b) => {
    const dDiff = (degree.get(b.id) ?? 0) - (degree.get(a.id) ?? 0)
    if (dDiff !== 0) return dDiff
    return a.id.localeCompare(b.id)
  })

  // Square-ish grid: cols = ceil(sqrt(n)).
  const cols = Math.max(1, Math.ceil(Math.sqrt(sorted.length || 1)))

  const positions = new Map<string, NodePos>()
  sorted.forEach((node, idx) => {
    const row = Math.floor(idx / cols)
    const col = idx % cols
    // Hash-derived jitter so positions are stable per node id but not
    // perfectly grid-aligned (helps the eye separate adjacent cells).
    const jitterX = (hash(node.id) % (2 * JITTER_RANGE)) - JITTER_RANGE
    const jitterY = (hash(node.id + "y") % (2 * JITTER_RANGE)) - JITTER_RANGE
    positions.set(node.id, {
      x: col * GRID_PITCH + jitterX,
      y: row * GRID_PITCH + jitterY,
    })
  })

  return positions
}

/** Cheap deterministic hash for jitter — not cryptographic. */
function hash(str: string): number {
  let h = 0
  for (let i = 0; i < str.length; i++) {
    h = ((h << 5) - h + str.charCodeAt(i)) | 0
  }
  return Math.abs(h)
}
