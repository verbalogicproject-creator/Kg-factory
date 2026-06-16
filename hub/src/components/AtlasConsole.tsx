/**
 * AtlasConsole — collapsible error-console drawer for Atlas v2.
 *
 * Polls GET /api/atlas/snapshot every 5 s and surfaces unresolved errors
 * with occurrence counts, first/last-seen timestamps, and a Resolve button.
 * Stack traces expand on click. Ctrl+` toggles open/closed from anywhere.
 *
 * 2026-06-16 comprehensive-error cycle:
 *   - Severity badge per row (warn / error / fatal) — color-coded inline
 *     with the error_type so triage is one glance.
 *   - Severity counts in the toggle button (e.g. "Atlas Console 2·3·1").
 *   - Clickable severity-filter pills in the drawer header.
 *   - Breadcrumb event sequences shown above the stack trace when present
 *     (the recent_event_sequences field shipped in commit b580d35).
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, ChevronDown, ChevronUp, X } from 'lucide-react';
import {
  getSnapshot,
  resolveError,
  type AtlasErrorRow,
  type ErrorSeverity,
} from '../api/atlas';

interface AtlasConsoleProps {
  sessionId: string;
}

function relTime(ts: number): string {
  const diffMs = Date.now() - ts * 1000;
  if (diffMs < 60_000) return `${Math.round(diffMs / 1000)}s ago`;
  if (diffMs < 3_600_000) return `${Math.round(diffMs / 60_000)}m ago`;
  return `${Math.round(diffMs / 3_600_000)}h ago`;
}

// Severity → visual style. Picked to match the conventions React/Chrome
// devtools use (yellow=warn, red=error, magenta=fatal) so the colors
// translate the same meaning a developer is already used to.
const SEVERITY_VISUAL: Record<ErrorSeverity, {
  label: string;
  bg: string;
  border: string;
  fg: string;
}> = {
  warn:  { label: 'WARN',  bg: '#3a2e10', border: '#a07820', fg: '#f0c060' },
  error: { label: 'ERROR', bg: '#3a1818', border: '#8b2020', fg: '#ff6b6b' },
  fatal: { label: 'FATAL', bg: '#3a1030', border: '#a02078', fg: '#ff60c0' },
};

function severityOf(row: AtlasErrorRow): ErrorSeverity {
  // Legacy rows pre-migration may not carry the field; default to 'error'.
  const v = row.severity;
  return v === 'warn' || v === 'fatal' ? v : 'error';
}

/**
 * Parse recent_event_sequences (stored server-side as JSON text) into a
 * number[] safely. Empty string, null, undefined, or malformed JSON all
 * resolve to [] — never throws.
 */
function parseBreadcrumbs(raw: string | undefined): number[] {
  if (!raw) return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .map((n) => (typeof n === 'number' && Number.isFinite(n) ? n : null))
      .filter((n): n is number => n !== null);
  } catch {
    return [];
  }
}

