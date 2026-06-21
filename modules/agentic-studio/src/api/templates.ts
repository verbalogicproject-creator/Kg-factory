/**
 * Templates API client — Cycle 5.5.
 *
 * GET /api/agentic/templates  →  { templates: [...], library: [...] }
 *   (Light-parsed metadata: name, type, description, color, model.)
 * GET /api/agentic/templates/file?path=...  →  { path, text }
 *   (Raw .agent.md text — FE parses with modules/agentic-studio/src/agent-md/.)
 *
 * Base URL + auth: same surfaces as `agentic.ts` (localStorage + VITE_AGENT_KEY).
 */

import { parse } from "../agent-md"
import type { ParsedAgentMd } from "../agent-md"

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
  const res = await fetch(`${apiBase()}${path}`, { method: "GET", headers })
  if (!res.ok) {
    const body = await res.text().catch(() => "")
    throw new Error(`GET ${path} → ${res.status}: ${body || res.statusText}`)
  }
  return (await res.json()) as T
}

async function postJson<TBody, TResp>(path: string, body: TBody): Promise<TResp> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
  }
  const key = agentKey()
  if (key) headers["X-Agent-Key"] = key
  const res = await fetch(`${apiBase()}${path}`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const errText = await res.text().catch(() => "")
    throw new Error(`POST ${path} → ${res.status}: ${errText || res.statusText}`)
  }
  return (await res.json()) as TResp
}

export interface TemplateMeta {
  id: string
  path: string
  type?: "agent" | "skill" | "workflow" | "tool" | "rag" | "permissions" | "persona"
  name?: string
  description?: string
  color?: string
  model?: string
}

export interface TemplatesListPayload {
  templates: TemplateMeta[]
  library: TemplateMeta[]
}

export function listTemplates(): Promise<TemplatesListPayload> {
  return getJson<TemplatesListPayload>("/api/agentic/templates")
}

/** Fetch raw file text. The FE parses it; keeps one TS parser as source of truth. */
export async function readTemplateText(rel_path: string): Promise<string> {
  const data = await getJson<{ path: string; text: string }>(
    `/api/agentic/templates/file?path=${encodeURIComponent(rel_path)}`,
  )
  return data.text
}

/** Fetch + parse a template/library file in one go. */
export async function loadTemplate(rel_path: string): Promise<ParsedAgentMd> {
  const text = await readTemplateText(rel_path)
  return parse(text)
}

/** Cycle 5.5 Step 7 — write a .agent.md template back to disk.
 * Backend emits `agentic_studio.template_exported` with payload
 * `{template_path, target_path, dirty}`. The `dirty` flag is computed
 * server-side as (existing_text !== new_text); an unedited round-trip
 * lands with dirty=false. */
export interface TemplateWriteResponse {
  ok: true
  path: string
  bytes_written: number
  dirty: boolean
}

export function writeTemplateText(
  rel_path: string,
  text: string,
  session_id?: string,
): Promise<TemplateWriteResponse> {
  return postJson<
    { path: string; text: string; session_id?: string },
    TemplateWriteResponse
  >("/api/agentic/templates/file", {
    path: rel_path,
    text,
    ...(session_id ? { session_id } : {}),
  })
}

/**
 * Resolve a `ref:` field (e.g. "../library/skills/tdd-enforcer.skill.md")
 * against the parent file's location, returning a path relative to the
 * agentic-studio root (the path shape the backend's templates/file endpoint
 * expects).
 *
 * Example: parent at "templates/code-implementer.agent.md" + ref
 * "../library/skills/tdd-enforcer.skill.md" → "library/skills/tdd-enforcer.skill.md".
 */
export function resolveRefPath(parentPath: string, ref: string): string {
  // Split off the filename from parent path; resolve ref's `.` and `..` segments.
  const parentDir = parentPath.split("/").slice(0, -1) // e.g. ['templates']
  const segs = ref.split("/")
  const stack: string[] = [...parentDir]
  for (const seg of segs) {
    if (seg === "" || seg === ".") continue
    if (seg === "..") {
      stack.pop()
      continue
    }
    stack.push(seg)
  }
  return stack.join("/")
}
