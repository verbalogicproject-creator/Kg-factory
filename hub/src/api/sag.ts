import { apiRequest } from './client';
import type { SAGEvent, SAGCatalogEntry, SAGOperationRequest } from '../types/sag';

export interface SAGCatalogKindEntry {
  kind: string;
  schema_version: string;
  payload_schema: Record<string, unknown>;
  intent_user_schema?: Record<string, unknown> | null;
  intent_ai_schema?: Record<string, unknown> | null;
}

export interface SAGRegisterKindsResponse {
  studio_id: string;
  registered: unknown[];
  skipped: unknown[];
  errors: unknown[];
}

export interface SAGRegisterStudioResponse {
  studio_id: string;
  namespace: string;
  registered_at: string;
  event?: unknown;
}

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

export async function registerCatalog(
  studio_id: string,
  kinds: SAGCatalogKindEntry[],
): Promise<SAGRegisterKindsResponse> {
  return apiRequest<SAGRegisterKindsResponse>('/api/sag/catalog/register', {
    method: 'POST',
    body: JSON.stringify({ studio_id, kinds }),
  });
}

export async function registerStudio(input: {
  studio_id: string;
  namespace: string;
  display_name?: string;
  manifest_path?: string;
}): Promise<SAGRegisterStudioResponse> {
  return apiRequest<SAGRegisterStudioResponse>('/api/sag/register_studio', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}
