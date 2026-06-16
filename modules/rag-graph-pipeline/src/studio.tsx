/**
 * RagGraphPipelineStudio — Stage 4 read-only viz studio.
 *
 * Mounted by the Hub via StudioPane when studio_id === 'rag_graph_pipeline'.
 * Mirrors the structure of node-studio's studio.tsx (Stage 0): on mount,
 * runs the SAG bootstrap once, emits studio_ready, then renders the
 * picker + canvas. On project selection: emits project_selected, fetches
 * /api/rag/projects/{id}/graph, emits graph_loaded with counts. On node
 * click: emits node_clicked.
 *
 * Aria-core touches: none. Stage 4's posture — the studio uses the SAG
 * protocol directly. Aria-core integration (e.g. "show me the
 * highest-confidence relations" voice command) is deferred to a later
 * stage when both rag-graph-pipeline and aria-core are stable.
 */

import { useCallback, useEffect, useRef, useState } from "react"
import {
  bootstrapRagGraphPipeline,
  RagGraphPipelineEmitter,
  STUDIO_ID,
  type SagClient,
} from "./sag-adapter"

const RAG_GRAPH_PIPELINE_STUDIO_ID = STUDIO_ID
import { listProjects, getProjectGraph } from "./api"
import type {
  GraphNode,
  GraphEdge,
  GraphStats,
  ProjectListItem,
} from "./api/types"
import { ProjectPicker } from "./project-picker/ProjectPicker"
import { GraphCanvas } from "./canvas/GraphCanvas"

export interface RagGraphPipelineStudioProps {
  session_id: string
  sagClient: SagClient
}

interface GraphState {
  nodes: GraphNode[]
  edges: GraphEdge[]
  stats: GraphStats | null
  loading: boolean
  error: string | null
}

const EMPTY_GRAPH: GraphState = {
  nodes: [],
  edges: [],
  stats: null,
  loading: false,
  error: null,
}

export function RagGraphPipelineStudio({
  session_id,
  sagClient,
}: RagGraphPipelineStudioProps): React.ReactElement {
  // Project list + selection.
  const [projects, setProjects] = useState<ProjectListItem[]>([])
  const [projectsLoading, setProjectsLoading] = useState(true)
  const [projectsError, setProjectsError] = useState<string | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  // Current graph payload.
  const [graph, setGraph] = useState<GraphState>(EMPTY_GRAPH)

  // SAG emitter — instantiated once per (sagClient, session_id) pair.
  const emitterRef = useRef<RagGraphPipelineEmitter | null>(null)
  if (
    emitterRef.current === null ||
    emitterRef.current.getSessionId() !== session_id
  ) {
    emitterRef.current = new RagGraphPipelineEmitter(sagClient, session_id)
  }

  // Bootstrap + emit studio_ready once. useRef guard against React
  // StrictMode's double-invocation.
  const bootstrappedRef = useRef(false)
  useEffect(() => {
    if (bootstrappedRef.current) return
    bootstrappedRef.current = true
    ;(async () => {
      try {
        await bootstrapRagGraphPipeline(sagClient)
        const canvas_id = crypto.randomUUID()
        await emitterRef.current?.emit("rag_graph_pipeline.studio_ready", {
          canvas_id,
        })
      } catch (err) {
        // eslint-disable-next-line no-console
        console.warn("[rag-graph-pipeline] bootstrap failed:", err)
      }
    })()
    return () => {
      void emitterRef.current
        ?.emit("rag_graph_pipeline.studio_shutdown", {
          reason: "unmount",
        })
        .catch(() => undefined)
    }
  }, [sagClient])

  // Fetch the project list on mount.
  useEffect(() => {
    let cancelled = false
    ;(async () => {
      setProjectsLoading(true)
      setProjectsError(null)
      try {
        const payload = await listProjects()
        if (!cancelled) setProjects(payload.projects ?? [])
      } catch (err) {
        if (!cancelled) {
          setProjectsError(err instanceof Error ? err.message : String(err))
        }
      } finally {
        if (!cancelled) setProjectsLoading(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [])

  // Handle project selection: emit, fetch, emit again.
  const handleSelect = useCallback(
    async (project: ProjectListItem) => {
      setSelectedId(project.id)
      setGraph({ ...EMPTY_GRAPH, loading: true })

      void emitterRef.current?.emit("rag_graph_pipeline.project_selected", {
        project_id: project.id,
        project_name: project.name,
      })

      try {
        const payload = await getProjectGraph(project.id)
        setGraph({
          nodes: payload.nodes,
          edges: payload.edges,
          stats: payload.stats,
          loading: false,
          error: null,
        })

        void emitterRef.current?.emit("rag_graph_pipeline.graph_loaded", {
          project_id: project.id,
          run_id: payload.stats.run_id || "",
          entity_count: payload.stats.entity_count,
          relation_count: payload.stats.relation_count,
        })
      } catch (err) {
        setGraph({
          ...EMPTY_GRAPH,
          error: err instanceof Error ? err.message : String(err),
        })
      }
    },
    [],
  )

  const handleNodeClick = useCallback((node: GraphNode) => {
    void emitterRef.current?.emit("rag_graph_pipeline.node_clicked", {
      entity_id: node.id,
      entity_name: node.label,
      entity_type: node.type,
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
      <ProjectPicker
        projects={projects}
        selectedProjectId={selectedId}
        loading={projectsLoading}
        error={projectsError}
        onSelect={handleSelect}
      />
      <div style={{ flex: 1, position: "relative" }}>
        <StatsHeader
          stats={graph.stats}
          loading={graph.loading}
          error={graph.error}
          selectedId={selectedId}
        />
        {graph.loading ? (
          <CenterMessage>Loading graph…</CenterMessage>
        ) : graph.error ? (
          <CenterMessage tone="error">Error: {graph.error}</CenterMessage>
        ) : selectedId === null ? (
          <CenterMessage tone="muted">
            Select a project on the left to render its KG.
          </CenterMessage>
        ) : graph.nodes.length === 0 ? (
          <CenterMessage tone="muted">
            {graph.stats?.message ??
              "No entities extracted yet. Run a pipeline first."}
          </CenterMessage>
        ) : (
          <GraphCanvas
            graphNodes={graph.nodes}
            graphEdges={graph.edges}
            onNodeClick={handleNodeClick}
          />
        )}
      </div>
    </div>
  )
}

// ── presentational helpers ───────────────────────────────────────────────

function StatsHeader({
  stats,
  loading,
  error,
  selectedId,
}: {
  stats: GraphStats | null
  loading: boolean
  error: string | null
  selectedId: string | null
}): React.ReactElement {
  let inner: React.ReactNode
  if (loading) inner = "loading"
  else if (error) inner = "error"
  else if (!selectedId) inner = "no project selected"
  else if (!stats) inner = "—"
  else
    inner = (
      <>
        {stats.entity_count} entities · {stats.relation_count} relations · provider
        {": "}
        {stats.provider || "—"} · run {stats.run_id || "—"}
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
        studio: {RAG_GRAPH_PIPELINE_STUDIO_ID}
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
