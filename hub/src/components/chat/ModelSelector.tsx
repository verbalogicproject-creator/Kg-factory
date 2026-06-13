/**
 * ModelSelector — per-track model dropdown.
 *
 * Stage 0 ships three options: Aria | Gemini | Claude. Aria-mode is a
 * placeholder (the voice provider mounts in Stage 1). Gemini-mode is
 * also a stub for Stage 0 unless the Hub already has a text path
 * (currently it doesn't). Claude-mode is the only one that routes
 * through claude-bridge end-to-end (AC-S0-17).
 *
 * The choice is persisted on the next outbound message via its
 * `model_id` field — NOT in localStorage. The context's message log is
 * the only source of truth for "what model handled this track."
 */

import type { ChangeEvent } from 'react';

export type ModelId = 'aria' | 'gemini' | 'claude';

export const MODEL_OPTIONS: { id: ModelId; label: string }[] = [
  { id: 'aria', label: 'Aria' },
  { id: 'gemini', label: 'Gemini' },
  { id: 'claude', label: 'Claude' },
];

export interface ModelSelectorProps {
  value: ModelId;
  onChange: (next: ModelId) => void;
}

export function ModelSelector({ value, onChange }: ModelSelectorProps) {
  const handleChange = (e: ChangeEvent<HTMLSelectElement>) => {
    onChange(e.target.value as ModelId);
  };
  return (
    <select
      value={value}
      onChange={handleChange}
      style={{
        background: '#0e1116',
        color: '#e8eef7',
        border: '1px solid #2a3a5e',
        borderRadius: 4,
        padding: '4px 8px',
        fontSize: 12,
        fontFamily: 'system-ui, -apple-system, sans-serif',
      }}
    >
      {MODEL_OPTIONS.map((opt) => (
        <option key={opt.id} value={opt.id}>
          {opt.label}
        </option>
      ))}
    </select>
  );
}
