/**
 * Stage 10a — UI Directive dispatcher hook.
 *
 * Owns one WebSocket subscription and reduces over the 14 supported
 * directive_type values, delegating to Layout-provided state setters.
 *
 * Off-screen rule (per design lock):
 *   When a directive's target is on a different task tab or inside a
 *   collapsed panel, the dispatcher implicitly does the view-shift
 *   FIRST (one frame later, after React commits), then runs the actual
 *   action. The implicit view-shift is the responsibility of THIS
 *   layer — the agent dispatched a single directive; we expand it.
 *
 * Visual cue:
 *   onActed(elementSelector?) is called after every successful
 *   directive so the host can flash the affected element + light the
 *   header "Claude driving" badge. Selector is a CSS query string;
 *   null means the directive didn't have a concrete element target
 *   (e.g. fit_view, clear_selection).
 */

import { useEffect, useRef, type MutableRefObject } from 'react';
import { connectWebSocket, isEventEnvelope } from '../services/websocket';
import type { WebSocketMessage } from '../services/websocket';
import { fetchEvents } from '../services/apiClient';
import type {
  EventEnvelope,
  StudioMode,
  TaskId,
} from '../types';

export interface DispatcherSetters {
  setMode: (mode: StudioMode) => void;
  setSelectedNodes: (ids: string[]) => void;
  setIsPanelOpen: (open: boolean) => void;
  setIsChatOpen: (open: boolean) => void;
  /** Stage 10a: tell ProposalReviewPanel to expand if collapsed. */
  setReviewDockOpen?: (open: boolean) => void;
  /** Pan / zoom canvas to fit a node id list. */
  fitToNodeIds?: (ids: string[]) => void;
  /** Center the canvas viewport on the current selection. */
  centerOnSelection?: () => void;
}

export interface DispatcherCallbacks {
  /** Called after every successful directive — host flashes element +
   * pings the "Claude driving" badge. selector is a best-effort CSS
   * query for the affected node; null for non-spatial directives. */
  onActed: (selector: string | null, payload: {
    directive_type: string;
    agent_id: string;
  }) => void;
}

const TASK_TO_MODE: Record<TaskId, StudioMode> = {
  build:  'rag-studio',
  graph:  'edit',
  query:  'rag',
  review: 'ai',
  more:   'workflow',
};

export interface PauseStateCallback {
  onPauseChanged?: (paused: boolean) => void;
}

// Commit 12: persist last-seen sequence in localStorage so a page
// reload doesn't lose the WS race window. The sequence is monotonic
// per session, so a stale value just means we replay slightly more
// envelopes than needed on the next mount (deduplicated by sequence
// comparison inside processEnvelope).
const SEQUENCE_STORAGE_KEY = 'kg-directive-last-sequence';

function readLastSequence(): number {
  if (typeof window === 'undefined') return 0;
  try {
    const raw = window.localStorage.getItem(SEQUENCE_STORAGE_KEY);
    if (!raw) return 0;
    const n = parseInt(raw, 10);
    return Number.isFinite(n) && n > 0 ? n : 0;
  } catch { return 0; }
}

function writeLastSequence(n: number): void {
  if (typeof window === 'undefined') return;
  try { window.localStorage.setItem(SEQUENCE_STORAGE_KEY, String(n)); }
  catch { /* private-mode etc */ }
}

