/**
 * DefaultNode — the fallback renderer for any node_type the registry
 * doesn't know about, plus the only renderer that ships in Stage 0.
 *
 * Per the pre-plan interview, Stage 0 ships with one node_type ('default')
 * — the substrate doesn't pre-commit to a vocabulary. Stage 2
 * (rag-graph-pipeline) and Stage 3 (agentic-studio) bring typed nodes
 * via the same node-registry.
 */

import { Handle, Position, type NodeProps } from '@xyflow/react';
import type { CanvasNodeData } from '../canvas/viewport';
import { THEME } from '../canvas/theme';

export function DefaultNode({ data, selected }: NodeProps) {
  const d = data as CanvasNodeData;
  return (
    <div
      style={{
        background: THEME.nodeFill,
        border: `2px solid ${selected ? THEME.nodeStrokeSelected : THEME.nodeStroke}`,
        borderRadius: 6,
        padding: '8px 14px',
        color: THEME.nodeText,
        fontFamily: 'system-ui, -apple-system, sans-serif',
        fontSize: 13,
        minWidth: 120,
      }}
    >
      <Handle type="target" position={Position.Top} />
      <div>{d.label || '(untitled)'}</div>
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
}
