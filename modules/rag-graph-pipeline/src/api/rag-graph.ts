/**
 * rag-graph-pipeline API wrappers.
 *
 * Thin fetch wrappers over /api/rag/projects (existing — listed by main.py
 * line 668) and /api/rag/projects/{id}/graph (NEW — Stage 4 commit 2).
 *
 * Host base URL is resolved at call time via window.location so the same
 * code works under the Hub dev server (port 3000) and the Tauri/built
 * variants (where the backend runs at the same origin).
 */

import type { ProjectListPayload, ProjectGraphPayload } from "./types"

function apiBase(): string {
  if (typeof window !== "undefined" && window.location) {
    return window.location.origin
  }
  return "http://127.0.0.1:8000"
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${apiBase()}${path}`, {
    method: "GET",
    headers: { Accept: "application/json" },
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
