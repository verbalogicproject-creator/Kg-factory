/**
 * AtlasConsole — collapsible error-console drawer for Atlas v2.
 *
 * Polls GET /api/atlas/snapshot every 5 s and surfaces unresolved errors
 * with occurrence counts, first/last-seen timestamps, and a Resolve button.
 * Stack traces expand on click. Ctrl+` toggles open/closed from anywhere.
 *
 * AC surface: AC-S0-13 live verification — the error dedup is visible here.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, ChevronDown, ChevronUp, X } from 'lucide-react';
import { getSnapshot, resolveError, type AtlasErrorRow } from '../api/atlas';

interface AtlasConsoleProps {
  sessionId: string;
}

function relTime(ts: number): string {
  const diffMs = Date.now() - ts * 1000;
  if (diffMs < 60_000) return `${Math.round(diffMs / 1000)}s ago`;
  if (diffMs < 3_600_000) return `${Math.round(diffMs / 60_000)}m ago`;
  return `${Math.round(diffMs / 3_600_000)}h ago`;
}

export function AtlasConsole({ sessionId }: AtlasConsoleProps) {
  const [open, setOpen] = useState(false);
  const [errors, setErrors] = useState<AtlasErrorRow[]>([]);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [resolving, setResolving] = useState<Set<number>>(new Set());
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const poll = useCallback(async () => {
    try {
      const snap = await getSnapshot(sessionId, { limit_errors: 50 });
      setErrors(snap.unresolved_errors);
    } catch {
      // backend down — keep last known list, don't crash
    }
  }, [sessionId]);

  useEffect(() => {
    void poll();
    intervalRef.current = setInterval(poll, 5_000);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [poll]);

  // Ctrl+` global hotkey
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.key === '`') {
        e.preventDefault();
        setOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, []);

  const handleResolve = useCallback(
    async (id: number) => {
      setResolving((s) => new Set(s).add(id));
      try {
        await resolveError(id);
        setErrors((cur) => cur.filter((e) => e.id !== id));
      } finally {
        setResolving((s) => {
          const next = new Set(s);
          next.delete(id);
          return next;
        });
      }
    },
    [],
  );

  const count = errors.length;

  return (
    <div
      style={{
        position: 'fixed',
        bottom: 40, // above TransportBar
        right: 12,
        zIndex: 900,
        width: open ? 420 : 'auto',
        fontFamily: 'system-ui, -apple-system, sans-serif',
        fontSize: 12,
      }}
    >
      {/* Toggle button */}
      <button
        onClick={() => setOpen((v) => !v)}
        title="Atlas error console (Ctrl+`)"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          background: count > 0 ? '#2a1a1a' : '#1a1f2a',
          border: `1px solid ${count > 0 ? '#8b2020' : '#2a3a5e'}`,
          borderRadius: open ? '6px 6px 0 0' : 6,
          padding: '4px 10px',
          color: count > 0 ? '#ff6b6b' : '#8899aa',
          cursor: 'pointer',
          fontSize: 12,
          marginLeft: 'auto',
          width: 'fit-content',
        }}
      >
        <AlertTriangle size={13} />
        <span>Atlas Console</span>
        {count > 0 && (
          <span
            style={{
              background: '#8b2020',
              color: '#fff',
              borderRadius: 10,
              padding: '0 6px',
              fontSize: 10,
              fontWeight: 'bold',
            }}
          >
            {count}
          </span>
        )}
        {open ? <ChevronDown size={12} /> : <ChevronUp size={12} />}
      </button>

      {/* Drawer */}
      {open && (
        <div
          style={{
            background: '#0e1116',
            border: '1px solid #2a3a5e',
            borderTop: 'none',
            borderRadius: '0 0 6px 6px',
            maxHeight: 320,
            overflowY: 'auto',
          }}
        >
          {count === 0 ? (
            <div style={{ padding: 16, color: '#556677', textAlign: 'center' }}>
              No unresolved errors
            </div>
          ) : (
            errors.map((err) => (
              <div
                key={err.id}
                style={{
                  borderBottom: '1px solid #1a2a3a',
                  padding: '8px 10px',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'flex-start',
                    gap: 8,
                  }}
                >
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ color: '#ff6b6b', fontWeight: 600 }}>
                      {err.error_type}
                    </div>
                    <div
                      style={{
                        color: '#c8d8e8',
                        marginTop: 2,
                        wordBreak: 'break-word',
                      }}
                    >
                      {err.message}
                    </div>
                    <div style={{ color: '#556677', marginTop: 3 }}>
                      ×{err.occurrences} · last {relTime(err.last_seen)}
                      {err.studio_id
                        ? ` · ${err.studio_id}`
                        : ''}
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: 4, flexShrink: 0 }}>
                    <button
                      onClick={() =>
                        setExpandedId((id) => (id === err.id ? null : err.id))
                      }
                      title="Toggle stack trace"
                      style={iconBtnStyle}
                    >
                      {expandedId === err.id ? (
                        <ChevronUp size={12} />
                      ) : (
                        <ChevronDown size={12} />
                      )}
                    </button>
                    <button
                      onClick={() => handleResolve(err.id)}
                      disabled={resolving.has(err.id)}
                      title="Mark resolved"
                      style={{ ...iconBtnStyle, color: '#4ea0ff' }}
                    >
                      <X size={12} />
                    </button>
                  </div>
                </div>
                {expandedId === err.id && (
                  <pre
                    style={{
                      marginTop: 6,
                      padding: '6px 8px',
                      background: '#0a0e14',
                      border: '1px solid #1a2a3a',
                      borderRadius: 4,
                      fontSize: 10,
                      color: '#8899aa',
                      overflowX: 'auto',
                      maxHeight: 120,
                      overflowY: 'auto',
                    }}
                  >
                    {err.stack_trace || '(no stack trace)'}
                  </pre>
                )}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

const iconBtnStyle: React.CSSProperties = {
  background: 'none',
  border: '1px solid #2a3a5e',
  borderRadius: 4,
  color: '#8899aa',
  cursor: 'pointer',
  padding: '2px 4px',
  display: 'flex',
  alignItems: 'center',
};
