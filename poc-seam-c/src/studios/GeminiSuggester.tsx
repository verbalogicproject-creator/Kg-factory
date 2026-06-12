import { useState, useCallback } from 'react';
import type { SAGEvent, StudioState, SuggestionUiState } from '../types.ts';

interface Props {
  studioState: StudioState;
  suggestion: SuggestionUiState;
  events: SAGEvent[];
  onSubmit: (text: string) => void | Promise<void>;
  onConfirm: () => void | Promise<void>;
  onReject: () => void | Promise<void>;
  onClear: () => void;
  onRetry: () => void;
}

const stateDot = (state: StudioState): { color: string; label: string } => {
  if (state === 'loaded') return { color: '#22c55e', label: 'loaded' };
  if (state === 'errored') return { color: '#ef4444', label: 'errored' };
  return { color: '#6b7280', label: 'loading' };
};

export function GeminiSuggester({ studioState, suggestion, onSubmit, onConfirm, onReject, onClear, onRetry }: Props) {
  const [text, setText] = useState('');
  const dot = stateDot(studioState);

  const handleSubmit = useCallback(() => {
    const trimmed = text.trim();
    if (!trimmed) return;
    void onSubmit(trimmed);
    setText('');
  }, [text, onSubmit]);

  const submitDisabled =
    studioState !== 'loaded' ||
    suggestion.status === 'loading' ||
    suggestion.status === 'pending' ||
    suggestion.status === 'ambiguous' ||
    suggestion.inFlight;

  return (
    <section style={{
      background: '#0f1117', border: '1px solid #1f2937', borderRadius: 6,
      padding: 16, display: 'flex', flexDirection: 'column', gap: 12,
    }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span style={{
          width: 8, height: 8, borderRadius: '50%', background: dot.color, display: 'inline-block',
        }} aria-label={dot.label} />
        <h2 style={{ margin: 0, fontSize: 13, color: '#a5b4fc', fontWeight: 600 }}>
          GeminiSuggester
        </h2>
        <span style={{ fontSize: 10, color: '#4b5563' }}>(LLM-backed)</span>
      </header>

      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Describe what skills to load… (e.g. 'load the rag ones')"
        disabled={submitDisabled}
        rows={3}
        style={{
          width: '100%', boxSizing: 'border-box',
          background: '#020617', color: '#e5e7eb',
          border: '1px solid #1f2937', borderRadius: 4,
          padding: 8, fontFamily: 'inherit', fontSize: 13,
          resize: 'vertical',
        }}
      />
      <button
        onClick={handleSubmit}
        disabled={submitDisabled}
        style={{
          background: submitDisabled ? '#1f2937' : '#4338ca',
          color: '#e5e7eb', border: 'none', borderRadius: 4,
          padding: '8px 14px', fontSize: 12, fontWeight: 600,
          cursor: submitDisabled ? 'not-allowed' : 'pointer',
          alignSelf: 'flex-start',
        }}
      >
        {suggestion.status === 'loading' ? 'Asking Gemini…' : 'Ask Gemini'}
      </button>

      {suggestion.status === 'pending' && suggestion.suggestion && (
        <div style={{
          background: '#0a0a0f', border: '1px solid #312e81', borderRadius: 4, padding: 12,
          fontSize: 12,
        }}>
          <div style={{ color: '#a5b4fc', fontWeight: 700, marginBottom: 6 }}>SUGGESTED OPERATION</div>
          <div style={{ color: '#9ca3af' }}>
            <div><strong style={{ color: '#e5e7eb' }}>target:</strong> skill_catalog</div>
            <div><strong style={{ color: '#e5e7eb' }}>op:</strong> select_skills</div>
            <div><strong style={{ color: '#e5e7eb' }}>ids:</strong> [{suggestion.suggestion.ids.join(', ')}]</div>
            <div><strong style={{ color: '#e5e7eb' }}>confidence:</strong>{' '}
              <span style={{ color: suggestion.suggestion.confidence >= 0.8 ? '#22c55e' : '#f59e0b' }}>
                {suggestion.suggestion.confidence.toFixed(2)}
              </span>
            </div>
            <div><strong style={{ color: '#e5e7eb' }}>trace_id:</strong>{' '}
              <code style={{ color: '#6b7280' }}>{suggestion.traceId?.slice(0, 8) ?? ''}…</code>
            </div>
          </div>
          <div style={{ display: 'flex', gap: 8, marginTop: 10 }}>
            <button
              onClick={() => void onConfirm()}
              disabled={suggestion.inFlight}
              style={{
                background: '#4338ca', color: '#e5e7eb', border: 'none', borderRadius: 4,
                padding: '6px 12px', fontSize: 12, cursor: 'pointer',
              }}
            >Confirm</button>
            <button
              onClick={() => void onReject()}
              disabled={suggestion.inFlight}
              style={{
                background: 'transparent', color: '#f59e0b', border: '1px solid #f59e0b',
                borderRadius: 4, padding: '6px 12px', fontSize: 12, cursor: 'pointer',
              }}
            >Reject</button>
          </div>
        </div>
      )}

      {suggestion.status === 'ambiguous' && (
        <div style={{
          background: '#1f1b15', border: '1px solid #92400e', borderRadius: 4, padding: 12,
          fontSize: 12,
        }}>
          <div style={{ color: '#fbbf24', fontWeight: 700, marginBottom: 4 }}>AMBIGUOUS</div>
          <div style={{ color: '#fde68a' }}>
            {suggestion.suggestion?.ambiguousReason ?? 'reason unknown'}
          </div>
          <button
            onClick={onClear}
            style={{
              background: 'transparent', color: '#fbbf24', border: '1px solid #92400e',
              borderRadius: 4, padding: '6px 12px', fontSize: 12, cursor: 'pointer', marginTop: 8,
            }}
          >Clear</button>
        </div>
      )}

      {suggestion.status === 'error' && (
        <div style={{
          background: '#1c0a0a', border: '1px solid #7f1d1d', borderRadius: 4, padding: 12,
          fontSize: 12,
        }}>
          <div style={{ color: '#fca5a5', fontWeight: 700, marginBottom: 4 }}>API ERROR</div>
          <div style={{ color: '#fecaca' }}>{suggestion.errorMessage ?? 'unknown error'}</div>
          <button
            onClick={onRetry}
            style={{
              background: 'transparent', color: '#fca5a5', border: '1px solid #7f1d1d',
              borderRadius: 4, padding: '6px 12px', fontSize: 12, cursor: 'pointer', marginTop: 8,
            }}
          >Retry</button>
        </div>
      )}
    </section>
  );
}
