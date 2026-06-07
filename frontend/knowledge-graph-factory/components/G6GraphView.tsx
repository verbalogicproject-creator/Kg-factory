/**
 * Commit 11 — G6 v5 topology renderer.
 *
 * Drop-in replacement for the React Flow GraphView, gated behind a
 * localStorage toggle so we can ship it dark and progressively enable.
 * Set `localStorage.setItem('kg-renderer', 'g6')` to opt in.
 *
 * Why G6 instead of React Flow?
 *   * React Flow is a *node editor* — it shines for low-volume graphs
 *     (≤ 100 nodes) where users hand-edit positions. On 1770-node
 *     web-components it murders the main thread.
 *   * G6 is a *topology renderer* — built for ≥ 1k node graphs with
 *     force-directed auto-layout, GPU-friendly rendering, and built-in
 *     clustering/heatmap overlays.
 *
 * What this commit ships:
 *   * Single `fetchGraphView()` round-trip → render
 *   * Force-directed layout (default)
 *   * Click-select with state propagation back to host
 *   * Listen on `kg-canvas-resize` (Commit 10 dispatched event) →
 *     graph.setSize() + fitView() so panel/orientation changes
 *     don't leave the canvas mis-sized
 *
 * What Commit 12 adds:
 *   * Community detection overlay
 *   * RAG-path highlight (last query's traversed nodes)
 *   * Health-overlay (centrality from /api/graph/view?include_metrics=true)
 *   * WS race-on-load catchup so directives queued during load
 *     replay after first paint
 */

import React, { useEffect, useRef, useState, useCallback } from 'react';
import { Graph } from '@antv/g6';
import { fetchGraphView } from '../services/apiClient';
import type { GraphView as GraphViewPayload } from '../types';
import { getNodeColor } from '../utils/colors';

// Shape compatible with the legacy React Flow handler in Layout.tsx,
// which reads `element.data.nodeData` / `element.data.edgeData`. We
// wrap our G6 click into this shape so the host doesn't need to know
// which renderer is mounted.
type LegacyClickShape = {
  id: string;
  data: { nodeData?: unknown; edgeData?: unknown };
};

interface G6GraphViewProps {
  // `unknown` here matches React Flow's Node | Edge; the host casts
  // back via the `data.nodeData|edgeData` pattern. Wider type is
  // intentional — we don't want to drag a reactflow type into a
  // non-react-flow component.
  onElementClick: (element: unknown, type: 'node' | 'edge') => void;
  onPaneClick: () => void;
  highlightNodes?: string[];
  selectedNodes?: string[];
  onSelectionChange?: (selectedNodeIds: string[]) => void;
  reloadKey?: number;
}

// Renderer toggle: localStorage flag, default off.
// Layout.tsx reads this to decide which renderer to mount.
export function isG6RendererEnabled(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    return window.localStorage.getItem('kg-renderer') === 'g6';
  } catch {
    return false;
  }
}

// Commit 12: opt-in overlay mode. Currently supports 'degree' (color
// nodes by degree centrality from /api/graph/view?include_metrics=true).
// Set localStorage `kg-renderer-overlay=degree` to enable.
//
// Communities + RAG paths are deferred — communities want a backend
// detection pass, and RAG paths want a "last query" cache that the
// chat panel doesn't yet emit. The plumbing here is ready for both
// (just add overlay='community'|'rag-path' and a paint pass).
function readOverlayMode(): 'none' | 'degree' {
  if (typeof window === 'undefined') return 'none';
  try {
    const v = window.localStorage.getItem('kg-renderer-overlay');
    return v === 'degree' ? 'degree' : 'none';
  } catch { return 'none'; }
}

// Map a [0..1] degree score to a viridis-like gradient. Low = navy,
// high = cyan. Chosen because it's the centrality colormap convention
// in NetworkX/Gephi — recognizable to graph practitioners.
function degreeToColor(score: number): string {
  const t = Math.max(0, Math.min(1, score));
  // navy (#1d2671) → teal (#4ec9b0)
  const r = Math.round(0x1d + (0x4e - 0x1d) * t);
  const g = Math.round(0x26 + (0xc9 - 0x26) * t);
  const b = Math.round(0x71 + (0xb0 - 0x71) * t);
  return `rgb(${r}, ${g}, ${b})`;
}

