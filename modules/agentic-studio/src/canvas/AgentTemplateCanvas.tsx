/**
 * AgentTemplateCanvas — React Flow viz for a parsed .agent.md graph.
 *
 * Renders one graph layer at a time. Drill-down is managed UP at the
 * studio level (the studio owns the nav stack); this component fires
 * callbacks for clicks + drill-in requests.
 *
 * Edge styling: edge.kind label + optional `animated` CSS dot via
 * React Flow's built-in `animated` flag (renders the standard dashed
 * marching-ants animation). The custom moving-circle animation from the
 * atlas-gemini screenshot is a CSS upgrade for cycle-2; day-one ships
 * the canonical React Flow animation.
 *
 * Read-only: nodesDraggable=false. Selection + click + double-click all
 * surface through callbacks but don't mutate the graph state. Export
 * round-trip (Step 7) is where mutation enters.
 */

import { useMemo, useRef } from "react"
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  type Node as RFNode,
  type Edge as RFEdge,
  type NodeMouseHandler,
  type EdgeMouseHandler,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import type { GraphEdge, GraphNode, ParsedAgentMd } from "../agent-md"
import { PrimitiveNode, type PrimitiveNodeData } from "./PrimitiveNode"
import { layoutGraph } from "./template-layout"

const nodeTypes = { primitive: PrimitiveNode }

export interface AgentTemplateCanvasProps {
  parsed: ParsedAgentMd
  onNodeClick?: (node: GraphNode) => void
  /** Fired on double-click of a node that carries a `ref:`. */
  onDrillIn?: (node: GraphNode, ref: string) => void
  onEdgeClick?: (edge: GraphEdge) => void
}

export function AgentTemplateCanvas({
  parsed,
  onNodeClick,
  onDrillIn,
  onEdgeClick,
}: AgentTemplateCanvasProps): React.ReactElement {
  const { rfNodes, rfEdges } = useMemo(() => {
    const positions = layoutGraph(parsed.frontmatter.graph)
    const rfn: RFNode<PrimitiveNodeData>[] = (
      parsed.frontmatter.graph.nodes ?? []
    ).map((n) => ({
      id: n.id,
      type: "primitive",
      position: positions.get(n.id) ?? { x: 0, y: 0 },
      data: {
        type: n.type,
        label: n.label ?? n.type,
        ref: typeof n.ref === "string" ? n.ref : undefined,
      },
    }))
    const rfe: RFEdge[] = (parsed.frontmatter.graph.edges ?? []).map(
      (e, idx) => ({
        id: `${e.from}->${e.to}::${idx}`,
        source: e.from,
        target: e.to,
        label: e.kind,
        labelStyle: { fontSize: 10, fill: "#bbb" },
        labelBgStyle: { fill: "rgba(0,0,0,0.6)", fillOpacity: 0.6 },
        labelBgPadding: [4, 2],
        animated: e.animated === true,
        style: {
          strokeWidth: 1.5,
          stroke: e.kind === "gates" || e.kind === "pre-condition" ? "#d4a017" : "#888",
        },
      }),
    )
    return { rfNodes: rfn, rfEdges: rfe }
  }, [parsed])

  // double-click detection — React Flow fires onNodeDoubleClick natively.
  const handleNodeClick: NodeMouseHandler = (_e, node) => {
    if (!onNodeClick) return
    const orig = (parsed.frontmatter.graph.nodes ?? []).find(
      (n) => n.id === node.id,
    )
    if (orig) onNodeClick(orig)
  }
  const handleNodeDoubleClick: NodeMouseHandler = (_e, node) => {
    const orig = (parsed.frontmatter.graph.nodes ?? []).find(
      (n) => n.id === node.id,
    )
    if (!orig || typeof orig.ref !== "string") return
    onDrillIn?.(orig, orig.ref)
  }
  const handleEdgeClick: EdgeMouseHandler = (_e, edge) => {
    if (!onEdgeClick) return
    const orig = (parsed.frontmatter.graph.edges ?? []).find(
      (we) => we.from === edge.source && we.to === edge.target,
    )
    if (orig) onEdgeClick(orig)
  }

  // Suppress unused-var lint for the body-content useRef (kept for future
  // anchor scrolling when the body pane lands; cycle-2 feature).
  const _bodyRef = useRef<HTMLDivElement>(null)
  void _bodyRef

  return (
    <div style={{ width: "100%", height: "100%", minHeight: 400 }}>
      <ReactFlow
        nodes={rfNodes}
        edges={rfEdges}
        nodeTypes={nodeTypes}
        nodesDraggable={false}
        nodesConnectable={false}
        edgesReconnectable={false}
        elementsSelectable={true}
        fitView
        onNodeClick={handleNodeClick}
        onNodeDoubleClick={handleNodeDoubleClick}
        onEdgeClick={handleEdgeClick}
      >
        <Background gap={24} />
        <MiniMap pannable zoomable />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}
