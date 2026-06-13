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

import { useCallback } from 'react';
import type { CanvasActions, CanvasState } from '../canvas/viewport';
import { nextGridPosition } from '../canvas/layout';
import { DEFAULT_NODE_TYPE } from '../nodes/node-registry';
import type { StudioEmitter } from '../sag-adapter';

export interface NodeStudioBindings {
  /** AC-S0-03 — add a node and emit node_studio.node_added. */
  addNode(label: string, node_type?: string): Promise<string>;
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

  return { addNode };
}
