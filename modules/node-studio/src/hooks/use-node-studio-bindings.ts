/**
 * useNodeStudioBindings — wires viewport state mutations to SAG emits.
 *
 * Every interaction handler in nodes/ + edges/ goes through this hook so
 * the SAG event emit is co-located with the viewport mutation. That
 * co-location is the contract: a node never moves on the canvas without
 * a SAG event recording why.
 *
 * Each commit in C5/C6 adds one handler here, mirroring the per-AC
 * commit discipline (AC-S0-03..07 are one handler each).
 */

import { useCallback, useRef } from 'react';
import type { Connection } from '@xyflow/react';
import type { CanvasActions, CanvasState } from '../canvas/viewport';
import { nextGridPosition } from '../canvas/layout';
import { DEFAULT_NODE_TYPE } from '../nodes/node-registry';
import { confirmDeletion } from '../nodes/node-deletion';
import { canonicalize } from '../edges/edge-connector';
import type { StudioEmitter } from '../sag-adapter';

export interface NodeStudioBindings {
  /** AC-S0-03 — add a node and emit node_studio.node_added. */
  addNode(label: string, node_type?: string): Promise<string>;
  /** AC-S0-04 — remove one node (post-confirm) and emit node_studio.node_removed. */
  removeNode(node_id: string): Promise<boolean>;
  /** AC-S0-04 — remove the currently selected nodes (post-confirm). */
  removeSelectedNodes(): Promise<number>;
  /**
   * AC-S0-05 — edit a node field. Returns true if the value changed and
   * a node_studio.node_edited event was emitted (no-op if old === new).
   */
  editNodeField(node_id: string, field: string, newValue: unknown): Promise<boolean>;
  /**
   * AC-S0-06 — debounced selection report. Pass to <ReactFlow onSelectionChange>'s
   * upward callback; coalesces drag-select chatter into one node_selected
   * event with the latest set.
   */
  handleSelectionChange(node_ids: string[]): void;
  /**
   * AC-S0-07 — connect two nodes (the React Flow onConnect callback shape).
   * Generates the edge_id, drops the edge on the canvas, emits
   * node_studio.edge_added with payload {edge_id, source, target}.
   */
  handleConnect(connection: Connection): Promise<string | null>;
}

export function useNodeStudioBindings(
  emitter: StudioEmitter,
  canvas: CanvasState & CanvasActions,
): NodeStudioBindings {
  const addNode = useCallback(
    async (
      label: string,
      node_type: string = DEFAULT_NODE_TYPE,
    ): Promise<string> => {
      const node_id = crypto.randomUUID();
      const position = nextGridPosition(canvas.nodes);
      canvas.addNode(node_id, node_type, label, position);
      await emitter.emit('node_studio.node_added', {
        node_id,
        node_type,
        position,
      });
      return node_id;
    },
    [emitter, canvas],
  );

  const removeNode = useCallback(
    async (node_id: string): Promise<boolean> => {
      const node = canvas.nodes.find((n) => n.id === node_id);
      if (!node) return false;
      if (!confirmDeletion([(node.data as { label?: string }).label ?? ''])) {
        return false;
      }
      canvas.removeNode(node_id);
      await emitter.emit('node_studio.node_removed', { node_id });
      return true;
    },
    [emitter, canvas],
  );

  const removeSelectedNodes = useCallback(async (): Promise<number> => {
    if (canvas.selectedNodeIds.length === 0) return 0;
    const selected = canvas.nodes.filter((n) =>
      canvas.selectedNodeIds.includes(n.id),
    );
    if (selected.length === 0) return 0;
    const labels = selected.map(
      (n) => (n.data as { label?: string }).label ?? '',
    );
    if (!confirmDeletion(labels)) return 0;
    // Mutate viewport then emit per-node so each removal is its own fact.
    for (const n of selected) {
      canvas.removeNode(n.id);
      // Sequential await keeps the events in user-intent order.
      // eslint-disable-next-line no-await-in-loop
      await emitter.emit('node_studio.node_removed', { node_id: n.id });
    }
    return selected.length;
  }, [emitter, canvas]);

  const editNodeField = useCallback(
    async (
      node_id: string,
      field: string,
      newValue: unknown,
    ): Promise<boolean> => {
      const diff = canvas.editNodeField(node_id, field, newValue);
      if (!diff) return false;
      // No-op if the value didn't actually change — keeps the event log
      // clean (no node_edited spam from blur events where draft === current).
      if (diff.oldValue === diff.newValue) return false;
      await emitter.emit('node_studio.node_edited', {
        node_id,
        field,
        old_value: diff.oldValue,
        new_value: diff.newValue,
      });
      return true;
    },
    [emitter, canvas],
  );

  // Debounce selection (100ms) — drag-select fires onSelectionChange
  // many times in quick succession; one node_selected event per intent
  // is the right granularity for downstream deictic resolution in Stage 1.
  const selectionTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastEmittedSelection = useRef<string>('');
  const handleSelectionChange = useCallback(
    (node_ids: string[]) => {
      canvas.setSelection(node_ids);
      if (selectionTimer.current) clearTimeout(selectionTimer.current);
      selectionTimer.current = setTimeout(() => {
        selectionTimer.current = null;
        if (node_ids.length === 0) return;
        // Stable order so identical-but-shuffled selections don't re-emit.
        const sorted = [...node_ids].sort();
        const fingerprint = sorted.join('|');
        if (fingerprint === lastEmittedSelection.current) return;
        lastEmittedSelection.current = fingerprint;
        void emitter.emit('node_studio.node_selected', { node_ids: sorted });
      }, 100);
    },
    [emitter, canvas],
  );

  const handleConnect = useCallback(
    async (connection: Connection): Promise<string | null> => {
      const canon = canonicalize(connection);
      if (!canon) return null;
      // canvas.addEdge rejects duplicate (source, target) silently — if
      // it returns undefined we don't emit (canvas state didn't change,
      // so there's no fact to record).
      const added = canvas.addEdge(canon.edge_id, canon.source, canon.target);
      if (!added) return null;
      await emitter.emit('node_studio.edge_added', {
        edge_id: canon.edge_id,
        source: canon.source,
        target: canon.target,
      });
      return canon.edge_id;
    },
    [emitter, canvas],
  );

  return {
    addNode,
    removeNode,
    removeSelectedNodes,
    editNodeField,
    handleSelectionChange,
    handleConnect,
  };
}
