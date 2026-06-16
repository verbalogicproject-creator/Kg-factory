/**
 * GraphCanvas — read-only React Flow viz of a project's KG.
 *
 * Stage 4 posture: nodesDraggable=false, edgesUpdatable=false,
 * elementsSelectable=true (so clicking a node fires the studio's
 * node_clicked SAG event upstream). Pan + zoom + minimap stay enabled
 * for browsing larger extractions.
 *
 * Edge styling: stroke width scales with confidence (1px..3px range).
 * No custom edge component — React Flow's default bezier is sufficient.
 */

import { useMemo } from "react"
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  type Node,
  type Edge,
  type NodeMouseHandler,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import type { GraphNode, GraphEdge } from "../api/types"
import { layoutGraph } from "./layout"
import { EntityNode, type EntityNodeData } from "./EntityNode"

const nodeTypes = { entity: EntityNode }

export interface GraphCanvasProps {
  graphNodes: GraphNode[]
  graphEdges: GraphEdge[]
  onNodeClick?: (node: GraphNode) => void
}

export function GraphCanvas({
  graphNodes,
  graphEdges,
  onNodeClick,
}: GraphCanvasProps): React.ReactElement {
  const { rfNodes, rfEdges } = useMemo(() => {
    const positions = layoutGraph(graphNodes, graphEdges)
    const rfn: Node<EntityNodeData>[] = graphNodes.map((n) => ({
      id: n.id,
      type: "entity",
      position: positions.get(n.id) ?? { x: 0, y: 0 },
      data: { label: n.label, type: n.type, confidence: n.confidence },
    }))
    const rfe: Edge[] = graphEdges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.type,
      labelStyle: { fontSize: 10, fill: "#bbb" },
      style: {
        strokeWidth: 1 + 2 * Math.max(0, Math.min(1, e.confidence)),
        stroke: "#888",
      },
    }))
    return { rfNodes: rfn, rfEdges: rfe }
  }, [graphNodes, graphEdges])

  // Bridge React Flow's NodeMouseHandler to the typed onNodeClick prop.
  const handleNodeClick: NodeMouseHandler = (_event, node) => {
    if (!onNodeClick) return
    const original = graphNodes.find((n) => n.id === node.id)
    if (original) onNodeClick(original)
  }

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
      >
        <Background gap={24} />
        <MiniMap pannable zoomable />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}