export function AtlasConsole({ sessionId }: AtlasConsoleProps) {
  const [open, setOpen] = useState(false);
  const [errors, setErrors] = useState<AtlasErrorRow[]>([]);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [resolving, setResolving] = useState<Set<number>>(new Set());
  // null = no filter; otherwise show only rows of that severity.
  const [filterSeverity, setFilterSeverity] = useState<ErrorSeverity | null>(null);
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

  // Counts grouped by severity. Cheap to recompute; `errors` only changes
  // on poll (every 5s) or resolve.
  const countsBySeverity = useMemo(() => {
    const result: Record<ErrorSeverity, number> = { warn: 0, error: 0, fatal: 0 };
    for (const e of errors) {
      result[severityOf(e)]++;
    }
    return result;
  }, [errors]);

  const filteredErrors = useMemo(() => {
    if (filterSeverity === null) return errors;
    return errors.filter((e) => severityOf(e) === filterSeverity);
  }, [errors, filterSeverity]);

  const count = errors.length;
  // Highest severity present drives the toggle button's accent color so a
  // single fatal row is more visible than 20 warns.
  const dominantSeverity: ErrorSeverity | null =
    countsBySeverity.fatal > 0
      ? 'fatal'
      : countsBySeverity.error > 0
        ? 'error'
        : countsBySeverity.warn > 0
          ? 'warn'
          : null;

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
      {/* Toggle button — color matches the highest-severity row in the
          drawer (fatal > error > warn > clean). Per-severity counts chip
          inline so triage doesn't require opening the drawer. */}
      <button
        onClick={() => setOpen((v) => !v)}
        title="Atlas error console (Ctrl+`)"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          background: dominantSeverity ? SEVERITY_VISUAL[dominantSeverity].bg : '#1a1f2a',
          border: `1px solid ${
            dominantSeverity ? SEVERITY_VISUAL[dominantSeverity].border : '#2a3a5e'
          }`,
          borderRadius: open ? '6px 6px 0 0' : 6,
          padding: '4px 10px',
          color: dominantSeverity ? SEVERITY_VISUAL[dominantSeverity].fg : '#8899aa',
          cursor: 'pointer',
          fontSize: 12,
          marginLeft: 'auto',
          width: 'fit-content',
        }}
      >
        <AlertTriangle size={13} />
        <span>Atlas Console</span>
        {count > 0 && (
          <span style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
            {(['fatal', 'error', 'warn'] as const).map((sev) =>
              countsBySeverity[sev] > 0 ? (
                <span
                  key={sev}
                  title={`${countsBySeverity[sev]} ${sev}`}
                  style={{
                    background: SEVERITY_VISUAL[sev].border,
                    color: '#fff',
                    borderRadius: 10,
                    padding: '0 6px',
                    fontSize: 10,
                    fontWeight: 'bold',
                    lineHeight: '14px',
                  }}
                >
                  {countsBySeverity[sev]}
                </span>
              ) : null,
            )}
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
            maxHeight: 360,
            overflowY: 'auto',
          }}
        >
          {/* Filter row — click a severity pill to filter; click again to clear */}
          {count > 0 && (
            <div
              style={{
                display: 'flex',
                gap: 6,
                padding: '6px 10px',
                borderBottom: '1px solid #1a2a3a',
                background: '#0a0d12',
                position: 'sticky',
                top: 0,
                zIndex: 1,
              }}
            >
              <span style={{ color: '#556677', fontSize: 10, alignSelf: 'center' }}>
                FILTER
              </span>
              {(['fatal', 'error', 'warn'] as const).map((sev) => {
                const n = countsBySeverity[sev];
                const active = filterSeverity === sev;
                const v = SEVERITY_VISUAL[sev];
                return (
                  <button
                    key={sev}
                    onClick={() =>
                      setFilterSeverity((cur) => (cur === sev ? null : sev))
                    }
                    disabled={n === 0}
                    title={
                      active
                        ? `Showing ${sev} only — click to clear`
                        : n > 0
                          ? `Show only ${sev}`
                          : `No ${sev} errors`
                    }
                    style={{
                      background: active ? v.border : v.bg,
                      border: `1px solid ${v.border}`,
                      borderRadius: 3,
                      padding: '2px 8px',
                      fontSize: 10,
                      fontWeight: 600,
                      color: active ? '#fff' : v.fg,
                      cursor: n > 0 ? 'pointer' : 'not-allowed',
                      opacity: n > 0 ? 1 : 0.35,
                    }}
                  >
                    {v.label} · {n}
                  </button>
                );
              })}
              {filterSeverity !== null && (
                <button
                  onClick={() => setFilterSeverity(null)}
                  title="Clear filter"
                  style={{
                    background: 'transparent',
                    border: '1px solid #2a3a5e',
                    borderRadius: 3,
                    padding: '2px 8px',
                    fontSize: 10,
                    color: '#8899aa',
                    cursor: 'pointer',
                    marginLeft: 'auto',
                  }}
                >
                  CLEAR
                </button>
              )}
            </div>
          )}

          {count === 0 ? (
            <div style={{ padding: 16, color: '#556677', textAlign: 'center' }}>
              No unresolved errors
            </div>
          ) : filteredErrors.length === 0 ? (
            <div style={{ padding: 16, color: '#556677', textAlign: 'center' }}>
              No errors match the active filter
            </div>
          ) : (
            filteredErrors.map((err) => {
              const sev = severityOf(err);
              const sevVisual = SEVERITY_VISUAL[sev];
              const breadcrumbs = parseBreadcrumbs(err.recent_event_sequences);
              return (
                <div
                  key={err.id}
                  style={{
                    borderBottom: '1px solid #1a2a3a',
                    // Subtle left border accent in the severity color — makes
                    // the row scannable at a glance even when scrolled.
                    borderLeft: `3px solid ${sevVisual.border}`,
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
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: 6,
                          flexWrap: 'wrap',
                        }}
                      >
                        <span
                          style={{
                            background: sevVisual.bg,
                            border: `1px solid ${sevVisual.border}`,
                            color: sevVisual.fg,
                            fontSize: 9,
                            fontWeight: 700,
                            padding: '1px 5px',
                            borderRadius: 3,
                            letterSpacing: 0.5,
                            flexShrink: 0,
                          }}
                        >
                          {sevVisual.label}
                        </span>
                        <span style={{ color: sevVisual.fg, fontWeight: 600 }}>
                          {err.error_type}
                        </span>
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
                        {err.studio_id ? ` · ${err.studio_id}` : ''}
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: 4, flexShrink: 0 }}>
                      <button
                        onClick={() =>
                          setExpandedId((id) => (id === err.id ? null : err.id))
                        }
                        title="Toggle stack trace + breadcrumbs"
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
                    <div style={{ marginTop: 6 }}>
                      {breadcrumbs.length > 0 && (
                        <div
                          style={{
                            padding: '4px 8px',
                            background: '#0a0e14',
                            border: '1px solid #1a2a3a',
                            borderRadius: 4,
                            fontSize: 10,
                            color: '#8899aa',
                            marginBottom: 4,
                          }}
                        >
                          <span style={{ color: '#556677' }}>BREADCRUMBS</span>{' '}
                          {breadcrumbs.join(' → ')}
                        </div>
                      )}
                      <pre
                        style={{
                          margin: 0,
                          padding: '6px 8px',
                          background: '#0a0e14',
                          border: '1px solid #1a2a3a',
                          borderRadius: 4,
                          fontSize: 10,
                          color: '#8899aa',
                          overflowX: 'auto',
                          maxHeight: 160,
                          overflowY: 'auto',
                          whiteSpace: 'pre-wrap',
                        }}
                      >
                        {err.stack_trace || '(no stack trace)'}
                      </pre>
                    </div>
                  )}
                </div>
              );
            })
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
