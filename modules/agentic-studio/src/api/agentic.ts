/**
 * agentic-studio API wrappers.
 *
 * Thin fetch wrappers over /api/agentic/workflows (discovery) and
 * /api/agentic/workflows/{id}/graph (parse). Base URL resolved at call
 * time via window.location so the same code works in Hub dev + built
 * variants.
 */

import type { WorkflowListPayload, WorkflowGraphPayload } from "./types"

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
