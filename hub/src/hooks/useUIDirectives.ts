/**
 * useUIDirectives — observes meta.ui_directive SAG events and re-broadcasts
 * them as `window.dispatchEvent('sag:directive', detail)` so any component
 * anywhere in the tree can subscribe without provider boilerplate.
 *
 * This is the load-bearing piece that makes SAG bidirectional: events
 * already observe state (Hub → backend → AtlasConsole); this hook makes
 * them DIRECT state (Hub backend → CLI script → directive → Hub UI). Same
 * event protocol, two directions.
 *
 * Used by the SAG-driven dogfood demo at scripts/sag-dogfood-demo.py — a
 * Python script emits meta.ui_directive events with 5s pauses; the Hub
 * receives them via WebSocket; this hook turns them into window events;
 * components (agentic-studio canvas, narration banner) execute them.
 *
 * Eyal coined the design 2026-06-16: "the substrate has to drive its own
 * UI for it to be a real substrate, not just observability theater."
 */

import { useEffect, useRef } from 'react';
import type { SAGEvent } from '../types/sag';

export interface UIDirective {
  action: string;
  params: Record<string, unknown>;
  sequence: number;
  source_event_id: string;
}

/**
 * Mount once at the App level. Pass it the events array from useSAGEvents.
 *
 * On first run, marks all current events as "already seen" — we only act
 * on FUTURE directives. Otherwise a page refresh would replay every
 * directive in history.
 */
export function useUIDirectives(allEvents: SAGEvent[]): void {
  const seenRef = useRef<Set<string>>(new Set());
  const initializedRef = useRef(false);

  useEffect(() => {
    if (!initializedRef.current) {
      // Initial pass: mark everything currently in events as already seen.
      // Future events fall through to the dispatch path below.
      for (const e of allEvents) seenRef.current.add(e.id);
      initializedRef.current = true;
      return;
    }

    for (const e of allEvents) {
      if (seenRef.current.has(e.id)) continue;
      seenRef.current.add(e.id);

      // SAGEvent shape uses `kind` in some endpoints and `event_type` in
      // others depending on the path. Check both for robustness.
      const kind =
        (e as { kind?: string }).kind ??
        (e as unknown as { event_type?: string }).event_type;
      if (kind !== 'meta.ui_directive') continue;

      let payload: Record<string, unknown> = {};
      const raw = (e as unknown as { payload: unknown }).payload;
      if (typeof raw === 'string') {
        try {
          payload = JSON.parse(raw);
        } catch {
          continue;
        }
      } else if (raw && typeof raw === 'object') {
        payload = raw as Record<string, unknown>;
      }

      const action = typeof payload.action === 'string' ? payload.action : '';
      const params =
        payload.params && typeof payload.params === 'object'
          ? (payload.params as Record<string, unknown>)
          : {};

      if (!action) continue;

      const directive: UIDirective = {
        action,
        params,
        sequence: e.sequence,
        source_event_id: e.id,
      };

      window.dispatchEvent(
        new CustomEvent<UIDirective>('sag:directive', { detail: directive }),
      );
    }
  }, [allEvents]);
}
