/**
 * NodeEditor — sidebar inspector for the selected node.
 *
 * Stage 0: only renders when exactly one node is selected. Edits the
 * `label` field. Future iterations can expose more fields via a
 * field-registry — the wire contract (node_id, field, oldValue, newValue)
 * supports any string-keyed field already.
 */

import { useEffect, useState, type FormEvent } from 'react';
import type { Node } from '@xyflow/react';
import { THEME } from '../canvas/theme';
import type { CanvasNodeData } from '../canvas/viewport';

export interface NodeEditorProps {
  selectedNode: Node<CanvasNodeData> | null;
  onCommitField: (
    node_id: string,
    field: string,
    newValue: unknown,
  ) => Promise<unknown>;
}

export function NodeEditor({ selectedNode, onCommitField }: NodeEditorProps) {
  // Local draft of the label; only commits to bindings when the user
  // blurs or hits Enter. Lets the user pick a fresh value without
  // emitting one event per keystroke.
  const [draft, setDraft] = useState<string>(selectedNode?.data.label ?? '');

  useEffect(() => {
    setDraft(selectedNode?.data.label ?? '');
  }, [selectedNode?.id, selectedNode?.data.label]);

  if (!selectedNode) return null;

  const commit = async () => {
    if (draft === selectedNode.data.label) return;
    await onCommitField(selectedNode.id, 'label', draft);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void commit();
  };

  return (
    <div
      style={{
        position: 'absolute',
        top: 12,
        right: 12,
        zIndex: 10,
        background: '#1a1f2a',
        border: `1px solid ${THEME.nodeStroke}`,
        borderRadius: 6,
        padding: '8px 10px',
        color: THEME.nodeText,
        fontFamily: 'system-ui, -apple-system, sans-serif',
        minWidth: 220,
      }}
    >
      <div
        style={{
          fontSize: 11,
          textTransform: 'uppercase',
          letterSpacing: 0.5,
          opacity: 0.7,
          marginBottom: 6,
        }}
      >
        Editing {selectedNode.id.slice(0, 8)}
      </div>
      <form onSubmit={onSubmit}>
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={() => void commit()}
          style={{
            width: '100%',
            background: '#0e1116',
            color: THEME.nodeText,
            border: `1px solid ${THEME.nodeStroke}`,
            borderRadius: 4,
            padding: '4px 8px',
            fontSize: 13,
            boxSizing: 'border-box',
          }}
        />
      </form>
    </div>
  );
}
