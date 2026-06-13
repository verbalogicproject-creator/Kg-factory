/**
 * Position helpers for new nodes.
 *
 * Stage 0 minimum-viable: a simple grid placement for "add node" when the
 * user clicks "+" without specifying a position. Borrows the intent of
 * GraphView's grid-fallback layout but skips dagre — node-studio's first
 * users will hand-place nodes; auto-layout is a richer Stage-2 concern.
 */

import type { Node } from '@xyflow/react';
import type { CanvasNodeData } from './viewport';

const GRID_PITCH = 180;
const GRID_COLS = 6;

/**
 * Compute the next free position on a virtual grid given the existing
 * nodes' positions. Returns a slot the new node won't overlap with.
 */
export function nextGridPosition(
  existingNodes: Node<CanvasNodeData>[],
): { x: number; y: number } {
  const taken = new Set(
    existingNodes.map(
      (n) =>
        `${Math.round(n.position.x / GRID_PITCH)}|${Math.round(
          n.position.y / GRID_PITCH,
        )}`,
    ),
  );
  for (let row = 0; row < 100; row++) {
    for (let col = 0; col < GRID_COLS; col++) {
      if (!taken.has(`${col}|${row}`)) {
        return { x: col * GRID_PITCH, y: row * GRID_PITCH };
      }
    }
  }
  // Fallback — universe full.
  return { x: 0, y: 0 };
}
