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
import type {
  WorkflowItem,
  WorkflowNode,
  WorkflowEdge,
  WorkflowGraphPayload,
} from "./api/types"
import { WorkflowPicker } from "./file-picker/WorkflowPicker"
import { WorkflowCanvas } from "./canvas/WorkflowCanvas"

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

export function AgenticStudio({
  session_id,
  sagClient,
}: AgenticStudioProps): React.ReactElement {
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([])
  const [rootHint, setRootHint] = useState<string | null>(null)
  const [rootMessage, setRootMessage] = useState<string | null>(null)
  const [workflowsLoading, setWorkflowsLoading] = useState(true)
  const [workflowsError, setWorkflowsError] = useState<string | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const [graph, setGraph] = useState<GraphState>(EMPTY_GRAPH)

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

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "row",
        width: "100%",
        height: "100%",
        minHeight: 480,
        background: "#0e0e0e",
        color: "#eee",
      }}
    >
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
