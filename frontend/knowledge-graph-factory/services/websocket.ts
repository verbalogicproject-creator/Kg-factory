
import type { ApiMessage } from '../types';

export interface WebSocketMessage {
  type: 'claude_response' | 'user_join' | 'user_leave';
  message: string;
  highlight_nodes?: string[];
}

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
