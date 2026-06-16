/**
 * WorkflowCanvas — read-only React Flow viz of a NOF workflow.
 *
 * Edge styling forks on edge_type:
 *   - sequential → solid, 1.5px
 *   - conditional → dashed (5,3), 1.5px, label = condition expression
 *   - parallel → solid, 2.5px (heavier to convey concurrency)
 *
 * Stage 5 posture matches rag-graph-pipeline's: nodesDraggable=false,
 * elementsSelectable=true, MiniMap + Background + Controls
 * (showInteractive=false). Click → upstream studio emits node_clicked /
 * edge_clicked.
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
  type EdgeMouseHandler,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import type { WorkflowNode, WorkflowEdge } from "../api/types"
import { layoutWorkflow } from "./layout"
import { AgentNode, type AgentNodeData } from "./AgentNode"

const nodeTypes = { agent: AgentNode }

export interface WorkflowCanvasProps {
  workflowNodes: WorkflowNode[]
  workflowEdges: WorkflowEdge[]
  onNodeClick?: (node: WorkflowNode) => void
  onEdgeClick?: (edge: WorkflowEdge) => void
}

function styleForEdgeType(
  edge_type: WorkflowEdge["edge_type"],
): React.CSSProperties {
  switch (edge_type) {
    case "conditional":
      return { strokeWidth: 1.5, stroke: "#bbb", strokeDasharray: "5,3" }
    case "parallel":
      return { strokeWidth: 2.5, stroke: "#888" }
    case "sequential":
    default:
      return { strokeWidth: 1.5, stroke: "#888" }
  }
}

export function WorkflowCanvas({
  workflowNodes,
  workflowEdges,
  onNodeClick,
  onEdgeClick,
}: WorkflowCanvasProps): React.ReactElement {
  const { rfNodes, rfEdges } = useMemo(() => {
    const positions = layoutWorkflow(workflowNodes, workflowEdges)
    const rfn: Node<AgentNodeData>[] = workflowNodes.map((n) => ({
      id: n.id,
      type: "agent",
      position: positions.get(n.id) ?? { x: 0, y: 0 },
      data: {
        name: n.name,
        agent: n.agent,
        model: n.model,
        color: n.color,
        input_count: n.inputs?.length ?? 0,
        output_count: n.outputs?.length ?? 0,
      },
    }))
    const rfe: Edge[] = workflowEdges.map((e, idx) => ({
      id: `${e.source}->${e.target}::${idx}`,
      source: e.source,
      target: e.target,
      label: e.edge_type === "conditional" ? e.condition || "if" : undefined,
      labelStyle: { fontSize: 10, fill: "#bbb" },
      style: styleForEdgeType(e.edge_type),
    }))
    return { rfNodes: rfn, rfEdges: rfe }
  }, [workflowNodes, workflowEdges])

  const handleNodeClick: NodeMouseHandler = (_e, node) => {
    if (!onNodeClick) return
    const orig = workflowNodes.find((n) => n.id === node.id)
    if (orig) onNodeClick(orig)
  }
  const handleEdgeClick: EdgeMouseHandler = (_e, edge) => {
    if (!onEdgeClick) return
    // We synthesize the edge id as source->target::idx; find the source
    // WorkflowEdge by matching source + target. (Multi-edges between the
    // same pair are not currently supported by NOF.)
    const orig = workflowEdges.find(
      (we) => we.source === edge.source && we.target === edge.target,
    )
    if (orig) onEdgeClick(orig)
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
        onEdgeClick={handleEdgeClick}
      >
        <Background gap={24} />
        <MiniMap pannable zoomable />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}
