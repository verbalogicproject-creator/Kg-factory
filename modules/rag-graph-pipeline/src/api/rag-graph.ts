/**
 * rag-graph-pipeline API wrappers.
 *
 * Thin fetch wrappers over /api/rag/projects (existing) and
 * /api/rag/projects/{id}/graph (Stage 4).
 *
 * Base URL + auth: read from the same surfaces as hub/src/api/client.ts.
 *   - Base URL: localStorage['hub_backend_url'] || 'http://127.0.0.1:8000'.
 *     The Hub exposes a "Connection Settings" modal that writes this key.
 *   - Agent key: import.meta.env.VITE_AGENT_KEY (Vite build-time env;
 *     hub/.env sets this from backend/.sag-bootstrap-key).
 *
 * Earlier version used window.location.origin which broke whenever vite
 * drifted off its canonical port. See modules/agentic-studio/src/api/
 * agentic.ts for the same fix in the sibling studio.
 */

import type { ProjectListPayload, ProjectGraphPayload } from "./types"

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

export function listProjects(): Promise<ProjectListPayload> {
  return getJson<ProjectListPayload>("/api/rag/projects")
}

export function getProjectGraph(
  project_id: string,
): Promise<ProjectGraphPayload> {
  return getJson<ProjectGraphPayload>(
    `/api/rag/projects/${encodeURIComponent(project_id)}/graph`,
  )
}
