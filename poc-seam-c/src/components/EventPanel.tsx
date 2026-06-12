import { useEffect, useMemo, useRef, useState } from 'react';
import type { SAGEvent } from '../types.ts';

interface Props {
  events: SAGEvent[];
  sessionId: string;
}

const kindColor = (kind: string): string => {
  if (kind.startsWith('gemini_suggester.')) return '#a5b4fc';
  if (kind.startsWith('skill_catalog.')) return '#5eead4';
  if (kind.startsWith('sag.')) return '#9ca3af';
  if (kind.startsWith('meta.')) return '#6b7280';
  return '#e5e7eb';
};

export function EventPanel({ events, sessionId }: Props) {
  const filtered = useMemo(
    () => events.filter((e) => e.session_id === sessionId),
    [events, sessionId],
  );
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const autoScrollRef = useRef(true);

  useEffect(() => {
    if (autoScrollRef.current && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [filtered.length]);

  const handleScroll = () => {
    if (!scrollRef.current) return;
    const el = scrollRef.current;
    autoScrollRef.current = el.scrollTop + el.clientHeight >= el.scrollHeight - 8;
  };

  const toggleExpand = (id: string) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  return (
    <section style={{
      background: '#0f1117', border: '1px solid #1f2937', borderRadius: 6,
      padding: 16, display: 'flex', flexDirection: 'column', minHeight: 0, flex: 1,
    }}>
      <header style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8,
      }}>
        <h2 style={{ margin: 0, fontSize: 13, color: '#e5e7eb', fontWeight: 600 }}>
          SAG Event Log
        </h2>
        <span style={{ fontSize: 10, color: '#6b7280' }}>
          session-filtered · {filtered.length} events
        </span>
      </header>

      {filtered.length === 0 ? (
        <div style={{
          padding: 16, fontSize: 12, color: '#6b7280', textAlign: 'center',
          border: '1px dashed #1f2937', borderRadius: 4,
        }}>
          No events yet. Type a request above to start.
        </div>
      ) : (
        <div
          ref={scrollRef}
          onScroll={handleScroll}
          style={{
            flex: 1, overflowY: 'auto',
            border: '1px solid #1f2937', borderRadius: 4,
            background: '#020617', fontFamily: 'monospace', fontSize: 11,
            minHeight: 200,
          }}
        >
          {filtered.map((e) => {
            const isOpen = expanded.has(e.event_id);
            const ts = e.timestamp.length >= 19 ? e.timestamp.slice(11, 19) : e.timestamp;
            return (
              <div
                key={e.event_id}
                style={{ borderBottom: '1px solid #1f2937', cursor: 'pointer' }}
                onClick={() => toggleExpand(e.event_id)}
              >
                <div style={{
                  display: 'grid',
                  gridTemplateColumns: '50px 1fr 90px 70px',
                  gap: 8, padding: '4px 8px', alignItems: 'baseline',
                }}>
                  <span style={{ color: '#4b5563' }}>#{e.sequence}</span>
                  <span style={{ color: kindColor(e.event_type) }}>{e.event_type}</span>
                  <span style={{ color: '#6b7280' }}>
                    {e.trace_id ? e.trace_id.slice(0, 8) + '…' : '—'}
                  </span>
                  <span style={{ color: '#4b5563' }}>{ts}</span>
                </div>
                {isOpen && (
                  <pre style={{
                    margin: 0, padding: '6px 12px', background: '#0a0a0f',
                    color: '#9ca3af', fontSize: 10, overflowX: 'auto',
                  }}>
{JSON.stringify({
  payload: e.payload,
  intent_user: e.intent_user,
  intent_ai: e.intent_ai,
  studio: e.studio,
  caller_id: e.caller_id,
}, null, 2)}
                  </pre>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
