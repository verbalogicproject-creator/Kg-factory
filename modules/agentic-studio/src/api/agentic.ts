/**
 * agentic-studio API wrappers.
 *
 * Thin fetch wrappers over /api/agentic/workflows (discovery) and
 * /api/agentic/workflows/{id}/graph (parse).
 *
 * Base URL + auth: read from the same surfaces as hub/src/api/client.ts.
 *   - Base URL: localStorage['hub_backend_url'] || 'http://127.0.0.1:8000'.
 *     The Hub exposes a "Connection Settings" modal that writes this key.
 *   - Agent key: import.meta.env.VITE_AGENT_KEY (Vite build-time env;
 *     hub/.env sets this from backend/.sag-bootstrap-key).
 *
 * Earlier version used window.location.origin as the base, which broke
 * whenever vite drifted off its canonical port (e.g. 5174 instead of
 * 5173) because the page origin no longer matched the backend's port.
 * Sourcing both base URL and key the same way the established Hub
 * apiRequest does eliminates that class of failure.
 */

import type { WorkflowListPayload, WorkflowGraphPayload } from "./types"

const DEFAULT_BASE_URL = "http://127.0.0.1:8000"

function apiBase(): string {
  if (typeof window !== "undefined") {
    return (
      window.localStorage?.getItem("hub_backend_url") || DEFAULT_BASE_URL
    )
  }
  return DEFAULT_BASE_URL
}

function agentKey(): string {
  if (typeof window !== "undefined") {
    return ((import.meta as ImportMeta).env?.VITE_AGENT_KEY as string) || ""
  }
  return ""
}

async function getJson<T>(path: string): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" }
  const key = agentKey()
  if (key) headers["X-Agent-Key"] = key

  const res = await fetch(`${apiBase()}${path}`, {
    method: "GET",
    headers,
  })
  if (!res.ok) {
    const body = await res.text().catch(() => "")
    throw new Error(`GET ${path} → ${res.status}: ${body || res.statusText}`)
  }
  return (await res.json()) as T
}

export function listWorkflows(): Promise<WorkflowListPayload> {
  return getJson<WorkflowListPayload>("/api/agentic/workflows")
}

export function getWorkflowGraph(
  workflow_id: string,
): Promise<WorkflowGraphPayload> {
  return getJson<WorkflowGraphPayload>(
    `/api/agentic/workflows/${encodeURIComponent(workflow_id)}/graph`,
  )
}
