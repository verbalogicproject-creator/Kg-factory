
import type { EventEnvelope } from '../types';

// ─── SAG WebSocket message types (Stage 9 narrowed) ─────────────────────
// Stage 4 introduced versioned envelopes alongside legacy bare-dict
// frames; Stage 9 retired every legacy bare-dict broadcast EXCEPT the
// initial connection snapshot (sent directly by the /ws/collaboration
// endpoint on accept, not through _emit_event). So the only non-envelope
// variant left is the bootstrap `context` frame.

export type ServerSnapshot =
  | { type: 'context'; context: Record<string, unknown> };

export type WebSocketMessage = ServerSnapshot | EventEnvelope;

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
