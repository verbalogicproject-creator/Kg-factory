/**
 * Viewport state — the canvas's single source of truth for what's on it.
 *
 * Plain React state, no Zustand, matching the Hub's pattern. Returned as
 * a hook so consumers (Canvas.tsx, studio.tsx) get one stable shape.
 */

import { useCallback, useMemo, useState, type Dispatch, type SetStateAction } from 'react';
import type { Edge, Node } from '@xyflow/react';

export interface CanvasNodeData extends Record<string, unknown> {
  label: string;
  node_type: string;
}

export interface CanvasState {
  nodes: Node<CanvasNodeData>[];
  edges: Edge[];
  selectedNodeIds: string[];
}

export interface CanvasActions {
  addNode: (
    node_id: string,
    node_type: string,
    label: string,
    position: { x: number; y: number },
  ) => Node<CanvasNodeData>;
  removeNode: (node_id: string) => Node<CanvasNodeData> | undefined;
  editNodeField: (
    node_id: string,
    field: string,
    newValue: unknown,
  ) => { oldValue: unknown; newValue: unknown } | undefined;
  setSelection: (ids: string[]) => void;
  addEdge: (
    edge_id: string,
    source: string,
    target: string,
  ) => Edge | undefined;
  setNodes: Dispatch<SetStateAction<Node<CanvasNodeData>[]>>;
  setEdges: Dispatch<SetStateAction<Edge[]>>;
}

export function useCanvasState(): CanvasState & CanvasActions {
  const [nodes, setNodes] = useState<Node<CanvasNodeData>[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [selectedNodeIds, setSelectedNodeIds] = useState<string[]>([]);

  const addNode = useCallback(
    (
      node_id: string,
      node_type: string,
      label: string,
      position: { x: number; y: number },
    ): Node<CanvasNodeData> => {
      const node: Node<CanvasNodeData> = {
        id: node_id,
        position,
        data: { label, node_type },
      };
      setNodes((current) => [...current, node]);
      return node;
    },
    [],
  );

  const removeNode = useCallback(
    (node_id: string): Node<CanvasNodeData> | undefined => {
      let removed: Node<CanvasNodeData> | undefined;
      setNodes((current) => {
        removed = current.find((n) => n.id === node_id);
        return current.filter((n) => n.id !== node_id);
      });
      setEdges((current) =>
        current.filter((e) => e.source !== node_id && e.target !== node_id),
      );
      return removed;
    },
    [],
  );

  const editNodeField = useCallback(
    (
      node_id: string,
      field: string,
      newValue: unknown,
    ): { oldValue: unknown; newValue: unknown } | undefined => {
      let result: { oldValue: unknown; newValue: unknown } | undefined;
      setNodes((current) =>
        current.map((n) => {
          if (n.id !== node_id) return n;
          const oldValue = (n.data as Record<string, unknown>)[field];
          result = { oldValue, newValue };
          return {
            ...n,
            data: { ...n.data, [field]: newValue } as CanvasNodeData,
          };
        }),
      );
      return result;
    },
    [],
  );

  const setSelection = useCallback((ids: string[]) => {
    setSelectedNodeIds(ids);
  }, []);

  const addEdge = useCallback(
    (edge_id: string, source: string, target: string): Edge | undefined => {
      const edge: Edge = { id: edge_id, source, target };
      setEdges((current) => {
        // Reject duplicates by (source, target) — keep the canvas honest.
        if (current.some((e) => e.source === source && e.target === target)) {
          return current;
        }
        return [...current, edge];
      });
      return edge;
    },
    [],
  );

  // Memoize the return object so consumers can use it directly as a
  // useCallback / useEffect dependency without triggering infinite render
  // loops. Without this, a fresh literal is produced on every render, which
  // cascades through useNodeStudioBindings (where every callback depends on
  // `canvas`) → studio.tsx's bindings memo → Canvas's onSelectionChange
  // prop ref → React Flow's selection-notification path → setSelection →
  // re-render → "Maximum update depth exceeded" (browser.console_error
  // captured 2026-06-16, debugged from the stack trace stored in
  // sag_errors_dedup row id=4).
  //
  // Every action below is already useCallback([])-stable, and the three
  // state values are useState-stable; the only unstable thing was the
  // object literal itself.
  return useMemo(
    () => ({
      nodes,
      edges,
      selectedNodeIds,
      addNode,
      removeNode,
      editNodeField,
      setSelection,
      addEdge,
      setNodes,
      setEdges,
    }),
    [
      nodes,
      edges,
      selectedNodeIds,
      addNode,
      removeNode,
      editNodeField,
      setSelection,
      addEdge,
    ],
  );
}
