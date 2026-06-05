
import type { ApiMessage, EventEnvelope } from '../types';

// ─── SAG WebSocket message types (Stage 4 widened) ──────────────────────
// Backend dual-emits during the transition: a legacy bare-dict frame
// discriminated on `type`, AND a versioned envelope frame discriminated
// on `event_type`. Both shapes flow through the same WS connection, so
// the discriminated union below covers both. Stage 5 starts narrowing
// existing consumers to read `EventEnvelope` exclusively; Stage 9 drops
// the legacy variants.

export type LegacyServerMessage =
  | { type: 'context'; context: Record<string, unknown> }
  | { type: 'context_updated'; context: Record<string, unknown> }
  | { type: 'user_message'; message: Record<string, unknown> }
  | {
      type: 'claude_response';
      message: string;
      highlight_nodes?: string[];
      action_required?: boolean;
      timestamp: string;
    }
  | {
      // Stage 7: provider-neutral alias for claude_response. Same shape
      // plus an explicit agent_id. The backend dual-emits both during the
      // transition; consumers should prefer this and Stage 9 will retire
      // the claude_response variant.
      type: 'agent_response';
      agent_id: string;
      message: string;
      highlight_nodes?: string[];
      action_required?: boolean;
      timestamp: string;
    }
  | {
      type: 'database_updated';
      changes: unknown[];
      reload_required: boolean;
    }
  | {
      type: 'profile_changed';
      active_profile: string;
      previous: string;
    };

export type WebSocketMessage = LegacyServerMessage | EventEnvelope;

// Type-guard for callers that want to branch on envelope vs legacy.
// Use: `if (isEventEnvelope(data)) { /* read data.payload */ }`.
export const isEventEnvelope = (
  data: WebSocketMessage,
): data is EventEnvelope =>
  typeof (data as EventEnvelope).event_type === 'string' &&
  typeof (data as EventEnvelope).sequence === 'number';

export const connectWebSocket = (onMessage: (data: WebSocketMessage) => void): WebSocket => {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = window.location.host;
  const ws = new WebSocket(`${protocol}//${host}/ws/collaboration`);

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      onMessage(data);
    } catch (error) {
      console.error('Failed to parse WebSocket message:', error);
    }
  };

  ws.onerror = (error) => {
    console.error('WebSocket Error:', error);
  };

  ws.onclose = () => {
    console.log('WebSocket connection closed.');
  };

  ws.onopen = () => {
    console.log('WebSocket connection established.');
  };

  return ws;
};
