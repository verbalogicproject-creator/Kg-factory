/**
 * Node-type registry — maps node_type strings to React renderers.
 *
 * Stage 0 ships with 'default' only (pre-plan interview locked this).
 * Stage 2 (rag-graph-pipeline) and Stage 3 (agentic-studio) extend the
 * registry by passing their own components to <NodeStudio nodeTypes={...}>.
 *
 * The registry's shape MUST match what @xyflow/react's nodeTypes prop
 * expects: { [type_id]: ComponentType<NodeProps> }.
 */

import type { ComponentType } from 'react';
import type { NodeProps } from '@xyflow/react';
import { DefaultNode } from './default-node';

export const DEFAULT_NODE_TYPE = 'default';

export const DEFAULT_NODE_TYPES: Record<string, ComponentType<NodeProps>> = {
  [DEFAULT_NODE_TYPE]: DefaultNode,
};

export type NodeTypeId = string;

export function isKnownNodeType(
  registry: Record<string, ComponentType<NodeProps>>,
  type_id: NodeTypeId,
): boolean {
  return type_id in registry;
}
