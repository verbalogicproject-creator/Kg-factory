/**
 * Atlas API client — typed wrappers for the /api/atlas/* surface
 * shipped in Stage 0 Batch B.
 *
 * Mirrors the style of api/sag.ts: thin wrappers over apiRequest, no
 * caching beyond what the backend provides (the snapshot endpoint has
 * a 1-second per-process LRU server-side).
 */

import { apiRequest } from './client';
import type { SAGEvent } from '../types/sag';

// ─── Awareness ─────────────────────────────────────────────────────────

export interface AtlasStudioStateSnapshot {
  state_data: Record<string, unknown>;
  updated_at: number;
}

export type ErrorSeverity = 'warn' | 'error' | 'fatal';

export interface AtlasErrorRow {
  id: number;
  error_type: string;
  message: string;
  studio_id: string;
  session_id: string;
  stack_trace: string;
  occurrences: number;
  first_seen: number;
  last_seen: number;
  /** 2026-06-16 comprehensive-error cycle. May be absent on rows from
   *  before the migration. */
  severity?: ErrorSeverity;
  /** JSON string from the backend — caller parses if needed. */
  recent_event_sequences?: string;
}

export interface AtlasSnapshot {
  timestamp: number;
  session_id: string;
  studios: Record<string, AtlasStudioStateSnapshot>;
  recent_events: SAGEvent[];
  unresolved_errors: AtlasErrorRow[];
  stats: {
    studios_in_session: number;
    events_in_session: number;
    unresolved_errors: number;
  };
}

export async function getSnapshot(
  session_id: string,
  opts: { limit_events?: number; limit_errors?: number } = {},
): Promise<AtlasSnapshot> {
  const params = new URLSearchParams({
    session_id,
    ...(opts.limit_events !== undefined
      ? { limit_events: String(opts.limit_events) }
      : {}),
    ...(opts.limit_errors !== undefined
      ? { limit_errors: String(opts.limit_errors) }
      : {}),
  });
  return apiRequest<AtlasSnapshot>(`/api/atlas/snapshot?${params}`);
}

export async function pushStudioState(input: {
  studio_id: string;
  session_id: string;
  state_data: Record<string, unknown>;
}): Promise<{ studio_id: string; session_id: string; updated_at: number }> {
  return apiRequest('/api/atlas/studio_state', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function recordError(input: {
  error_type: string;
  message: string;
  studio_id?: string;
  session_id?: string;
  stack_trace?: string;
  /** 'warn' | 'error' | 'fatal'. Defaults to 'error' server-side. */
  severity?: ErrorSeverity;
  /** SAG event sequence numbers from this session immediately before the
   *  error fired. Backend caps at 10 entries. */
  recent_event_sequences?: number[];
}): Promise<{
  id: number;
  deduped: boolean;
  occurrences: number;
  first_seen?: number;
  last_seen: number;
  severity: ErrorSeverity;
}> {
  return apiRequest('/api/atlas/errors', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

// ─── Context-tracks ───────────────────────────────────────────────────

export interface AtlasContext {
  id: string;
  name: string;
  session_id: string;
  metadata: Record<string, unknown>;
  created_at: number;
  updated_at: number;
}

export interface AtlasMessage {
  id: number;
  context_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  model_id: string;
  timestamp: number;
  metadata: Record<string, unknown>;
}

export async function createContext(input: {
  name: string;
  session_id: string;
  metadata?: Record<string, unknown>;
}): Promise<AtlasContext> {
  return apiRequest('/api/atlas/contexts', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function listContexts(
  session_id: string,
): Promise<{ contexts: AtlasContext[] }> {
  const params = new URLSearchParams({ session_id });
  return apiRequest<{ contexts: AtlasContext[] }>(
    `/api/atlas/contexts?${params}`,
  );
}

export async function appendMessage(
  context_id: string,
  input: {
    role: 'user' | 'assistant' | 'system';
    content: string;
    model_id?: string;
    metadata?: Record<string, unknown>;
  },
): Promise<AtlasMessage> {
  return apiRequest(
    `/api/atlas/contexts/${encodeURIComponent(context_id)}/messages`,
    {
      method: 'POST',
      body: JSON.stringify(input),
    },
  );
}

export async function readMessages(
  context_id: string,
  limit?: number,
): Promise<{ context_id: string; messages: AtlasMessage[] }> {
  const url = limit
    ? `/api/atlas/contexts/${encodeURIComponent(context_id)}/messages?limit=${limit}`
    : `/api/atlas/contexts/${encodeURIComponent(context_id)}/messages`;
  return apiRequest(url);
}

export async function deleteContext(
  context_id: string,
): Promise<{ deleted: string; messages_dropped: number }> {
  return apiRequest(
    `/api/atlas/contexts/${encodeURIComponent(context_id)}`,
    { method: 'DELETE' },
  );
}

export async function resolveError(
  error_id: number,
): Promise<{ ok: boolean; id: number; resolved_at?: number; reason?: string }> {
  return apiRequest(`/api/atlas/errors/${error_id}/resolve`, { method: 'POST' });
}

/** Exports a context as Claude-shaped .jsonl. Returned as the raw text. */
export async function exportContext(
  context_id: string,
  format: 'claude_jsonl' = 'claude_jsonl',
): Promise<string> {
  // Use raw fetch here — apiRequest assumes JSON; export returns x-ndjson.
  const base =
    localStorage.getItem('hub_backend_url') || 'http://127.0.0.1:8000';
  const url = `${base}/api/atlas/contexts/${encodeURIComponent(context_id)}/export`;
  const key = (import.meta.env.VITE_AGENT_KEY as string) || '';
  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(key ? { 'X-Agent-Key': key } : {}),
    },
    body: JSON.stringify({ format }),
  });
  if (!response.ok) {
    throw new Error(`HTTP error ${response.status}`);
  }
  return response.text();
}
