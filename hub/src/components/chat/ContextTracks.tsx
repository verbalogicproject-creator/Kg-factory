/**
 * ContextTracks — the FL-Studio-mixer track list for the Hub's chat.
 *
 * Each context is one track. Stage 0 auto-creates a "default" track on
 * Hub launch (R8 mitigation per completion doc §9). Users can add new
 * tracks via the "+" button.
 *
 * Track switching just sets the active context_id in parent state; the
 * message list and model selector below the tracks update accordingly.
 */

import { useState } from 'react';
import { Plus, X } from 'lucide-react';
import type { AtlasContext } from '../../api/atlas';

export interface ContextTracksProps {
  contexts: AtlasContext[];
  activeContextId: string | null;
  onSelect: (context_id: string) => void;
  onCreateTrack: (name: string) => Promise<void>;
  onDeleteTrack?: (context_id: string) => Promise<void>;
}

export function ContextTracks({
  contexts,
  activeContextId,
  onSelect,
  onCreateTrack,
  onDeleteTrack,
}: ContextTracksProps) {
  const [adding, setAdding] = useState(false);
  const [draftName, setDraftName] = useState('');

  const commitNewTrack = async () => {
    const name = draftName.trim();
    if (!name) {
      setAdding(false);
      return;
    }
    await onCreateTrack(name);
    setDraftName('');
    setAdding(false);
  };

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 4,
        padding: 8,
        borderBottom: '1px solid #2a3a5e',
        background: '#1a1f2a',
      }}
    >
      <div
        style={{
          fontSize: 10,
          letterSpacing: 0.6,
          textTransform: 'uppercase',
          color: '#9aa6bb',
          marginBottom: 4,
        }}
      >
        Context tracks
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
        {contexts.map((ctx) => {
          const active = ctx.id === activeContextId;
          return (
            <div
              key={ctx.id}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 4,
                background: active ? '#4ea0ff' : '#0e1116',
                color: active ? '#0e1116' : '#e8eef7',
                border: '1px solid #2a3a5e',
                borderRadius: 4,
                padding: '3px 8px',
                fontSize: 12,
                cursor: 'pointer',
              }}
              onClick={() => onSelect(ctx.id)}
            >
              <span>{ctx.name}</span>
              {onDeleteTrack && contexts.length > 1 && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    void onDeleteTrack(ctx.id);
                  }}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: 'inherit',
                    padding: 0,
                    cursor: 'pointer',
                  }}
                  aria-label={`delete track ${ctx.name}`}
                >
                  <X size={10} />
                </button>
              )}
            </div>
          );
        })}
        {adding ? (
          <input
            autoFocus
            type="text"
            value={draftName}
            onChange={(e) => setDraftName(e.target.value)}
            onBlur={() => void commitNewTrack()}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void commitNewTrack();
              if (e.key === 'Escape') {
                setAdding(false);
                setDraftName('');
              }
            }}
            placeholder="track name"
            style={{
              background: '#0e1116',
              color: '#e8eef7',
              border: '1px solid #2a3a5e',
              borderRadius: 4,
              padding: '3px 8px',
              fontSize: 12,
              width: 120,
            }}
          />
        ) : (
          <button
            type="button"
            onClick={() => setAdding(true)}
            style={{
              background: '#0e1116',
              color: '#e8eef7',
              border: '1px dashed #2a3a5e',
              borderRadius: 4,
              padding: '3px 8px',
              fontSize: 12,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: 4,
            }}
            aria-label="add new track"
          >
            <Plus size={10} /> new track
          </button>
        )}
      </div>
    </div>
  );
}
