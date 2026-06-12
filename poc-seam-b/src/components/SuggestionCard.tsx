import type { SuggestionState } from '../types.ts';

interface Props {
  state: SuggestionState;
  onConfirm: () => void;
  onReject: () => void;
  onClear: () => void;
}

export function SuggestionCard({ state, onConfirm, onReject, onClear }: Props) {
  if (state.status === 'idle' || state.status === 'loading' || !state.suggestion) {
    if (state.status === 'loading') {
      return (
        <div style={cardStyle}>
          <span style={{ color: '#9ca3af', fontSize: '14px' }}>Calling Gemini…</span>
        </div>
      );
    }
    if (state.status === 'error') {
      return (
        <div style={{ ...cardStyle, borderColor: '#7f1d1d' }}>
          <span style={{ color: '#f87171', fontSize: '13px' }}>
            Error: {state.errorMessage}
          </span>
        </div>
      );
    }
    return null;
  }

  const { suggestion, traceId, inFlight } = state;
  const isAmbiguous = suggestion.isAmbiguous;

  return (
    <div style={{ ...cardStyle, borderColor: isAmbiguous ? '#7f1d1d' : '#312e81' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '12px' }}>
        <span style={{ fontSize: '11px', fontWeight: 700, letterSpacing: '0.08em', color: isAmbiguous ? '#f87171' : '#a5b4fc' }}>
          {isAmbiguous ? 'AMBIGUOUS' : 'SUGGESTED OPERATION'}
        </span>
        <span style={{
          fontSize: '12px', fontWeight: 600,
          color: suggestion.confidence >= 0.8 ? '#4ade80' : suggestion.confidence >= 0.6 ? '#facc15' : '#f87171',
          background: '#1a1a2e', padding: '2px 8px', borderRadius: '4px',
        }}>
          {(suggestion.confidence * 100).toFixed(0)}% confidence
        </span>
      </div>

      <Row label="Operation" value={suggestion.operation || '—'} mono />
      <Row label="Arguments" value={JSON.stringify(suggestion.args, null, 2)} mono />
      <Row label="Your text" value={`"${suggestion.rawText}"`} />
      {traceId && <Row label="Trace ID" value={`${traceId.slice(0, 13)}…`} mono />}

      {isAmbiguous && (
        <div style={{ marginTop: '10px', padding: '8px 12px', background: '#1a0a0a', borderRadius: '4px', border: '1px solid #450a0a' }}>
          <div style={{ color: '#f87171', fontSize: '12px', fontWeight: 600 }}>
            AMBIGUOUS — cannot confirm
          </div>
          <div style={{ color: '#9ca3af', fontSize: '12px', marginTop: '2px' }}>
            Reason: {suggestion.ambiguousReason}
          </div>
        </div>
      )}

      {state.errorMessage && (
        <div style={{ marginTop: '8px', color: '#f87171', fontSize: '12px' }}>
          SAG error: {state.errorMessage}
        </div>
      )}

      <div style={{ display: 'flex', gap: '10px', marginTop: '14px' }}>
        {!isAmbiguous && (
          <>
            <ActionButton
              label={inFlight ? 'Sending…' : 'Confirm'}
              onClick={onConfirm}
              disabled={inFlight}
              color="#4f46e5"
            />
            <ActionButton
              label="Reject"
              onClick={onReject}
              disabled={inFlight}
              color="#b45309"
            />
          </>
        )}
        {isAmbiguous && (
          <ActionButton label="Clear" onClick={onClear} disabled={false} color="#374151" />
        )}
      </div>
    </div>
  );
}

function Row({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div style={{ display: 'flex', gap: '10px', marginBottom: '6px', alignItems: 'flex-start' }}>
      <span style={{ color: '#6b7280', fontSize: '12px', minWidth: '72px', flexShrink: 0 }}>{label}:</span>
      <span style={{
        color: '#d1d5db', fontSize: '12px',
        fontFamily: mono ? 'monospace' : 'inherit',
        whiteSpace: 'pre-wrap', wordBreak: 'break-all',
      }}>{value}</span>
    </div>
  );
}

function ActionButton({ label, onClick, disabled, color }: { label: string; onClick: () => void; disabled: boolean; color: string }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={{
        padding: '7px 18px', background: disabled ? '#1f2937' : color,
        color: disabled ? '#6b7280' : '#fff', border: 'none', borderRadius: '5px',
        cursor: disabled ? 'not-allowed' : 'pointer', fontSize: '13px', fontWeight: 600,
        transition: 'background 0.15s',
      }}
    >
      {label}
    </button>
  );
}

const cardStyle: React.CSSProperties = {
  background: '#0f0f1a',
  border: '1px solid #312e81',
  borderRadius: '8px',
  padding: '16px',
  marginTop: '16px',
};
