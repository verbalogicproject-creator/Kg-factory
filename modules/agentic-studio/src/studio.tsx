/**
 * AgenticStudio — Stage 5 read-only NOF workflow viz studio.
 *
 * Mounted by the Hub via StudioPane when studio_id === 'agentic_studio'.
 * Mirrors the structure of node-studio's (Stage 0) and
 * rag-graph-pipeline's (Stage 4) studio.tsx: on mount, runs the SAG
 * bootstrap once + emits studio_ready, then renders the picker + canvas.
 * On workflow selection: emits workflow_selected, fetches
 * /api/agentic/workflows/{id}/graph, emits graph_loaded with
 * node_count/edge_count/routing. On node click: emits node_clicked.
 * On edge click: emits edge_clicked.
 *
 * Aria-core touches: none. Stage 5 inherits Stage 4's posture — the
 * studio uses the SAG protocol directly. Aria-core integration deferred
 * to a later stage.
 */

import { useCallback, useEffect, useRef, useState } from "react"
import {
  bootstrapAgenticStudio,
  AgenticStudioEmitter,
  STUDIO_ID,
  type SagClient,
} from "./sag-adapter"
import { listWorkflows, getWorkflowGraph } from "./api"
import {
  listTemplates,
  loadTemplate,
  resolveRefPath,
  writeTemplateText,
  type TemplateMeta,
} from "./api/templates"
import { serialize } from "./agent-md"
import type {
  WorkflowItem,
  WorkflowNode,
  WorkflowEdge,
  WorkflowGraphPayload,
} from "./api/types"
import type { GraphNode, ParsedAgentMd } from "./agent-md"
import { WorkflowPicker } from "./file-picker/WorkflowPicker"
import { TemplatePicker } from "./file-picker/TemplatePicker"
import { WorkflowCanvas } from "./canvas/WorkflowCanvas"
import { AgentTemplateCanvas } from "./canvas/AgentTemplateCanvas"

type CanvasMode = "workflow" | "template"

const AGENTIC_STUDIO_STUDIO_ID = STUDIO_ID

export interface AgenticStudioProps {
  session_id: string
  sagClient: SagClient
}

interface GraphState {
  nodes: WorkflowNode[]
  edges: WorkflowEdge[]
  payload: WorkflowGraphPayload | null
  loading: boolean
  error: string | null
}

const EMPTY_GRAPH: GraphState = {
  nodes: [],
  edges: [],
  payload: null,
  loading: false,
  error: null,
}

interface NavFrame {
  path: string
  meta: TemplateMeta
  parsed: ParsedAgentMd
}

