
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

  // Percentile-bounded fit: ignore outlier positions (drag-gesture
  // accidents on touch screens) when computing the initial viewport.
  // Falls back to raw fitView if too few nodes have saved positions
  // — the grid-fallback layout has no outliers to filter.
  const fitToPercentile = useCallback((instance: ReactFlowInstance) => {
    const rfNodes = instance.getNodes();
    if (rfNodes.length < 8) {
      instance.fitView({ padding: 0.15, duration: 220 });
      return;
    }
    const xs = rfNodes.map((n) => n.position.x).sort((a, b) => a - b);
    const ys = rfNodes.map((n) => n.position.y).sort((a, b) => a - b);
    const pick = (arr: number[], p: number) =>
      arr[Math.min(arr.length - 1, Math.max(0, Math.floor(arr.length * p)))];
    const minX = pick(xs, 0.05);
    const maxX = pick(xs, 0.95);
    const minY = pick(ys, 0.05);
    const maxY = pick(ys, 0.95);
    const boxW = Math.max(maxX - minX, 200);
    const boxH = Math.max(maxY - minY, 200);
    const vp = (instance as any).viewportInitialized
      ? document.querySelector('.kg-flow') as HTMLElement | null
      : null;
    const W = vp?.clientWidth ?? window.innerWidth;
    const H = vp?.clientHeight ?? window.innerHeight;
    const padding = 0.15;
    const zoom = Math.min(
      (W * (1 - 2 * padding)) / boxW,
      (H * (1 - 2 * padding)) / boxH,
      1.6,
    );
    const cx = minX + boxW / 2;
    const cy = minY + boxH / 2;
    instance.setViewport(
      { x: W / 2 - cx * zoom, y: H / 2 - cy * zoom, zoom },
      { duration: 280 },
    );
  }, []);

  // Wire React Flow to the kg-canvas-resize event Layout.tsx dispatches
  // when panels open/close. fitToPercentile (not raw fitView) so a stray
  // outlier position can't collapse the viewport again.
  useEffect(() => {
    if (!rfInstance) return;
    const handler = () => fitToPercentile(rfInstance);
    window.addEventListener('kg-canvas-resize', handler);
    return () => window.removeEventListener('kg-canvas-resize', handler);
  }, [rfInstance, fitToPercentile]);

  // Trigger the percentile fit once after the initial node set lands.
  // fitView prop on ReactFlow runs on mount with whatever nodes exist
  // then — usually empty because loading is async. This effect refits
  // after nodes arrive and ignores outliers.
  useEffect(() => {
    if (!rfInstance || nodes.length === 0) return;
    const t = setTimeout(() => fitToPercentile(rfInstance), 80);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rfInstance, nodes.length]);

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
      // Refit so the new layout fills the viewport. After dagre, all
      // positions are well-behaved so percentile-fit and fitView agree,
      // but using fitToPercentile keeps the call site uniform.
      setTimeout(() => fitToPercentile(rfInstance!), 50);
    }
    window.addEventListener('kg-auto-layout', handler);
    return () => window.removeEventListener('kg-auto-layout', handler);
  }, [rfInstance, fitToPercentile]);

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
