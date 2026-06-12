import { useState } from 'react';

interface Props {
  onSubmit: (text: string) => void;
  disabled: boolean;
  sessionId: string;
  backendHealthy: boolean | null;
}

export function InputArea({ onSubmit, disabled, sessionId, backendHealthy }: Props) {
  const [text, setText] = useState('');

  function handleSubmit() {
    const trimmed = text.trim();
    if (!trimmed) return;
    onSubmit(trimmed);
    setText('');
  }

  function handleKey(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      handleSubmit();
    }
  }

  const dotColor =
    backendHealthy === null ? '#f59e0b' :
    backendHealthy ? '#22c55e' : '#ef4444';

  const dotTitle =
    backendHealthy === null ? 'Checking backend...' :
    backendHealthy ? 'Backend healthy' : 'Backend unreachable';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontSize: '11px', color: '#6b7280' }}>
          Session: <span style={{ fontFamily: 'monospace', color: '#9ca3af' }}>
            poc-seam-b-{sessionId.slice(0, 8)}…
          </span>
        </span>
        <span
          title={dotTitle}
          style={{
            width: '10px', height: '10px', borderRadius: '50%',
            backgroundColor: dotColor, display: 'inline-block', cursor: 'default',
          }}
        />
      </div>

      <textarea
        value={text}
        onChange={e => setText(e.target.value)}
        onKeyDown={handleKey}
        disabled={disabled}
        placeholder="Describe what you want to do… (Ctrl+Enter to submit)"
        rows={4}
        style={{
          width: '100%', resize: 'vertical', boxSizing: 'border-box',
          background: '#111118', color: '#e5e7eb', border: '1px solid #374151',
          borderRadius: '6px', padding: '10px 12px', fontSize: '14px',
          fontFamily: 'inherit', outline: 'none',
          opacity: disabled ? 0.5 : 1,
        }}
      />

      <button
        onClick={handleSubmit}
        disabled={disabled || !text.trim()}
        style={{
          alignSelf: 'flex-start', padding: '8px 20px',
          background: disabled || !text.trim() ? '#1e1b4b' : '#4f46e5',
          color: disabled || !text.trim() ? '#6b7280' : '#fff',
          border: 'none', borderRadius: '6px', cursor: disabled || !text.trim() ? 'not-allowed' : 'pointer',
          fontSize: '14px', fontWeight: 600, transition: 'background 0.15s',
        }}
      >
        Ask Gemini
      </button>
    </div>
  );
}
