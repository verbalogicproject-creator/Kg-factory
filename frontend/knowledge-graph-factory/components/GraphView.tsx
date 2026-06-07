
import React, { useState, useEffect, useCallback, useMemo } from 'react';
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  Node,
  Edge,
  MarkerType,
  NodeChange,
  ReactFlowInstance,
  SelectionMode,
} from 'reactflow';
import {
  fetchNodes,
  fetchEdges,
  fetchNodePositions,
  saveNodePositionsBatch,
  NodePosition
} from '../services/apiClient';
import { getNodeColor } from '../utils/colors';
import type { ApiNode, ApiEdge } from '../types';

interface GraphViewProps {
  onElementClick: (element: Node | Edge, type: 'node' | 'edge') => void;
  onPaneClick: () => void;
  highlightNodes?: string[];
  selectedNodes?: string[];
  onSelectionChange?: (selectedNodeIds: string[]) => void;
  reloadKey?: number;
}

const GraphView: React.FC<GraphViewProps> = ({
  onElementClick,
  onPaneClick,
  highlightNodes = [],
  selectedNodes = [],
  onSelectionChange,
  reloadKey = 0
}) => {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [savedPositions, setSavedPositions] = useState<Map<string, { x: number; y: number }>>(new Map());
  const [rfInstance, setRfInstance] = useState<ReactFlowInstance | null>(null);

  // Wire React Flow to the kg-canvas-resize event Layout.tsx dispatches
  // when panels open/close. The event has been firing since Commit 10
  // (cycle 14) — nothing was listening before, which is why the canvas
  // appeared crushed against an edge when the inspector opened. fitView
  // with a small padding leaves room for the panel-tab affordance.
  useEffect(() => {
    if (!rfInstance) return;
    const handler = () => rfInstance.fitView({ padding: 0.15, duration: 220 });
    window.addEventListener('kg-canvas-resize', handler);
    return () => window.removeEventListener('kg-canvas-resize', handler);
  }, [rfInstance]);

  // Auto-layout: re-run dagre against the current node+edge set when
  // the user taps Re-layout. dagre ships transitively via @antv/g6 so
  // there's no new dependency. Top-down hierarchy ('TB') reads well on
  // a phone in portrait — the graph flows toward the bottom nav.
  useEffect(() => {
    if (!rfInstance) return;
    async function handler() {
      const dagre = await import('dagre');
      const g = new dagre.graphlib.Graph({ compound: false });
      g.setGraph({ rankdir: 'TB', nodesep: 36, ranksep: 64 });
      g.setDefaultEdgeLabel(() => ({}));
      const rfNodes = rfInstance!.getNodes();
      const rfEdges = rfInstance!.getEdges();
      rfNodes.forEach((n) => g.setNode(n.id, { width: 160, height: 56 }));
      rfEdges.forEach((e) => g.setEdge(e.source, e.target));
      dagre.layout(g);
      const next = rfNodes.map((n) => {
        const { x, y } = g.node(n.id);
        return { ...n, position: { x: x - 80, y: y - 28 } };
      });
      rfInstance!.setNodes(next);
      // Refit so the new layout fills the viewport.
      setTimeout(
        () => rfInstance!.fitView({ padding: 0.18, duration: 320 }),
        50,
      );
    }
    window.addEventListener('kg-auto-layout', handler);
    return () => window.removeEventListener('kg-auto-layout', handler);
  }, [rfInstance]);

  const loadGraph = useCallback(async () => {
    setIsLoading(true);
    try {
      const [nodesData, edgesData, positionsData] = await Promise.all([
        fetchNodes({ limit: 200 }),
        fetchEdges({ limit: 500 }),
        fetchNodePositions().catch(() => [] as NodePosition[]),
      ]);

      // Build position map
      const posMap = new Map<string, { x: number; y: number }>();
      positionsData.forEach((pos: NodePosition) => {
        posMap.set(pos.node_id, { x: pos.x, y: pos.y });
      });
      setSavedPositions(posMap);

      const flowNodes = nodesData.nodes.map((node: ApiNode, index: number) => {
        const savedPos = posMap.get(node.id);
        const column = index % 12;
        const row = Math.floor(index / 12);
        return {
          id: node.id,
          data: { label: node.name, nodeData: node },
          position: savedPos || {
            x: column * 190 + (row % 2) * 72,
            y: row * 126,
          },
          style: {
            background: getNodeColor(node.type),
            color: '#f8f3e8',
            border: '1px solid rgba(248, 243, 232, 0.32)',
            borderRadius: '6px',
            padding: '9px 12px',
            fontSize: '12px',
            maxWidth: 180,
            boxShadow: '0 12px 36px rgba(0, 0, 0, 0.22)'
          },
        };
      });

      const flowEdges = edgesData.edges.map((edge: ApiEdge) => ({
        id: edge.id,
        source: edge.from_node,
        target: edge.to_node,
        data: { edgeData: edge },
        type: 'smoothstep',
        animated: false,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          width: 20,
          height: 20,
          color: '#8f9b8f',
        },
        style: {
          strokeWidth: 1.7,
          stroke: '#8f9b8f',
        },
      }));

      setNodes(flowNodes);
      setEdges(flowEdges);
    } catch (error) {
      console.error('Failed to load graph data:', error);
    } finally {
      setIsLoading(false);
    }
  }, [setNodes, setEdges]);

  useEffect(() => {
    loadGraph();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reloadKey]);

  // Save positions when nodes are dragged
  const handleNodeDragStop = useCallback((_: React.MouseEvent, node: Node) => {
    const positions: NodePosition[] = [{
      node_id: node.id,
      x: node.position.x,
      y: node.position.y,
    }];

    saveNodePositionsBatch(positions).catch(err => {
      console.error('Failed to save node position:', err);
    });
  }, []);

  // Handle selection changes
  const handleSelectionChange = useCallback((params: { nodes: Node[]; edges: Edge[] }) => {
    const selectedNodeIds = params.nodes.map(n => n.id);
    if (onSelectionChange) {
      onSelectionChange(selectedNodeIds);
    }
  }, [onSelectionChange]);

  const memoizedNodes = useMemo(() => {
    return nodes.map(node => {
      const isHighlighted = highlightNodes.includes(node.id);
      const isSelected = selectedNodes.includes(node.id);

      return {
        ...node,
        style: {
          ...node.style,
          border: isHighlighted ? '2px solid #f0b429' :
                  isSelected ? '2px solid #40c4aa' :
                  '1px solid rgba(248, 243, 232, 0.32)',
          boxShadow: isHighlighted ? '0 0 0 4px rgba(240, 180, 41, 0.22), 0 18px 44px rgba(0, 0, 0, 0.32)' :
                     isSelected ? '0 0 0 4px rgba(64, 196, 170, 0.20), 0 18px 44px rgba(0, 0, 0, 0.32)' :
                     node.style?.boxShadow
        },
      };
    });
  }, [nodes, highlightNodes, selectedNodes]);

  const handleNodeClick = useCallback((_: React.MouseEvent, node: Node) => {
    onElementClick(node, 'node');
  }, [onElementClick]);

  const handleEdgeClick = useCallback((_: React.MouseEvent, edge: Edge) => {
    onElementClick(edge, 'edge');
  }, [onElementClick]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full bg-gray-900">
        <div className="kg-loading">Loading graph workspace...</div>
      </div>
    );
  }

  return (
    <ReactFlow
      nodes={memoizedNodes}
      edges={edges}
      onNodesChange={onNodesChange}
      onEdgesChange={onEdgesChange}
      onNodeClick={handleNodeClick}
      onEdgeClick={handleEdgeClick}
      onPaneClick={onPaneClick}
      onNodeDragStop={handleNodeDragStop}
      onSelectionChange={handleSelectionChange}
      selectionMode={SelectionMode.Partial}
      multiSelectionKeyCode="Shift"
      panOnDrag={[1, 2]}
      selectNodesOnDrag={false}
      fitView
      onInit={setRfInstance}
      className="kg-flow"
    >
      <Background color="#355052" gap={18} />
      <Controls />
      <MiniMap
        className="kg-minimap"
        nodeColor={n => getNodeColor(n.data.nodeData.type)}
        maskColor="rgba(7, 16, 28, 0.78)"
        style={{ background: "rgba(13, 19, 26, 0.92)" }}
        pannable
        zoomable
      />
    </ReactFlow>
  );
};

export default GraphView;
