import { apiRequest } from './client';
import type { SAGEvent, SAGCatalogEntry, SAGOperationRequest } from '../types/sag';

export async function getEvents(sinceSequence: number = 0, limit: number = 100): Promise<{ events: SAGEvent[] }> {
  return apiRequest<{ events: SAGEvent[] }>(`/api/events?since_sequence=${sinceSequence}&limit=${limit}`);
}

export async function listCatalog(): Promise<{ catalog: SAGCatalogEntry[] }> {
  return apiRequest<{ catalog: SAGCatalogEntry[] }>('/api/sag/catalog');
}

export async function issueOperation(body: SAGOperationRequest): Promise<{ event: SAGEvent }> {
  return apiRequest<{ event: SAGEvent }>('/api/sag/operation', {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

export async function deicticQuery(query: Record<string, any>, sessionId: string): Promise<{ events: SAGEvent[] }> {
  return apiRequest<{ events: SAGEvent[] }>('/api/sag/deictic-query', {
    method: 'POST',
    body: JSON.stringify({ query, session_id: sessionId }),
  });
}
