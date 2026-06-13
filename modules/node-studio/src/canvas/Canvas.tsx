/**
 * Canvas.tsx — React Flow root.
 *
 * Purely presentational. The studio root (studio.tsx, C7) owns canvas
 * state via useCanvasState and wires interaction handlers (add/remove/
 * edit/connect) that emit SAG events.
 *
 * Selection changes are reported up via onSelectionChange so the studio
 * root can debounce + emit node_studio.node_selected.
 */

import { useCallback } from 'react';
import {
  Background,
  Controls,
  ReactFlow,
  type Connection,
  type Edge,
  type Node,
  type NodeChange,
  type EdgeChange,
  type OnSelectionChangeParams,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { THEME } from './theme';
import type { CanvasNodeData } from './viewport';

export interface CanvasProps {
  nodes: Node<CanvasNodeData>[];
  edges: Edge[];
  onNodesChange: (changes: NodeChange[]) => void;
  onEdgesChange: (changes: EdgeChange[]) => void;
  onConnect: (connection: Connection) => void;
  onSelectionChange: (selectedNodeIds: string[]) => void;
  onPaneClick?: () => void;
}

export function Canvas({
  nodes,
  edges,
  onNodesChange,
  onEdgesChange,
  onConnect,
  onSelectionChange,
  onPaneClick,
}: CanvasProps) {
  const handleSelectionChange = useCallback(
    (params: OnSelectionChangeParams) => {
      onSelectionChange(params.nodes.map((n) => n.id));
    },
    [onSelectionChange],
  );

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        background: THEME.backgroundColor,
      }}
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        onSelectionChange={handleSelectionChange}
        onPaneClick={onPaneClick}
        fitView
        proOptions={{ hideAttribution: true }}
      >
        <Background gap={24} color="#1f2730" />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
