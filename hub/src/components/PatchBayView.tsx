import React, { useMemo } from 'react';
import { ReactFlow, Background, Controls, MarkerType } from '@xyflow/react';
import type { Node, Edge } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import type { SAGEvent } from '../types/sag';
import { Network } from 'lucide-react';

interface PatchBayViewProps {
  loadedStudios: string[];
  events: SAGEvent[];
}

export const PatchBayView: React.FC<PatchBayViewProps> = ({ loadedStudios, events }) => {
  // 1. Reconstruct routing edges from events
  const signalRoutes = useMemo(() => {
    const routesMap: Record<string, { count: number; lastPayloadType?: string; ts?: string }> = {};

    events.forEach((ev) => {
      if (ev.kind === 'sag.signal_routed' && ev.payload) {
        const from = ev.payload.from_studio;
        const to = ev.payload.to_studio;
        if (from && to) {
          const key = `${from}->${to}`;
          if (!routesMap[key]) {
            routesMap[key] = { count: 0 };
          }
          routesMap[key].count += 1;
          routesMap[key].lastPayloadType = ev.payload.payload_type || 'any';
          routesMap[key].ts = ev.timestamp;
        }
      }
    });

    return routesMap;
  }, [events]);

  // 2. Generate nodes (loaded studios)
  const flowNodes: Node[] = useMemo(() => {
    return loadedStudios.map((studioId, index) => {
      // Simple circular layout
      const angle = (index / Math.max(1, loadedStudios.length)) * 2 * Math.PI;
      const radius = 180;
      const x = 250 + radius * Math.cos(angle);
      const y = 200 + radius * Math.sin(angle);

      return {
        id: studioId,
        type: 'default',
        data: { label: studioId.toUpperCase() },
        position: { x, y },
        style: {
          background: '#0a0a14',
          color: '#e2e8f0',
          border: '1px solid rgba(99, 102, 241, 0.4)',
          borderRadius: '8px',
          fontFamily: 'monospace',
          fontSize: '12px',
          boxShadow: '0 0 10px rgba(99, 102, 241, 0.15)',
          padding: '10px 15px',
        },
      };
    });
  }, [loadedStudios]);

  // 3. Generate edges
  const flowEdges: Edge[] = useMemo(() => {
    return Object.entries(signalRoutes).map(([key, data]) => {
      const [from, to] = key.split('->');
      return {
        id: key,
        source: from,
        target: to,
        label: `${data.count} signals`,
        labelStyle: { fill: '#14b8a6', fontFamily: 'monospace', fontSize: '10px', fillOpacity: 0.8 },
        labelBgStyle: { fill: '#0a0a0f', fillOpacity: 0.9 },
        animated: true,
        style: { stroke: '#6366f1', strokeWidth: 2 },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: '#6366f1',
        },
      };
    });
  }, [signalRoutes]);

  if (loadedStudios.length === 0) {
    return (
      <div className="patch-bay-empty">
        <Network size={32} />
        <p>No studios loaded. Load studios in the Session Pane to see wiring.</p>
      </div>
    );
  }

  return (
    <div className="patch-bay-container">
      <ReactFlow
        nodes={flowNodes}
        edges={flowEdges}
        fitView
        nodesDraggable={true}
        nodesConnectable={false}
        elementsSelectable={true}
      >
        <Background color="#6366f1" gap={16} size={1} style={{ opacity: 0.05 }} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
};
