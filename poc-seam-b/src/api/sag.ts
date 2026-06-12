import type { SAGEvent, SAGOperationRequest } from '../types.ts';

const agentKey = (): string => import.meta.env.VITE_AGENT_KEY as string;

function sagHeaders(): Record<string, string> {
  return {
    'Content-Type': 'application/json',
    'X-Agent-Key': agentKey(),
  };
}

export async function postOperation(req: SAGOperationRequest): Promise<SAGEvent> {
  const res = await fetch('/api/sag/operation', {
    method: 'POST',
    headers: sagHeaders(),
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error((detail as { detail: string }).detail ?? res.statusText);
  }
  const body = await res.json() as { event: SAGEvent };
  return body.event;
}

export async function getEvents(sinceSequence: number = 0, limit: number = 100): Promise<SAGEvent[]> {
  const res = await fetch(`/api/events?since_sequence=${sinceSequence}&limit=${limit}`, {
    headers: { 'X-Agent-Key': agentKey() },
  });
  if (!res.ok) throw new Error(`GET /api/events: ${res.status}`);
  const body = await res.json() as { events: SAGEvent[] };
  return body.events ?? [];
}

export async function checkBackendHealth(): Promise<boolean> {
  try {
    const res = await fetch('/api/sag/catalog', {
      headers: { 'X-Agent-Key': agentKey() },
    });
    return res.ok;
  } catch {
    return false;
  }
}