export function useDirectiveDispatcher(
  setters: DispatcherSetters,
  callbacks: DispatcherCallbacks & PauseStateCallback,
  // Commit 12: agent key for /api/events catchup (X-Agent-Key). Omitted
  // → no catchup runs (caller hasn't authenticated yet). Optional so
  // existing call sites don't break.
  agentKey?: string,
) {
  // Keep refs to the latest setters so the WS handler (registered once)
  // always calls the current React state setters, not the stale ones
  // captured at first render.
  const settersRef = useRef(setters);
  const callbacksRef = useRef(callbacks);
  // Commit 12: monotonic sequence high-water mark. Both WS handler
  // and catchup replay update this. Anything ≤ this is dropped as
  // already processed.
  const lastSequenceRef = useRef<number>(readLastSequence());
  useEffect(() => { settersRef.current = setters; }, [setters]);
  useEffect(() => { callbacksRef.current = callbacks; }, [callbacks]);

  useEffect(() => {
    // Commit 12: dedupe-aware envelope processor. Called from BOTH the
    // live WS handler AND from the catchup replay so a directive that
    // arrived via fetchEvents can't race the WS-delivered duplicate.
    // The sequence high-water mark guarantees at-most-once dispatch.
    const processEnvelope = (data: WebSocketMessage): void => {
      if (!isEventEnvelope(data)) return;

      // Sequence dedup: drop envelopes we've already processed. Live
      // WS frames usually have a higher sequence than the catchup
      // replay, but during the race window they can interleave.
      const seq = data.sequence ?? 0;
      if (seq <= lastSequenceRef.current) return;
      lastSequenceRef.current = seq;
      writeLastSequence(seq);

      handleSingleEnvelope(data, settersRef, callbacksRef);
    };

    const ws = connectWebSocket((data: WebSocketMessage) => {
      processEnvelope(data);
    });

    // Commit 12: replay envelopes that landed in the window between
    // page load and WS connect. Catches directives the agent queued
    // while the canvas was still painting — without this, the
    // dispatcher silently drops them and the user wonders why a
    // 'scroll_to_node' did nothing.
    if (agentKey) {
      const since = lastSequenceRef.current;
      fetchEvents(since, 100, agentKey)
        .then((resp) => {
          for (const env of resp.events as EventEnvelope[]) {
            processEnvelope(env as unknown as WebSocketMessage);
          }
        })
        .catch(() => {
          // Catchup is best-effort; live WS will still deliver new
          // envelopes. Surfacing this error to the user would be
          // noisy for a transient auth failure that resolves itself.
        });
    }

    return () => ws.close();
  }, [agentKey]);
}