export function AgenticStudio({
  session_id,
  sagClient,
}: AgenticStudioProps): React.ReactElement {
  // ── Canvas mode (workflow ↔ template) — Cycle 5.5 addition ──
  const [mode, setMode] = useState<CanvasMode>("workflow")

  // ── Workflow mode state (Stage 5, unchanged) ──
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([])
  const [rootHint, setRootHint] = useState<string | null>(null)
  const [rootMessage, setRootMessage] = useState<string | null>(null)
  const [workflowsLoading, setWorkflowsLoading] = useState(true)
  const [workflowsError, setWorkflowsError] = useState<string | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [graph, setGraph] = useState<GraphState>(EMPTY_GRAPH)

  // ── Template mode state (Cycle 5.5) ──
  const [templates, setTemplates] = useState<TemplateMeta[]>([])
  const [library, setLibrary] = useState<TemplateMeta[]>([])
  const [templatesLoading, setTemplatesLoading] = useState(false)
  const [templatesError, setTemplatesError] = useState<string | null>(null)
  // Nav stack: top = currently rendered. Push on drill-in; pop on back.
  const [navStack, setNavStack] = useState<NavFrame[]>([])
  const [templateError, setTemplateError] = useState<string | null>(null)

  const emitterRef = useRef<AgenticStudioEmitter | null>(null)
  if (
    emitterRef.current === null ||
    emitterRef.current.getSessionId() !== session_id
  ) {
    emitterRef.current = new AgenticStudioEmitter(sagClient, session_id)
  }

  const bootstrappedRef = useRef(false)
  useEffect(() => {
    if (bootstrappedRef.current) return
    bootstrappedRef.current = true
    ;(async () => {
      try {
        await bootstrapAgenticStudio(sagClient)
        const canvas_id = crypto.randomUUID()
        await emitterRef.current?.emit("agentic_studio.studio_ready", {
          canvas_id,
        })
      } catch (err) {
        // eslint-disable-next-line no-console
        console.warn("[agentic-studio] bootstrap failed:", err)
      }
    })()
    return () => {
      void emitterRef.current
        ?.emit("agentic_studio.studio_shutdown", { reason: "unmount" })
        .catch(() => undefined)
    }
  }, [sagClient])

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      setWorkflowsLoading(true)
      setWorkflowsError(null)
      try {
        const payload = await listWorkflows()
        if (!cancelled) {
          setWorkflows(payload.workflows ?? [])
          setRootHint(payload.root ?? null)
          setRootMessage(payload.message ?? null)
        }
      } catch (err) {
        if (!cancelled) {
          setWorkflowsError(err instanceof Error ? err.message : String(err))
        }
      } finally {
        if (!cancelled) setWorkflowsLoading(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [])

  const handleSelect = useCallback(async (workflow: WorkflowItem) => {
    setSelectedId(workflow.id)
    setGraph({ ...EMPTY_GRAPH, loading: true })

    void emitterRef.current?.emit("agentic_studio.workflow_selected", {
      workflow_id: workflow.id,
      workflow_name: workflow.name,
    })

    try {
      const payload = await getWorkflowGraph(workflow.id)
      setGraph({
        nodes: payload.nodes,
        edges: payload.edges,
        payload,
        loading: false,
        error: null,
      })

      void emitterRef.current?.emit("agentic_studio.graph_loaded", {
        workflow_id: workflow.id,
        node_count: payload.nodes.length,
        edge_count: payload.edges.length,
        routing: payload.routing,
      })
    } catch (err) {
      setGraph({
        ...EMPTY_GRAPH,
        error: err instanceof Error ? err.message : String(err),
      })
    }
  }, [])

  const handleNodeClick = useCallback((node: WorkflowNode) => {
    void emitterRef.current?.emit("agentic_studio.node_clicked", {
      node_id: node.id,
      node_name: node.name,
      agent: node.agent,
      model: node.model,
    })
  }, [])

  const handleEdgeClick = useCallback((edge: WorkflowEdge) => {
    void emitterRef.current?.emit("agentic_studio.edge_clicked", {
      edge_source: edge.source,
      edge_target: edge.target,
      edge_type: edge.edge_type,
    })
  }, [])

  // ─── Template mode (Cycle 5.5) — load list on first switch ───
  useEffect(() => {
    if (mode !== "template" || templates.length > 0 || templatesLoading) return
    let cancelled = false
    setTemplatesLoading(true)
    setTemplatesError(null)
    ;(async () => {
      try {
        const payload = await listTemplates()
        if (!cancelled) {
          setTemplates(payload.templates ?? [])
          setLibrary(payload.library ?? [])
        }
      } catch (err) {
        if (!cancelled) {
          setTemplatesError(err instanceof Error ? err.message : String(err))
        }
      } finally {
        if (!cancelled) setTemplatesLoading(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [mode, templates.length, templatesLoading])

  const openTemplate = useCallback(async (entry: TemplateMeta) => {
    setTemplateError(null)
    try {
      const parsed = await loadTemplate(entry.path)
      setNavStack([{ path: entry.path, meta: entry, parsed }])
      void emitterRef.current?.emit("agentic_studio.template_opened", {
        template_path: entry.path,
        template_kind: parsed.frontmatter.type,
      })
    } catch (err) {
      setTemplateError(err instanceof Error ? err.message : String(err))
    }
  }, [])

  const drillInto = useCallback(
    async (_node: GraphNode, ref: string) => {
      if (navStack.length === 0) return
      const top = navStack[navStack.length - 1]
      const resolved = resolveRefPath(top.path, ref)

      // T01 (cross-file cycle guard) — refuse to push if resolved path is
      // already in navStack. Without this, A.md→B.md→A.md drills infinitely
      // until WebView OOM. 4-of-5 council agents converged on this fix.
      if (navStack.some((f) => f.path === resolved)) {
        const cyclePath = [...navStack.map((f) => f.path), resolved]
        const basenames = cyclePath.map((p) => p.split("/").pop() ?? p)
        void emitterRef.current?.emit("agentic_studio.drill_cycle_blocked", {
          cycle_path: cyclePath,
          blocked_at: resolved,
        })
        setTemplateError(
          `cycle detected: drill into ${ref} would close a loop (${basenames.join(" → ")})`,
        )
        return
      }

      try {
        const parsed = await loadTemplate(resolved)
        const newFrame: NavFrame = {
          path: resolved,
          meta: { id: parsed.frontmatter.name, path: resolved, type: parsed.frontmatter.type },
          parsed,
        }
        setNavStack((prev) => {
          const next = [...prev, newFrame]
          void emitterRef.current?.emit("agentic_studio.subgraph_entered", {
            from_template: top.path,
            into_ref: resolved,
            depth: next.length - 1,
          })
          return next
        })
      } catch (err) {
        setTemplateError(
          err instanceof Error
            ? `drill into ${ref}: ${err.message}`
            : String(err),
        )
      }
    },
    [navStack],
  )

  const drillBack = useCallback(() => {
    setNavStack((prev) => {
      if (prev.length <= 1) return prev
      const next = prev.slice(0, -1)
      const back_to_template = next[next.length - 1].path
      void emitterRef.current?.emit("agentic_studio.subgraph_exited", {
        back_to_template,
        depth: next.length - 1,
      })
      return next
    })
  }, [])

  const currentFrame: NavFrame | null =
    navStack.length > 0 ? navStack[navStack.length - 1] : null

  // ─── Cycle 5.5 Step 7 — Export round-trip ───
  // Serializes the current frame back to its file. The backend writes
  // the bytes and emits agentic_studio.template_exported with payload
  // `{template_path, target_path, dirty}`. Round-trip safety: when the
  // canvas has no edits applied to the parsed object, serialize() with
  // preserveSource: true emits byte-identical YAML (CST-preserved), so
  // dirty lands as false in the substrate event log.
  const [exportStatus, setExportStatus] = useState<{
    state: "idle" | "saving" | "ok" | "error"
    message: string
  }>({ state: "idle", message: "" })

  const exportCurrent = useCallback(async () => {
    if (!currentFrame) return
    setExportStatus({ state: "saving", message: "exporting…" })
    try {
      const text = serialize(currentFrame.parsed, { preserveSource: true })
      const result = await writeTemplateText(
        currentFrame.path,
        text,
        session_id,
      )
      setExportStatus({
        state: "ok",
        message: result.dirty ? "exported (dirty)" : "exported (clean)",
      })
      // The backend already emitted agentic_studio.template_exported.
      // No duplicate emit needed from the FE.
    } catch (e) {
      setExportStatus({
        state: "error",
        message: e instanceof Error ? e.message : String(e),
      })
    }
  }, [currentFrame, session_id])

  // Reset status when the frame changes.
  useEffect(() => {
    setExportStatus({ state: "idle", message: "" })
  }, [currentFrame?.path])

  // ─── Cycle 5.5 — SAG-driven directive handlers ───
  // Listens for window 'sag:directive' events (dispatched by useUIDirectives
  // at App.tsx) and maps them to the studio's existing handlers. This is
  // what makes the SAG-driven dogfood demo work: a Python script emits
  // meta.ui_directive events; the Hub turns each into a window event;
  // this useEffect picks them up and pilots the canvas.
  useEffect(() => {
    function onDirective(ev: Event): void {
      const detail = (ev as CustomEvent<{ action: string; params: Record<string, unknown> }>).detail
      if (!detail) return
      const { action, params } = detail
      switch (action) {
        case "switch_mode": {
          const m = params.mode
          if (m === "workflow" || m === "template") setMode(m)
          break
        }
        case "open_template": {
          const path = typeof params.path === "string" ? params.path : null
          if (!path) break
          // Find the corresponding TemplateMeta and open it.
          const all = [...templates, ...library]
          const entry = all.find((t) => t.path === path) ?? {
            id: path,
            path,
          }
          // Auto-switch to template mode if not already.
          if (mode !== "template") setMode("template")
          void openTemplate(entry as TemplateMeta)
          break
        }
        case "drill_in": {
          // Two forms: by node_id within current frame, or by direct ref.
          const node_id = typeof params.node_id === "string" ? params.node_id : null
          const ref = typeof params.ref === "string" ? params.ref : null
          if (!currentFrame) break
          if (ref) {
            void drillInto({ id: "synthetic", type: "skill", ref } as GraphNode, ref)
          } else if (node_id) {
            const n = currentFrame.parsed.frontmatter.graph.nodes.find(
              (gn) => gn.id === node_id,
            )
            if (n && typeof n.ref === "string") {
              void drillInto(n, n.ref)
            }
          }
          break
        }
        case "drill_back": {
          drillBack()
          break
        }
      }
    }
    window.addEventListener("sag:directive", onDirective)
    return () => window.removeEventListener("sag:directive", onDirective)
  }, [mode, templates, library, currentFrame, openTemplate, drillInto, drillBack])

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        width: "100%",
        height: "100%",
        minHeight: 480,
        background: "#0e0e0e",
        color: "#eee",
      }}
    >
      <ModeTabs mode={mode} setMode={setMode} />
      <div style={{ flex: 1, display: "flex", flexDirection: "row", minHeight: 0 }}>
        {mode === "workflow" ? (
          <>
            <WorkflowPicker
              workflows={workflows}
              selectedWorkflowId={selectedId}
              loading={workflowsLoading}
              error={workflowsError}
              rootHint={rootHint}
              rootMessage={rootMessage}
              onSelect={handleSelect}
            />
            <div style={{ flex: 1, position: "relative" }}>
              <StatsHeader
                payload={graph.payload}
                loading={graph.loading}
                error={graph.error}
                selectedId={selectedId}
              />
              {graph.loading ? (
                <CenterMessage>Loading workflow…</CenterMessage>
              ) : graph.error ? (
                <CenterMessage tone="error">Error: {graph.error}</CenterMessage>
              ) : selectedId === null ? (
                <CenterMessage tone="muted">
                  Select a workflow on the left to render its node-edge graph.
                </CenterMessage>
              ) : graph.nodes.length === 0 ? (
                <CenterMessage tone="muted">
                  {graph.edges.length === 0
                    ? "Workflow parsed with no nodes or edges."
                    : `Workflow has ${graph.edges.length} edge${graph.edges.length === 1 ? "" : "s"} but no agent-node specs. The NOF file has topology without machine-readable agent definitions.`}
                </CenterMessage>
              ) : (
                <WorkflowCanvas
                  workflowNodes={graph.nodes}
                  workflowEdges={graph.edges}
                  onNodeClick={handleNodeClick}
                  onEdgeClick={handleEdgeClick}
                />
              )}
            </div>
          </>
        ) : (
          <>
            <TemplatePicker
              templates={templates}
              library={library}
              selectedPath={currentFrame?.path ?? null}
              loading={templatesLoading}
              error={templatesError}
              onSelect={openTemplate}
            />
            <div style={{ flex: 1, position: "relative", display: "flex", flexDirection: "column" }}>
              <Breadcrumb
                navStack={navStack}
                onBack={drillBack}
                onExport={currentFrame ? exportCurrent : undefined}
                exportStatus={exportStatus}
              />
              {templateError && (
                <CenterMessage tone="error">{templateError}</CenterMessage>
              )}
              {!currentFrame ? (
                <CenterMessage tone="muted">
                  Select a template on the left to render its graph.
                  <br />
                  Double-click a node with a ref to drill into its sub-graph.
                </CenterMessage>
              ) : (
                <div style={{ flex: 1, minHeight: 0 }}>
                  <AgentTemplateCanvas
                    parsed={currentFrame.parsed}
                    onDrillIn={drillInto}
                    onNodeClick={(n) => {
                      void emitterRef.current?.emit("agentic_studio.node_clicked", {
                        node_id: n.id,
                        node_name: n.label ?? n.type,
                        agent: n.type,
                        model: typeof n.tier === "string" ? n.tier : "",
                      })
                    }}
                  />
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  )
}

function ModeTabs({
  mode,
  setMode,
}: {
  mode: CanvasMode
  setMode: (m: CanvasMode) => void
}): React.ReactElement {
  const tabStyle = (active: boolean): React.CSSProperties => ({
    padding: "8px 16px",
    fontSize: 12,
    fontFamily: "system-ui, sans-serif",
    color: active ? "#fff" : "#888",
    background: active ? "#1a1a1a" : "transparent",
    border: "none",
    borderBottom: active ? "2px solid #6cf" : "2px solid transparent",
    cursor: "pointer",
    fontWeight: active ? 600 : 400,
  })
  return (
    <div
      style={{
        display: "flex",
        background: "#0a0a0a",
        borderBottom: "1px solid #2a2a2a",
      }}
    >
      <button
        type="button"
        onClick={() => setMode("workflow")}
        style={tabStyle(mode === "workflow")}
      >
        WORKFLOWS · .nof.md
      </button>
      <button
        type="button"
        onClick={() => setMode("template")}
        style={tabStyle(mode === "template")}
      >
        TEMPLATES · .agent.md
      </button>
    </div>
  )
}

function Breadcrumb({
  navStack,
  onBack,
  onExport,
  exportStatus,
}: {
  navStack: NavFrame[]
  onBack: () => void
  onExport?: () => void
  exportStatus?: { state: "idle" | "saving" | "ok" | "error"; message: string }
}): React.ReactElement | null {
  if (navStack.length === 0) return null
  return (
    <div
      style={{
        padding: "8px 14px",
        background: "rgba(0,0,0,0.6)",
        borderBottom: "1px solid #2a2a2a",
        fontSize: 12,
        fontFamily: "system-ui, sans-serif",
        color: "#bbb",
        display: "flex",
        alignItems: "center",
        gap: 8,
      }}
    >
      {navStack.length > 1 && (
        <button
          type="button"
          onClick={onBack}
          style={{
            background: "transparent",
            color: "#9cf",
            border: "1px solid #2a4a6a",
            padding: "2px 8px",
            borderRadius: 4,
            cursor: "pointer",
            fontSize: 11,
            fontFamily: "inherit",
          }}
        >
          ← Back
        </button>
      )}
      <span style={{ opacity: 0.6 }}>path:</span>
      {navStack.map((f, i) => (
        <span key={i} style={{ display: "flex", alignItems: "center", gap: 4 }}>
          {i > 0 && <span style={{ opacity: 0.4 }}>→</span>}
          <span
            style={{
              color: i === navStack.length - 1 ? "#fff" : "#888",
              fontWeight: i === navStack.length - 1 ? 600 : 400,
            }}
          >
            {f.meta.name ?? f.meta.id}
          </span>
        </span>
      ))}
      <span style={{ marginLeft: "auto", opacity: 0.4, fontSize: 10 }}>
        depth {navStack.length - 1} {navStack.length - 1 > 3 && "⚠ deep"}
      </span>
      {onExport && (
        <>
          {exportStatus && exportStatus.state !== "idle" && (
            <span
              style={{
                fontSize: 10,
                color:
                  exportStatus.state === "ok"
                    ? "#6cf"
                    : exportStatus.state === "error"
                      ? "#f66"
                      : "#bbb",
              }}
            >
              {exportStatus.message}
            </span>
          )}
          <button
            type="button"
            onClick={onExport}
            disabled={exportStatus?.state === "saving"}
            style={{
              background: "transparent",
              color: "#9cf",
              border: "1px solid #2a4a6a",
              padding: "2px 8px",
              borderRadius: 4,
              cursor:
                exportStatus?.state === "saving" ? "wait" : "pointer",
              fontSize: 11,
              fontFamily: "inherit",
            }}
            title="Serialize the current template back to its file. Round-trip safe (CST-preserved YAML)."
          >
            Export
          </button>
        </>
      )}
    </div>
  )
}

function StatsHeader({
  payload,
  loading,
  error,
  selectedId,
}: {
  payload: WorkflowGraphPayload | null
  loading: boolean
  error: string | null
  selectedId: string | null
}): React.ReactElement {
  let inner: React.ReactNode
  if (loading) inner = "loading"
  else if (error) inner = "error"
  else if (!selectedId) inner = "no workflow selected"
  else if (!payload) inner = "—"
  else
    inner = (
      <>
        {payload.nodes.length} nodes · {payload.edges.length} edges · routing
        {": "}
        <strong>{payload.routing}</strong>
        {payload.name ? ` · "${payload.name}"` : ""}
      </>
    )
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        zIndex: 4,
        padding: "8px 14px",
        background: "rgba(0,0,0,0.6)",
        borderBottom: "1px solid #2a2a2a",
        fontSize: 12,
        fontFamily: "system-ui, sans-serif",
        color: "#bbb",
        pointerEvents: "none",
      }}
    >
      <span style={{ marginRight: 10, color: "#aaa" }}>
        studio: {AGENTIC_STUDIO_STUDIO_ID}
      </span>
      <span>{inner}</span>
    </div>
  )
}

function CenterMessage({
  children,
  tone = "default",
}: {
  children: React.ReactNode
  tone?: "default" | "muted" | "error"
}): React.ReactElement {
  const color =
    tone === "error" ? "#f88" : tone === "muted" ? "#888" : "#ccc"
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        width: "100%",
        height: "100%",
        color,
        fontSize: 13,
        fontFamily: "system-ui, sans-serif",
        padding: "0 24px",
        textAlign: "center",
        lineHeight: 1.5,
      }}
    >
      {children}
    </div>
  )
}
