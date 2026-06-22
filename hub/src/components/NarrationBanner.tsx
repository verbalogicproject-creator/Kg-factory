/**
 * NarrationBanner — fixed-top banner driven by SAG `meta.ui_directive`
 * events with action='narrate'. Used by the SAG-driven dogfood demo to
 * narrate what's about to happen before the next directive lands.
 *
 * Payload shape:
 *   {action: 'narrate', params: {text: string, duration_ms?: number}}
 *
 * Auto-dismisses after duration_ms (default 4500ms). Stacks visually if a
 * new narrate arrives while one is showing (replaces, not queues — the
 * latest message wins because the demo's pacing makes overlap meaningful).
 */

import { useEffect, useState } from 'react';
import type { UIDirective } from '../hooks/useUIDirectives';

interface Narration {
  text: string;
  expiresAt: number;
  source: number; // event sequence — used to dedupe React re-renders
}

const DEFAULT_DURATION_MS = 4500;

export function NarrationBanner(): React.ReactElement | null {
  const [active, setActive] = useState<Narration | null>(null);

  useEffect(() => {
    function onDirective(ev: Event): void {
      const detail = (ev as CustomEvent<UIDirective>).detail;
      if (!detail || detail.action !== 'narrate') return;

      const text = typeof detail.params.text === 'string' ? detail.params.text : '';
      if (!text) return;
      const duration =
        typeof detail.params.duration_ms === 'number'
          ? detail.params.duration_ms
          : DEFAULT_DURATION_MS;

      setActive({
        text,
        expiresAt: Date.now() + duration,
        source: detail.sequence,
      });
    }
    window.addEventListener('sag:directive', onDirective);
    return () => window.removeEventListener('sag:directive', onDirective);
  }, []);

  // Auto-dismiss timer
  useEffect(() => {
    if (!active) return;
    const ms = Math.max(0, active.expiresAt - Date.now());
    const t = setTimeout(() => {
      setActive((cur) =>
        cur && cur.source === active.source ? null : cur,
      );
    }, ms);
    return () => clearTimeout(t);
  }, [active]);

  if (!active) return null;

  return (
    <div
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        zIndex: 9999,
        pointerEvents: 'none',
        display: 'flex',
        justifyContent: 'center',
        padding: '10px 16px',
      }}
    >
      <div
        style={{
          background: 'linear-gradient(180deg, rgba(20,30,55,0.95), rgba(15,20,40,0.95))',
          color: '#dceaff',
          padding: '10px 20px',
          borderRadius: 8,
          fontFamily: 'system-ui, sans-serif',
          fontSize: 14,
          fontWeight: 500,
          boxShadow: '0 4px 20px rgba(0,0,0,0.4), 0 0 0 1px rgba(120,180,255,0.3)',
          maxWidth: 720,
          textAlign: 'center',
          animation: 'narration-fade-in 200ms ease-out',
        }}
      >
        <span style={{ opacity: 0.6, fontSize: 11, marginRight: 10, letterSpacing: 0.8 }}>
          SAG
        </span>
        {active.text}
      </div>
      <style>{`
        @keyframes narration-fade-in {
          from { opacity: 0; transform: translateY(-8px); }
          to   { opacity: 1; transform: translateY(0); }
        }
      `}</style>
    </div>
  );
}
