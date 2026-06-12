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

// Backend stores payload/intent_user/intent_ai as JSON strings — parse them once
// on the boundary so the rest of the app sees structured data (B billboard §7.2).
function parseStringField(raw: unknown): Record<string, unknown> | null {
  if (raw == null) return null;
  if (typeof raw === 'object') return raw as Record<string, unknown>;
  if (typeof raw === 'string') {
    try {
      const parsed = JSON.parse(raw);
      return typeof parsed === 'object' && parsed !== null
        ? (parsed as Record<string, unknown>)
        : null;
    } catch {
      return null;
    }
  }
  return null;
}

function normalizeEvent(raw: SAGEvent): SAGEvent {
  return {
    ...raw,
    payload: parseStringField(raw.payload) ?? {},
    intent_user: parseStringField(raw.intent_user),
    intent_ai: parseStringField(raw.intent_ai),
  };
}

export async function getEvents(sinceSequence: number = 0, limit: number = 100): Promise<SAGEvent[]> {
  const res = await fetch(`/api/events?since_sequence=${sinceSequence}&limit=${limit}`, {
    headers: { 'X-Agent-Key': agentKey() },
  });
  if (!res.ok) throw new Error(`GET /api/events: ${res.status}`);
  const body = await res.json() as { events: SAGEvent[] };
  return (body.events ?? []).map(normalizeEvent);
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
