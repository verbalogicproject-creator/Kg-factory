/**
 * template-layout — deterministic grid layout for .agent.md graphs.
 *
 * Same shape as canvas/layout.ts (which does NOF workflows) — a Map of
 * node_id → {x, y}. Day-one: degree-sorted grid with hash jitter (good
 * enough for the 4 day-one templates, each <8 nodes). When sub-graph
 * drill-down lands templates with >20 nodes, we swap to dagre or elkjs
 * via the same return signature — call sites unchanged.
 *
 * If a graph specifies layout: manual (per the format spec), we honor the
 * declared per-node positions and skip our layout step.
 */

import type { GraphEdge, GraphNode, Graph } from "../agent-md"

export interface NodePos {
  x: number
  y: number
}

const GRID_PITCH_X = 240
const GRID_PITCH_Y = 160
const JITTER_RANGE = 20

function hash(s: string): number {
  let h = 0
  for (let i = 0; i < s.length; i++) {
    h = ((h << 5) - h + s.charCodeAt(i)) | 0
  }
  return Math.abs(h)
}

export function layoutGraph(graph: Graph): Map<string, NodePos> {
  const nodes = graph.nodes ?? []
  const edges = graph.edges ?? []

  // If layout: manual AND every node has a position, respect them verbatim.
  if (graph.layout === "manual") {
    const all = nodes.every((n) => !!n.position)
    if (all) {
      const m = new Map<string, NodePos>()
      for (const n of nodes) m.set(n.id, n.position as NodePos)
      return m
    }
  }

  // Degree-sorted grid (same approach as the NOF workflow layout).
  const degree = new Map<string, number>()
  for (const n of nodes) degree.set(n.id, 0)
  for (const e of edges as GraphEdge[]) {
    degree.set(e.from, (degree.get(e.from) ?? 0) + 1)
    degree.set(e.to, (degree.get(e.to) ?? 0) + 1)
  }
  const sorted = [...nodes].sort((a: GraphNode, b: GraphNode) => {
    const d = (degree.get(b.id) ?? 0) - (degree.get(a.id) ?? 0)
    if (d !== 0) return d
    return a.id.localeCompare(b.id)
  })

  const cols = Math.max(1, Math.ceil(Math.sqrt(sorted.length || 1)))
  const positions = new Map<string, NodePos>()
  sorted.forEach((n, idx) => {
    const row = Math.floor(idx / cols)
    const col = idx % cols
    const jx = (hash(n.id) % (2 * JITTER_RANGE)) - JITTER_RANGE
    const jy = (hash(n.id + "Y") % (2 * JITTER_RANGE)) - JITTER_RANGE
    positions.set(n.id, {
      x: col * GRID_PITCH_X + jx,
      y: row * GRID_PITCH_Y + jy,
    })
  })
  return positions
}