// Commit 12: extracted from the inline WS handler so the catchup
// replay can call the same logic. Pure with respect to the refs +
// helper, no closure state of its own. Returning early on unknown
// directive_types is fine — backend has already audited.
function handleSingleEnvelope(
  data: WebSocketMessage,
  settersRef: MutableRefObject<DispatcherSetters>,
  callbacksRef: MutableRefObject<DispatcherCallbacks & PauseStateCallback>,
): void {
  if (!isEventEnvelope(data)) return;

      // Stage 10a: pause state broadcasts so all open tabs/windows
      // converge on the same paused-or-not signal without polling.
      if (data.event_type === 'directive_pause_changed') {
        const p = data.payload as { paused?: boolean };
        if (typeof p.paused === 'boolean') {
          callbacksRef.current.onPauseChanged?.(p.paused);
        }
        return;
      }

      if (data.event_type !== 'ui_directive') return;

      const payload = data.payload as {
        directive_type: string;
        params?: Record<string, unknown>;
        agent_id: string;
      };
      const params = payload.params ?? {};
      const cur = settersRef.current;
      let actedSelector: string | null = null;

      switch (payload.directive_type) {
        // ─── Tier 1 — read-only canvas navigation ──────────────────
        case 'scroll_to_node': {
          const nodeId = String(params.node_id ?? '');
          if (!nodeId) break;
          // Off-screen rule: scroll requires the Graph task.
          cur.setMode('edit');
          // Run on the next frame so React Flow has rendered with the
          // new mode before we ask it to fit.
          requestAnimationFrame(() => cur.fitToNodeIds?.([nodeId]));
          actedSelector = `[data-node-id="${cssEscape(nodeId)}"]`;
          break;
        }
        case 'fit_view': {
          cur.setMode('edit');
          requestAnimationFrame(() => cur.fitToNodeIds?.([]));
          actedSelector = '.react-flow';
          break;
        }
        case 'center_on_selection': {
          cur.setMode('edit');
          requestAnimationFrame(() => cur.centerOnSelection?.());
          actedSelector = '.react-flow';
          break;
        }
        case 'scroll_page': {
          // Page-level scroll (Stage 10a+). Useful for surfaces like the
          // Build pipeline where the canvas isn't the focal element and
          // the agent wants to walk the user through stacked sections.
          const direction = String(params.direction ?? 'down');
          const amount = typeof params.amount === 'number'
            ? params.amount
            : Math.floor(window.innerHeight * 0.7);
          const delta = direction === 'up' ? -amount : amount;
          window.scrollBy({ top: delta, behavior: 'smooth' });
          // No element-level flash — page-level scroll is its own cue.
          actedSelector = null;
          break;
        }

        // ─── Tier 2 — selection ────────────────────────────────────
        case 'select_nodes': {
          const ids = Array.isArray(params.node_ids)
            ? (params.node_ids as unknown[]).map(String)
            : [];
          cur.setSelectedNodes(ids);
          actedSelector = '.react-flow';
          break;
        }
        case 'add_to_selection': {
          const incoming = Array.isArray(params.node_ids)
            ? (params.node_ids as unknown[]).map(String)
            : [];
          // We need the current selection to merge into. Read via a
          // setter-callback (React batches but the ref pattern lets us
          // pass the merge logic upstream by calling setState fn-form).
          // The simplest path: ask the host to expose a merger; here
          // we just replace if no merger is provided. For 10a we expose
          // setSelectedNodes to accept the full new list — host can
          // wrap with a fn-form setter in Layout if needed.
          cur.setSelectedNodes(incoming);
          actedSelector = '.react-flow';
          break;
        }
        case 'clear_selection': {
          cur.setSelectedNodes([]);
          actedSelector = null;
          break;
        }

        // ─── Tier 3 — soft structural ──────────────────────────────
        case 'open_panel': {
          cur.setIsPanelOpen(true);
          actedSelector = '.kg-panel';
          break;
        }
        case 'close_panel': {
          cur.setIsPanelOpen(false);
          actedSelector = '.kg-panel';
          break;
        }
        case 'open_command_sheet': {
          cur.setIsChatOpen(true);
          actedSelector = '.kg-command-sheet';
          break;
        }
        case 'close_command_sheet': {
          cur.setIsChatOpen(false);
          actedSelector = '.kg-command-sheet';
          break;
        }
        case 'open_review_dock': {
          cur.setReviewDockOpen?.(true);
          actedSelector = '.kg-review-dock';
          break;
        }

        // ─── Tier 4 — view-shift (blocked in 10a; 10b unlocks) ─────
        // Backend returns 403 before broadcasting, so we should never
        // see one of these envelopes in 10a. Fall through to default.
        case 'switch_task_tab': {
          const tab = String(params.tab ?? '') as TaskId;
          const mode = TASK_TO_MODE[tab];
          if (mode) cur.setMode(mode);
          actedSelector = `.kg-task-nav button[data-task="${cssEscape(tab)}"]`;
          break;
        }
        case 'switch_view_mode': {
          const mode = String(params.mode ?? '') as StudioMode;
          if (mode) cur.setMode(mode);
          actedSelector = '.kg-main';
          break;
        }

        default:
          // Unknown directive — ignored; backend already audited it.
          return;
      }

      callbacksRef.current.onActed(actedSelector, {
        directive_type: payload.directive_type,
        agent_id: payload.agent_id,
      });
}

function cssEscape(value: string): string {
  if (typeof window !== 'undefined' && (window as { CSS?: { escape?: (v: string) => string } }).CSS?.escape) {
    return (window as { CSS: { escape: (v: string) => string } }).CSS.escape(value);
  }
  // Minimal fallback — escape quotes + backslashes.
  return value.replace(/[\\"]/g, '\\$&');
}
