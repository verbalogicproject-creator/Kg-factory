import { useEffect, useRef, useState } from 'react';
import type { SAGEvent } from '../types.ts';

interface Props {
  events: SAGEvent[];
  sessionId: string;
}

const KIND_COLOR: Record<string, string> = {
  gemini: '#818cf8',   // indigo
  sag: '#2dd4bf',      // teal
  meta: '#9ca3af',     // gray
};

function kindColor(kind: string): string {
  const prefix = kind.split('.')[0];
  return KIND_COLOR[prefix] ?? '#d1d5db';
}

function shortTs(ts: string): string {
  // "2026-06-12T17:01:23.456789+00:00" → "17:01:23"
  try {
    return new Date(ts).toISOString().slice(11, 19);
  } catch {
    return ts.slice(0, 8);
  }
}

export function EventPanel({ events, sessionId }: Props) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [sessionOnly, setSessionOnly] = useState(false);
  const [autoScroll, setAutoScroll] = useState(true);
  const bottomRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const displayed = sessionOnly
    ? events.filter(e => e.session_id === sessionId)
    : events;

  // Auto-scroll to bottom when new events arrive, only if user hasn't scrolled up
  useEffect(() => {
    if (!autoScroll) return;
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [displayed.length, autoScroll]);

  function handleScroll() {
    const el = containerRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
    setAutoScroll(atBottom);
  }

  function toggleExpand(eventId: string) {
    setExpanded(prev => {
      const next = new Set(prev);
      if (next.has(eventId)) next.delete(eventId);
      else next.add(eventId);
      return next;
    });
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
        <span style={{ fontSize: '13px', fontWeight: 700, color: '#9ca3af', letterSpacing: '0.06em' }}>
          SAG EVENT LOG
        </span>
        <label style={{ fontSize: '11px', color: '#6b7280', cursor: 'pointer', display: 'flex', gap: '4px', alignItems: 'center' }}>
          <input
            type="checkbox"
            checked={sessionOnly}
            onChange={e => setSessionOnly(e.target.checked)}
            style={{ cursor: 'pointer' }}
          />
          session only
        </label>
      </div>

      <div
        ref={containerRef}
        onScroll={handleScroll}
        style={{
          flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '2px',
          fontFamily: 'monospace', fontSize: '12px',
        }}
      >
        {displayed.length === 0 ? (
          <span style={{ color: '#4b5563', padding: '12px 0' }}>
            No events yet. Type a command above to start.
          </span>
        ) : (
          displayed.map(evt => {
            const color = kindColor(evt.event_type);
            const isOpen = expanded.has(evt.event_id);
            const payloadObj = evt.payload;

            return (
              <div
                key={evt.event_id}
                onClick={() => toggleExpand(evt.event_id)}
                style={{
                  cursor: 'pointer', padding: '5px 8px', borderRadius: '4px',
                  background: isOpen ? '#111118' : 'transparent',
                  borderLeft: `3px solid ${color}`,
                  transition: 'background 0.1s',
                }}
              >
                <div style={{ display: 'flex', gap: '10px', alignItems: 'baseline' }}>
                  <span style={{ color: '#4b5563', minWidth: '30px' }}>#{evt.sequence}</span>
                  <span style={{ color, flex: 1 }}>{evt.event_type}</span>
                  <span style={{ color: '#6b7280', minWidth: '60px' }}>
                    {evt.trace_id ? evt.trace_id.slice(0, 8) + '…' : '—'}
                  </span>
                  <span style={{ color: '#4b5563' }}>{shortTs(evt.timestamp)}</span>
                </div>
                {isOpen && (
                  <pre style={{
                    margin: '6px 0 2px 38px', color: '#9ca3af', fontSize: '11px',
                    whiteSpace: 'pre-wrap', wordBreak: 'break-all',
                  }}>
                    {JSON.stringify(payloadObj, null, 2)}
                  </pre>
                )}
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>

      {!autoScroll && (
        <button
          onClick={() => { setAutoScroll(true); bottomRef.current?.scrollIntoView({ behavior: 'smooth' }); }}
          style={{
            marginTop: '6px', padding: '4px', background: '#1e1b4b', border: 'none',
            borderRadius: '4px', color: '#a5b4fc', fontSize: '11px', cursor: 'pointer',
          }}
        >
          ↓ scroll to latest
        </button>
      )}
    </div>
  );
}
