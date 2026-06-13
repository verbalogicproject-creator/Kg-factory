/**
 * AddNodeDialog — minimum-viable inline form for adding a node to the canvas.
 *
 * Stage 0: not a true modal — a small pinned form on the studio's chrome
 * (top-left). Type a label, hit Enter or click "Add". The handler
 * (provided by the studio root via useNodeStudioBindings) generates the
 * node_id, drops it at nextGridPosition, and emits node_studio.node_added.
 *
 * Future iterations can swap in a real modal or a click-to-place flow.
 * The wire contract (label string in, node_id string out) is what
 * matters; the visual chrome is replaceable.
 */

import { useState, type FormEvent } from 'react';
import { THEME } from '../canvas/theme';

export interface AddNodeDialogProps {
  onAdd: (label: string) => Promise<string>;
}

export function AddNodeDialog({ onAdd }: AddNodeDialogProps) {
  const [label, setLabel] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = label.trim();
    if (!trimmed || busy) return;
    setBusy(true);
    try {
      await onAdd(trimmed);
      setLabel('');
    } finally {
      setBusy(false);
    }
  };

  return (
    <form
      onSubmit={submit}
      style={{
        position: 'absolute',
        top: 12,
        left: 12,
        zIndex: 10,
        display: 'flex',
        gap: 8,
        background: '#1a1f2a',
        border: `1px solid ${THEME.nodeStroke}`,
        borderRadius: 6,
        padding: '6px 8px',
      }}
    >
      <input
        type="text"
        value={label}
        onChange={(e) => setLabel(e.target.value)}
        placeholder="new node label"
        disabled={busy}
        style={{
          background: '#0e1116',
          color: THEME.nodeText,
          border: `1px solid ${THEME.nodeStroke}`,
          borderRadius: 4,
          padding: '4px 8px',
          fontSize: 13,
          fontFamily: 'system-ui, -apple-system, sans-serif',
          minWidth: 220,
        }}
      />
      <button
        type="submit"
        disabled={!label.trim() || busy}
        style={{
          background: THEME.nodeStrokeSelected,
          color: '#0e1116',
          border: 'none',
          borderRadius: 4,
          padding: '4px 12px',
          fontSize: 13,
          fontWeight: 600,
          cursor: busy ? 'wait' : 'pointer',
        }}
      >
        {busy ? '…' : 'Add'}
      </button>
    </form>
  );
}
