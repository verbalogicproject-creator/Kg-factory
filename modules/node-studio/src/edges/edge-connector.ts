/**
 * Edge-connector — translates React Flow's onConnect payload into the
 * canonical (edge_id, source, target) triple node-studio's SAG events
 * require.
 *
 * Stage 0 ignores sourceHandle/targetHandle (DefaultNode has one top
 * + one bottom handle, no multi-port semantics). Future studios that
 * need typed ports can extend the payload here without changing the
 * bindings.
 */

import type { Connection } from '@xyflow/react';

export interface CanonicalConnection {
  edge_id: string;
  source: string;
  target: string;
}

export function canonicalize(connection: Connection): CanonicalConnection | null {
  if (!connection.source || !connection.target) return null;
  if (connection.source === connection.target) return null; // no self-loops in Stage 0
  return {
    edge_id: crypto.randomUUID(),
    source: connection.source,
    target: connection.target,
  };
}