const G6GraphView: React.FC<G6GraphViewProps> = ({
  onElementClick,
  onPaneClick,
  highlightNodes = [],
  selectedNodes = [],
  onSelectionChange,
  reloadKey = 0,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const graphRef = useRef<Graph | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Bootstrap the graph instance + initial data fetch. We deliberately
  // do this in one effect — G6 v5's Graph needs the container element
  // mounted, and we want to avoid the React Flow pattern of mount-then-fetch
  // (which flashes an empty canvas while waiting for the API).
  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      setIsLoading(true);
      setError(null);
      try {
        const overlay = readOverlayMode();
        // Commit 12: when overlay='degree', single fetch now pulls
        // metrics too — single round-trip instead of mount-then-fetch.
        const payload: GraphViewPayload = await fetchGraphView({
          limit: 5000,
          include_metrics: overlay === 'degree',
        });
        if (cancelled || !containerRef.current) return;

        // Map API shape → G6 shape. G6 v5 uses { id, data: {...}, style: {...} }.
        // We seed positions if saved, otherwise force-layout will place.
        const positionMap = new Map(payload.positions.map(p => [p.node_id, p]));
        const degreeMap: Record<string, number> =
          overlay === 'degree' && payload.metrics?.degree
            ? payload.metrics.degree
            : {};

        const g6Nodes = payload.nodes.map(n => {
          const pos = positionMap.get(n.id);
          // Fill priority: degree overlay (when active) > type-based color
          // (semantic groups visible at a glance) > flat fallback.
          const fillColor = overlay === 'degree' && n.id in degreeMap
            ? degreeToColor(degreeMap[n.id])
            : getNodeColor(n.type);
          return {
            id: n.id,
            data: { type: n.type, name: n.name },
            style: {
              labelText: n.name,
              labelFill: '#e6e9ee',
              labelFontSize: 11,
              // Default to NO label — 308 simultaneous labels are unreadable.
              // The hover/selected states (see node.state below) bring the
              // label back when the user actually wants it.
              labelOpacity: 0,
              fill: fillColor,
            },
            // If we have a saved position, freeze the node there. Otherwise
            // force-layout assigns one on first tick.
            ...(pos ? { x: pos.x, y: pos.y } : {}),
          };
        });

        // Drop orphan edges: SQLite doesn't enforce foreign keys (per
        // import_sqlite_to_postgres.py's orphan filter, 89 of 609 edges
        // in the integrated graph point at nodes that no longer exist).
        // React Flow tolerates this silently; G6 throws
        // "Node not found for id: …" and refuses to render anything.
        const validIds = new Set(g6Nodes.map(n => n.id));
        const g6Edges = payload.edges
          .filter(e =>
            validIds.has(e.from_node) && validIds.has(e.to_node)
          )
          .map(e => ({
            id: e.id,
            source: e.from_node,
            target: e.to_node,
            data: { type: e.type, weight: e.weight ?? 0.5 },
            // Dim edges — at 308 nodes / ~430 visible edges they should
            // be background context, not foreground noise. Hover/select
            // states (see edge.state below) brighten them when the user
            // is investigating a specific path.
            style: { stroke: '#5a6478', lineWidth: 0.6, strokeOpacity: 0.28 },
          }));

        const graph = new Graph({
          container: containerRef.current,
          autoFit: 'view',
          data: { nodes: g6Nodes, edges: g6Edges },
          layout: payload.positions.length === payload.nodes.length
            ? undefined  // every node has a saved position; skip layout
            : { type: 'force', preventOverlap: true, nodeSize: 30 },
          node: {
            type: 'circle',
            style: {
              size: 18,
              labelPlacement: 'bottom',
              labelBackground: true,
              labelBackgroundFill: 'rgba(7, 16, 28, 0.85)',
              labelBackgroundRadius: 4,
              labelPadding: [2, 6],
            },
            state: {
              // hover + selected bring the label back to full opacity and
              // lift the node so it reads above the field of edges.
              selected: {
                fill: '#4ec9b0',
                lineWidth: 2,
                stroke: '#fff',
                labelOpacity: 1,
                size: 22,
              },
              hover: { labelOpacity: 1, size: 20 },
              highlight: { fill: '#dcdcaa', stroke: '#fff', labelOpacity: 1 },
            },
          },
          edge: {
            type: 'line',
            state: {
              // edges connected to a selected/hovered node light up so the
              // user can see the local neighbourhood without the whole
              // field glowing.
              selected: { stroke: '#4ec9b0', strokeOpacity: 0.95, lineWidth: 1.4 },
              hover: { strokeOpacity: 0.7, lineWidth: 1 },
            },
          },
          behaviors: [
            'drag-canvas',
            'zoom-canvas',
            'click-select',
            { type: 'hover-activate', state: 'hover' },
          ],
        });

        // Wire events → host callbacks.
        // Wrap raw API objects in the legacy `{ id, data: { nodeData|edgeData } }`
        // shape so Layout.tsx's existing handler doesn't need a branch.
        graph.on('node:click', (evt: any) => {
          const nodeId = evt.target.id;
          const node = payload.nodes.find(n => n.id === nodeId);
          if (node) {
            const shim: LegacyClickShape = {
              id: nodeId,
              data: { nodeData: node },
            };
            onElementClick(shim, 'node');
          }
          if (onSelectionChange) onSelectionChange([nodeId]);
        });
        graph.on('edge:click', (evt: any) => {
          const edgeId = evt.target.id;
          const edge = payload.edges.find(e => e.id === edgeId);
          if (edge) {
            const shim: LegacyClickShape = {
              id: edgeId,
              data: { edgeData: edge },
            };
            onElementClick(shim, 'edge');
          }
        });
        graph.on('canvas:click', () => {
          onPaneClick();
          if (onSelectionChange) onSelectionChange([]);
        });

        await graph.render();
        graphRef.current = graph;
        if (cancelled) {
          graph.destroy();
          return;
        }
        setIsLoading(false);
      } catch (err) {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : String(err));
        setIsLoading(false);
      }
    }

    bootstrap();

    return () => {
      cancelled = true;
      if (graphRef.current) {
        try { graphRef.current.destroy(); } catch { /* swallow */ }
        graphRef.current = null;
      }
    };
  }, [reloadKey, onElementClick, onPaneClick, onSelectionChange]);

  // Commit 10 contract: respond to kg-canvas-resize.
  // The event fires 350ms after panel toggles + on window/orientation
  // change. G6 needs both setSize() (re-layout the canvas DOM) AND
  // fitView() (re-fit content to new viewport).
  const handleResize = useCallback(() => {
    const graph = graphRef.current;
    const container = containerRef.current;
    if (!graph || !container) return;
    try {
      graph.setSize(container.clientWidth, container.clientHeight);
      graph.fitView();
    } catch { /* graph mid-destroy etc — non-fatal */ }
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    window.addEventListener('kg-canvas-resize', handleResize);
    return () => window.removeEventListener('kg-canvas-resize', handleResize);
  }, [handleResize]);

  // Auto-layout: when the AutoLayoutButton fires kg-auto-layout, swap
  // the layout algorithm to a fresh force run. G6 v5 reuses positions
  // unless we explicitly re-layout, so this is the deliberate "throw
  // out cached positions, rebalance" affordance.
  useEffect(() => {
    if (typeof window === 'undefined') return;
    async function handler() {
      const graph = graphRef.current;
      if (!graph) return;
      try {
        graph.setLayout({
          type: 'force',
          preventOverlap: true,
          nodeSize: 30,
          linkDistance: 70,
        });
        await graph.layout();
        graph.fitView();
      } catch { /* graph mid-destroy etc — non-fatal */ }
    }
    window.addEventListener('kg-auto-layout', handler);
    return () => window.removeEventListener('kg-auto-layout', handler);
  }, []);

  // Selection sync — host can drive selection from outside (e.g.,
  // from chat panel "highlight these nodes" or directive dispatcher).
  useEffect(() => {
    const graph = graphRef.current;
    if (!graph || isLoading) return;
    try {
      // Clear + re-apply selected state.
      const allNodes = graph.getNodeData();
      for (const n of allNodes) {
        graph.setElementState(
          n.id,
          selectedNodes.includes(String(n.id)) ? ['selected'] : [],
        );
      }
    } catch { /* mid-render */ }
  }, [selectedNodes, isLoading]);

  // Highlight sync (chat: "look at node X"). Distinct from selection.
  useEffect(() => {
    const graph = graphRef.current;
    if (!graph || isLoading || highlightNodes.length === 0) return;
    try {
      for (const id of highlightNodes) {
        graph.setElementState(id, ['highlight']);
      }
    } catch { /* mid-render */ }
  }, [highlightNodes, isLoading]);

  return (
    <div className="kg-g6-graph-view" style={{ width: '100%', height: '100%', position: 'relative' }}>
      {isLoading && (
        <div className="kg-g6-loading" style={{
          position: 'absolute', inset: 0, display: 'flex',
          alignItems: 'center', justifyContent: 'center',
          color: '#888', fontSize: 13,
        }}>
          Loading topology…
        </div>
      )}
      {error && (
        <div className="kg-g6-error" style={{
          position: 'absolute', inset: 0, display: 'flex',
          alignItems: 'center', justifyContent: 'center',
          color: '#e57373', fontSize: 13, padding: 16, textAlign: 'center',
        }}>
          G6 render failed: {error}
        </div>
      )}
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
    </div>
  );
};

export default G6GraphView;
