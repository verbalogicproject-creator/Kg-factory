"""
Knowledge Graph Factory - Backend API

FastAPI application providing:
- REST API for graph data
- WebSocket for real-time collaboration
- Context tracking for Claude integration
- Command execution interface
"""

from fastapi import Depends, FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import os
import json as json_lib
from pathlib import Path
from dotenv import load_dotenv

try:
    import google.generativeai as genai
except ImportError:
    genai = None

import database as db
import repository_router as repo  # Commit 6 dual-read router
from collaboration import CollaborationManager
import kg_intelligence as intelligence
import provider_router
import rag_studio
import agentic_studio
import sag_profiles
import sag
from auth import verify_admin_key, verify_agent_key
from kg_canvas import router as kg_canvas_router  # Step 2: 8th-namespace canvas REST

# Load environment variables
load_dotenv()
BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR.parent / "frontend" / "knowledge-graph-factory" / ".env.local", override=True)
load_dotenv(BACKEND_DIR.parent / ".env.local", override=True)
load_dotenv(BACKEND_DIR / ".env.local", override=True)

# Configuration
DATABASE_PATH = os.getenv("DATABASE_PATH", "../gemini-cli-knowledge-graph.db")
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")

# AI Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if genai and GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here":
    genai.configure(api_key=GEMINI_API_KEY)

# Initialize FastAPI app
app = FastAPI(
    title="Knowledge Graph Factory API",
    description="Collaborative knowledge graph visualization and query interface",
    version="1.0.0"
)

# CORS middleware
# allow_origin_regex covers two cases the literal CORS_ORIGINS list misses:
#  1. Dev tunnels (cloudflare/ngrok URLs rotate on every restart).
#  2. Localhost ports drift when the canonical port is taken — vite starts
#     on 5173 by default but falls through to 5174/5175/... when 5173 is
#     held by another process. Without the localhost-any-port pattern the
#     browser's CORS preflight from the drifted port 400s and the Hub
#     surfaces a misleading "Failed to fetch" error. Literal CORS_ORIGINS
#     still wins for hardcoded entries.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=(
        r"https://.*\.(trycloudflare\.com|ngrok-free\.dev|ngrok\.io)"
        r"|http://(localhost|127\.0\.0\.1):[0-9]+"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize collaboration manager
collab = CollaborationManager(DATABASE_PATH)

# Expose the manager on app.state so FastAPI dependencies (auth.verify_agent_key)
# can reach it without circular imports.
app.state.collab = collab

# kg_canvas router — Step 2 of the lazy-coalescing-abelson prototype.
# Surfaces /api/kg/kinds (kernel graph), /api/kg/kinds/{name}, /api/kg/kinds/{name}/raw,
# /api/kg/presets, /api/kg/healthz. The frontend's "kg" canvas mode consumes these.
app.include_router(kg_canvas_router, prefix="/api/kg", tags=["kg-canvas"])


# ==================== PYDANTIC MODELS ====================

class SearchRequest(BaseModel):
    query: str
    search_in: List[str] = ["name", "description"]
    node_types: Optional[List[str]] = None
    limit: int = 20


class QueryRequest(BaseModel):
    sql: str
    params: List[Any] = []


class ContextUpdate(BaseModel):
    active_node: Optional[str] = None
    selected_nodes: Optional[List[str]] = None
    view_mode: Optional[str] = None
    filters: Optional[Dict[str, Any]] = None
    user_message: Optional[str] = None
    # SAG fields — when active_db / schema_type are omitted the backend
    # tries to resolve them from kg_databases.json against DATABASE_PATH.
    active_db: Optional[str] = None
    schema_type: Optional[str] = None
    viewport_bounds: Optional[Dict[str, Any]] = None
    search_state: Optional[Dict[str, Any]] = None
    undo_redo_history: Optional[List[Any]] = None
    panel_state: Optional[Dict[str, Any]] = None
    session_id: Optional[str] = None
    active_profile: Optional[str] = None


class ChatMessage(BaseModel):
    message: str
    context: Optional[Dict[str, Any]] = None


class NLKEMemoryStoreRequest(BaseModel):
    """M5b (2026-06-28) — store an episode in NLKE memory.

    Called by the M5a hook scripts (PostToolUse / SessionStart / Stop) and
    by canvas-os's MemoryNode + SessionManager when the user types into a
    memory node or commits a session checkpoint.
    """
    content: str
    session_id: Optional[str] = None
    source: str = "canvas_os"
    speaker: str = "user"
    metadata: Optional[Dict[str, Any]] = None


class NLKEMemoryRecallRequest(BaseModel):
    """M5b — hybrid-search recall over the memory store."""
    query: str
    k: int = 10
    include_episodes: bool = True


class ClaudeToolsInstallRequest(BaseModel):
    """M10b (2026-06-30) — install one Claude Code tool into NLKE.

    `kind` is the directory name: skills | agents | commands | hooks.
    Strict mode (default) refuses to ingest when frontmatter fails
    kernel KIND validation. session_id is propagated to SAG events so
    F2 (the cross-event join) works.
    """
    kind: str
    name: str
    strict: bool = True
    session_id: Optional[str] = None
    trace_id: Optional[str] = None


class ClaudeToolsRecallRequest(BaseModel):
    """M10b — recall installed Claude tools by semantic query."""
    query: str
    k: int = 10
    session_id: Optional[str] = None
    trace_id: Optional[str] = None


class NgfExportRequest(BaseModel):
    """M10e (2026-07-01) — export current canvas as .ngf.md.

    `ngf_content` is the pre-encoded .ngf.md text from canvas-os/src/lib/
    ngf/codec.ts (canonical encoder). `sidecar` is the matching ui-state
    sidecar JSON from ui-state-codec.ts. The bridge writes both to disk
    and ingests provenance into NLKE.
    """
    title: str
    ngf_content: str
    sidecar: Optional[Dict[str, Any]] = None
    nodes_count: int = 0
    edges_count: int = 0
    session_id: Optional[str] = None
    trace_id: Optional[str] = None


class NgfImportRequest(BaseModel):
    """M10e — import a .ngf.md path; strict KIND-graph validation; ?force=true override."""
    path: str
    force: bool = False
    session_id: Optional[str] = None
    trace_id: Optional[str] = None


class NgfExportRecallRequest(BaseModel):
    """M10e — semantic recall over canvas exports."""
    query: str
    k: int = 10
    session_id: Optional[str] = None
    trace_id: Optional[str] = None


class LLMGenerateRequest(BaseModel):
    """Carrier swap M2 (2026-06-28) — canvas-os AtlasCopilot binds here.

    A future milestone routes this through NLKE-cascade for real provider
    routing (Anthropic / OpenAI / Gemini / local). For now the handler
    returns a structured stub so the AtlasCopilot's JSON-action parser
    still exercises its happy path (e.g. demo flow injecting a 3-node
    workflow).
    """
    prompt: str
    system_instruction: Optional[str] = None
    model: Optional[str] = None


class MarkMessagesReadRequest(BaseModel):
    message_ids: List[int]


class ProfileActivateRequest(BaseModel):
    profile_name: str


class CommandRequest(BaseModel):
    command_type: str
    node_id: Optional[str] = None
    edge_id: Optional[str] = None
    updates: Optional[Dict[str, Any]] = None
    reason: Optional[str] = None


# Stage 8: user-facing decision payloads on /commands/{id}/approve|reject.
# `note` is optional reviewer commentary — flows into the audit_log
# request_payload field so future replays show why a decision was made.
class CommandDecisionRequest(BaseModel):
    note: Optional[str] = None


# Stage 10a: UI directive request — agent asks the user's view to do
# something visual/structural. The directive_type is one of the 14
# entries below; params is an open dict because directive shapes vary
# (scroll_to_node needs node_id, switch_task_tab needs tab_id, etc.).
class UIDirectiveRequest(BaseModel):
    directive_type: str
    params: Optional[Dict[str, Any]] = None


class DirectivePauseRequest(BaseModel):
    paused: bool


class ClaudeMessage(BaseModel):
    message: str
    highlight_nodes: Optional[List[str]] = None
    action_required: bool = False


# Stage 7: provider-neutral alias for ClaudeMessage. Identical shape; the
# distinction is route + auth (X-Agent-Key required on /api/chat/agent).
# Once Stage 9 retires the claude_response / /api/chat/claude legacy pair,
# this becomes the sole inbound chat-from-agent contract.
class AgentMessage(BaseModel):
    message: str
    highlight_nodes: Optional[List[str]] = None
    action_required: bool = False


class NodePosition(BaseModel):
    node_id: str
    x: float
    y: float


class SelectionSet(BaseModel):
    name: str
    description: Optional[str] = None
    node_ids: List[str]


class WorkflowConnection(BaseModel):
    name: str
    node_ids: List[str]
    connection_type: str = 'pipeline'  # pipeline, cluster, template
    metadata: Optional[Dict[str, Any]] = None


class RagQueryRequest(BaseModel):
    query: str
    limit: int = 8
    embedding_provider: Optional[str] = None


class CreateRagProjectRequest(BaseModel):
    name: str
    template: str = "generic"


class ActivateDatabaseRequest(BaseModel):
    database_id: str


class RuntimeStartRequest(BaseModel):
    profile_id: str
    port: Optional[int] = None
    threads: Optional[int] = None
    ctx_size: Optional[int] = None
    cache_ram_mib: Optional[int] = None
    gpu_layers: Optional[str] = None


class RuntimeStopRequest(BaseModel):
    profile_id: str


class RagSourceRequest(BaseModel):
    title: str = "Imported source"
    content: Optional[str] = None
    source_type: str = "text"
    path: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class PipelineRunRequest(BaseModel):
    config: Optional[Dict[str, Any]] = None


class NaturalLanguagePreviewRequest(BaseModel):
    intent: str


class ProposalPatch(BaseModel):
    op: str
    node_id: Optional[str] = None
    edge_id: Optional[str] = None
    node: Optional[Dict[str, Any]] = None
    edge: Optional[Dict[str, Any]] = None
    updates: Optional[Dict[str, Any]] = None


class CreateProposalRequest(BaseModel):
    title: str
    intent: str
    patches: List[ProposalPatch]
    provider: str = "local"
    confidence: float = 0.0
    provenance: Optional[Dict[str, Any]] = None


class ReviewProposalRequest(BaseModel):
    reviewer: str = "user"


# ==================== META-KILLER-FEATURE MODELS ====================

class EdgeSuggestionRequest(BaseModel):
    node_ids: List[str]  # 2+ selected nodes
    user_question: Optional[str] = None  # Natural language context from user
    ai_provider: str = "gemini"  # "gemini" or "claude"
    max_suggestions: int = 5


class EdgeSuggestion(BaseModel):
    from_node: str
    to_node: str
    edge_type: str  # "requires", "enables", "implements", etc.
    description: str
    confidence: float  # 0.0 to 1.0
    reasoning: str


class EdgeAnalysisRequest(BaseModel):
    node_ids: List[str]  # Nodes to analyze
    analysis_type: str = "relationships"  # "relationships", "gaps", "patterns"
    context: Optional[str] = None


class EdgeAnalysisResponse(BaseModel):
    analysis: str  # Natural language analysis
    suggestions: List[EdgeSuggestion]
    existing_connections: List[Dict[str, Any]]
    insights: List[str]


# ==================== HEALTH CHECK ====================

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    try:
        stats = repo.get_stats()
        return {
            "status": "healthy",
            "database": "connected",
            "nodes": stats["nodes"]["total"],
            "edges": stats["edges"]["total"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")


# ==================== NODE ENDPOINTS ====================

@app.get("/api/nodes")
async def get_nodes(
    type: Optional[str] = None,
    complexity: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
):
    """Get nodes with optional filtering"""
    try:
        # repository_router.get_nodes returns (nodes, total) — same shape as
        # legacy database.get_nodes, routed by KG_PERSISTENCE_BACKEND.
        nodes, total = repo.get_nodes(node_type=type, limit=limit, offset=offset)

        # Filter by complexity on client side if needed (not in db function)
        if complexity:
            nodes = [n for n in nodes if n.get('complexity') == complexity]

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "nodes": nodes
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/nodes/{node_id}")
async def get_node(node_id: str):
    """Get a single node by ID"""
    try:
        node = repo.get_node_by_id(node_id)
        if not node:
            raise HTTPException(status_code=404, detail=f"Node {node_id} not found")
        return node
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/nodes/{node_id}/relationships")
async def get_node_relationships(
    node_id: str,
    direction: Optional[str] = None,
    type: Optional[str] = None
):
    """Get relationships for a specific node"""
    try:
        # Verify node exists
        node = repo.get_node_by_id(node_id)
        if not node:
            raise HTTPException(status_code=404, detail=f"Node {node_id} not found")

        # Get relationships with optional direction and type filters
        dir_param = direction if direction in ['outgoing', 'incoming'] else 'both'
        relationships = db.get_node_relationships(node_id, direction=dir_param, edge_type=type)

        return relationships
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== EDGE ENDPOINTS ====================

@app.get("/api/edges")
async def get_edges(
    type: Optional[str] = None,
    limit: int = 200,
    offset: int = 0
):
    """Get edges with optional filtering"""
    try:
        # repository_router.get_edges — routed by KG_PERSISTENCE_BACKEND.
        edges, total = repo.get_edges(edge_type=type, limit=limit, offset=offset)

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "edges": edges
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/edges/{edge_id}")
async def get_edge(edge_id: str):
    """Get a single edge by ID"""
    try:
        edge = repo.get_edge_by_id(edge_id)
        if not edge:
            raise HTTPException(status_code=404, detail=f"Edge {edge_id} not found")
        return edge
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== SEARCH ENDPOINT ====================

@app.post("/api/search")
async def search_nodes(request: SearchRequest):
    """Search nodes by name and description"""
    try:
        results = repo.search_nodes(
            query=request.query,
            search_in=request.search_in,
            node_types=request.node_types,
            limit=request.limit,
        )

        return {
            "query": request.query,
            "total": len(results),
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== QUERY ENDPOINT ====================

@app.post("/api/query")
async def run_query(request: QueryRequest):
    """Execute custom SQL query (read-only)"""
    try:
        # Security: Only allow SELECT queries
        sql_upper = request.sql.strip().upper()
        if not sql_upper.startswith("SELECT"):
            raise HTTPException(
                status_code=400,
                detail="Only SELECT queries are allowed"
            )

        # Execute query directly using database connection
        import time
        start = time.time()

        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute(request.sql, request.params)
        rows = cursor.fetchall()

        # Get column names
        columns = [desc[0] for desc in cursor.description] if cursor.description else []

        # Convert rows to list of lists
        result_rows = [list(row) for row in rows]

        conn.close()
        execution_time = int((time.time() - start) * 1000)

        return {
            "columns": columns,
            "rows": result_rows,
            "row_count": len(result_rows),
            "execution_time_ms": execution_time
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== STATS ENDPOINT ====================

@app.get("/api/stats")
async def get_stats():
    """Get graph statistics"""
    try:
        return repo.get_stats()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== GRAPH VIEW ENDPOINT ====================

@app.get("/api/graph/view")
async def get_graph_view(
    graph_slug: Optional[str] = None,
    include_metrics: bool = False,
    include_betweenness: bool = False,
    limit: int = 5000,
):
    """Single-call rendering payload for the topology canvas (G6 in
    Commit 11). Bundles nodes + edges + saved positions + optional
    centrality so the canvas mounts in one fetch instead of four.

    Per Red Team #3, metrics are opt-in (`include_metrics=true`) and
    betweenness is doubly-gated (`include_betweenness=true`) to avoid
    74.7M-op Brandes runs on every page load of web-components.

    Position state is currently SQLite-only (layout hasn't been pushed
    into Postgres yet — Commit 14 may revisit). A missing positions
    table is non-fatal: the canvas falls back to G6's force-layout.
    """
    slug = graph_slug or repo.active_graph_slug()
    try:
        nodes, total_nodes = repo.get_nodes(limit=limit)
        # Edges grow with V × avg-degree; on web-components ~24x.
        edges, total_edges = repo.get_edges(limit=limit * 24)

        positions: List[Dict[str, Any]] = []
        try:
            conn = db.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT node_id, x, y FROM node_positions")
            positions = [
                {"node_id": row[0], "x": row[1], "y": row[2]}
                for row in cursor.fetchall()
            ]
            conn.close()
        except Exception:
            # node_positions may not exist on cold-start sqlite or in
            # postgres-only mode. Canvas falls back to force-layout.
            pass

        payload: Dict[str, Any] = {
            "graph_slug": slug,
            "nodes": nodes,
            "edges": edges,
            "positions": positions,
            "node_count": total_nodes,
            "edge_count": total_edges,
            "truncated": total_nodes > limit,
        }

        if include_metrics:
            try:
                import graph_analytics
                payload["metrics"] = graph_analytics.compute_metrics(
                    slug, include_betweenness=include_betweenness,
                )
            except Exception as exc:  # noqa: BLE001
                payload["metrics"] = {"status": "unavailable", "error": str(exc)}

        return payload
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _graph_view_summary() -> Dict[str, Any]:
    """Slim summary for /api/snapshot — counts + top-degree nodes if any
    cached metrics exist. Does NOT trigger a fresh compute on every
    snapshot tick: snapshot fires per supervisor cycle (~seconds), and
    a 1770-node degree run on every tick would dominate the CPU budget.

    Reads from graphs.metrics_cache JSONB so a single nightly compute
    or the canvas's first `?include_metrics=true` call is enough to
    populate this for the duration of the cycle.
    """
    try:
        stats = repo.get_stats()
        slug = repo.active_graph_slug()
        summary: Dict[str, Any] = {
            "graph_slug": slug,
            "node_count": stats.get("total_nodes", 0),
            "edge_count": stats.get("total_edges", 0),
        }
        if repo.backend_mode() in ("postgres", "dual"):
            try:
                import graph_analytics
                cached = graph_analytics._load_persisted_metrics(slug)
                if cached:
                    degree = cached.get("degree", {})
                    top = sorted(
                        degree.items(), key=lambda kv: kv[1], reverse=True,
                    )[:5]
                    summary["top_degree_nodes"] = [
                        {"node_id": nid, "score": float(score)}
                        for nid, score in top
                    ]
                    summary["metrics_computed_at"] = cached.get("computed_at")
            except Exception:
                pass
        return summary
    except Exception:
        return {"node_count": 0, "edge_count": 0, "status": "unavailable"}


# ==================== V1 GRAPH INTELLIGENCE ENDPOINTS ====================

@app.get("/api/v1/capabilities")
async def get_v1_capabilities():
    """Describe the modern KG Studio capabilities exposed by this backend."""
    return {
        "storage_target": "postgres_pgvector",
        "current_compatibility": "sqlite_bridge",
        "mutation_policy": "ai_suggests_user_approves",
        "graph_modes": ["edit_2d", "explore_3d_readonly", "gaps", "rag", "workflow"],
        "providers": ["openai", "claude", "gemini", "local"],
        "embedding_router": provider_router.embedding_provider_status(),
        "implemented_surfaces": [
            "/api/gaps/analyze",
            "/api/rag/query",
            "/api/ai/proposals",
            "/api/ai/proposals/{proposal_id}/approve",
            "/api/ai/proposals/{proposal_id}/reject",
        ],
    }


@app.get("/api/gaps/analyze")
async def analyze_graph_gaps(limit: int = 20):
    """Find graph quality gaps and relationship opportunities."""
    try:
        return intelligence.analyze_gaps(limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gap analysis failed: {str(e)}")


@app.post("/api/rag/query")
async def query_graph_rag(request: RagQueryRequest):
    """Query graph context through the RAG response contract."""
    try:
        return intelligence.rag_query(
            query=request.query,
            limit=request.limit,
            embedding_provider=request.embedding_provider,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG query failed: {str(e)}")


@app.get("/api/rag/providers")
async def get_rag_providers():
    """Get embedding provider availability and defaults."""
    try:
        return provider_router.embedding_provider_status()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Provider status failed: {str(e)}")


@app.get("/api/rag/generation-providers")
async def get_rag_generation_providers():
    """Get structured extraction provider availability and defaults."""
    try:
        return rag_studio.generation_provider_status()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation provider status failed: {str(e)}")


@app.get("/api/kg/databases")
async def get_kg_databases():
    """List allowlisted KG databases from the local registry."""
    try:
        return rag_studio.kg_databases()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"KG database list failed: {str(e)}")


@app.post("/api/kg/databases/activate")
async def activate_kg_database(request: ActivateDatabaseRequest):
    """Activate an allowlisted KG database for the current backend process."""
    try:
        return rag_studio.activate_database(request.database_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"KG database activation failed: {str(e)}")


@app.get("/api/rag/projects")
async def list_rag_projects():
    """List scratch projects, KG registry entries, and discovered RAG bundles."""
    try:
        return rag_studio.list_projects()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG project list failed: {str(e)}")


@app.post("/api/rag/projects")
async def create_rag_project(request: CreateRagProjectRequest):
    """Create an inspectable RAG project shell from a template."""
    try:
        return rag_studio.create_project(name=request.name, template=request.template)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG project create failed: {str(e)}")


@app.get("/api/rag/projects/{project_id}")
async def get_rag_project(project_id: str):
    """Get one RAG project or bundle summary."""
    try:
        project = rag_studio.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        return project
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG project get failed: {str(e)}")


@app.post("/api/rag/projects/{project_id}/activate")
async def activate_rag_project(project_id: str):
    """Activate a project for the RAG Studio UI state."""
    try:
        return rag_studio.activate_project(project_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG project activation failed: {str(e)}")


@app.get("/api/rag/projects/{project_id}/graph")
async def get_rag_project_graph(project_id: str):
    """
    Project a rag-project's latest KG extraction as {nodes, edges, stats}.

    Stage 4 (modules/rag-graph-pipeline) consumes this to render the
    project's KG on a React Flow canvas. Empty extraction returns an
    empty graph + a stats.message; missing project returns 404.
    """
    try:
        return rag_studio.project_graph(project_id)
    except ValueError as e:
        # require_bundle_project raises ValueError for missing/non-bundle projects.
        msg = str(e)
        if "not found" in msg.lower():
            raise HTTPException(status_code=404, detail=msg)
        raise HTTPException(status_code=400, detail=msg)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG project graph projection failed: {str(e)}")


# ── /api/agentic/* ─────────────────────────────────────────────────────────
# Stage 5 (modules/agentic-studio) — read-only NOF workflow visualization.
# Discovery + parsing wraps the existing modules/agentic-studio/nof_parser.py;
# round-trip editing (visual → .nof.md write) is deferred to Stage 5b once
# Stage 2's per-node model selector + library vocabulary land.


@app.get("/api/agentic/workflows")
async def list_agentic_workflows():
    """
    List .nof.md workflows discovered under KG_NOF_WORKFLOWS_DIR (default
    ~/gemini-sdk/agents/level2). Each item carries parse_status so the
    picker can disable broken files. Returns 200 even when the discovery
    root is missing (with a `message` field) — that's a configuration
    issue the frontend surfaces, not a server fault.
    """
    try:
        return agentic_studio.discover_workflows()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Workflow discovery failed: {str(e)}")


@app.get("/api/agentic/workflows/{workflow_id}/graph")
async def get_agentic_workflow_graph(workflow_id: str):
    """
    Parse the .nof.md identified by workflow_id and return Workflow.to_dict()
    (the same shape the Python WorkflowNode/WorkflowEdge/Workflow dataclasses
    produce). 404 if the id doesn't resolve to a discovered file; 400 if the
    file exists but fails to parse.
    """
    try:
        return agentic_studio.workflow_graph(workflow_id)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Workflow graph projection failed: {str(e)}")


# ── Cycle 5.5 — .agent.md template + library file serving ──────────────
# Two endpoints to keep file I/O behind the API (same posture as workflows):
#   GET /api/agentic/templates       → list day-one templates + library entries
#   GET /api/agentic/templates/file  → read raw text of a known-safe path
# The FE parses the returned text using modules/agentic-studio/src/agent-md/
# (TypeScript parser). Backend does NOT parse — keeps one TS source of truth.

_AGENTIC_STUDIO_DIR = Path(__file__).resolve().parent.parent / "modules" / "agentic-studio"
_TEMPLATES_DIR = _AGENTIC_STUDIO_DIR / "templates"
_LIBRARY_DIR = _AGENTIC_STUDIO_DIR / "library"


def _safe_template_path(rel_path: str) -> Path:
    """Resolve a relative path under templates/ or library/.
    Rejects anything that escapes the agentic-studio dir via ../ traversal.
    """
    candidate = (_AGENTIC_STUDIO_DIR / rel_path).resolve()
    try:
        candidate.relative_to(_AGENTIC_STUDIO_DIR.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"path escapes agentic-studio: {rel_path}")
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail=f"not found: {rel_path}")
    if not candidate.suffix == ".md":
        raise HTTPException(status_code=400, detail=f"not a markdown file: {rel_path}")
    return candidate


@app.get("/api/agentic/templates")
async def list_agentic_templates():
    """List .agent.md templates + library .skill.md / .rag.md / etc. entries.

    Returns:
      {
        "templates": [
          {"id": "code-implementer", "path": "templates/code-implementer.agent.md",
           "type": "agent", "name": "code-implementer", "description": "...", "color": "orange"},
          ...
        ],
        "library": [{"id": "tdd-enforcer", "path": "library/skills/tdd-enforcer.skill.md", ...}, ...]
      }

    Light parse only (frontmatter scan for name/type/description/color).
    Full parse is the FE's job (single TS implementation; backend doesn't fork it).
    """
    import re
    def _scan(path: Path) -> Dict[str, Any]:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            return {}
        # Very light frontmatter scan — extracts `name`, `type`, `description`, `color`.
        # NOT a full YAML parser; just enough for the picker. FE re-parses on load.
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
        if not m:
            return {}
        fm = m.group(1)
        out: Dict[str, Any] = {}
        for field in ("name", "type", "description", "color", "model"):
            mm = re.search(rf"^{field}:\s*(.+)$", fm, re.MULTILINE)
            if mm:
                out[field] = mm.group(1).strip().strip('"').strip("'")
        return out

    def _gather(root: Path) -> List[Dict[str, Any]]:
        if not root.exists():
            return []
        items: List[Dict[str, Any]] = []
        for p in sorted(root.rglob("*.md")):
            meta = _scan(p)
            rel = p.relative_to(_AGENTIC_STUDIO_DIR).as_posix()
            items.append({
                "id": meta.get("name") or p.stem.split(".")[0],
                "path": rel,
                **meta,
            })
        return items

    return {
        "templates": _gather(_TEMPLATES_DIR),
        "library": _gather(_LIBRARY_DIR),
    }


@app.get("/api/agentic/templates/file")
async def read_agentic_template_file(path: str):
    """Read raw text of a template or library file. Path is relative to
    modules/agentic-studio/ (e.g. `templates/code-implementer.agent.md` or
    `library/skills/tdd-enforcer.skill.md`). Path traversal blocked.

    Returns: {"path": "...", "text": "<raw file content>"}
    FE parses the text using modules/agentic-studio/src/agent-md/parse.ts.
    """
    candidate = _safe_template_path(path)
    return {
        "path": path,
        "text": candidate.read_text(encoding="utf-8"),
    }


class TemplateWriteRequest(BaseModel):
    """Cycle 5.5 Step 7 — write a .agent.md template back to disk.

    `path` is relative to modules/agentic-studio/ (same shape as the GET
    endpoint). `text` is the full file contents.
    """
    path: str
    text: str
    session_id: Optional[str] = None


def _safe_template_write_path(rel_path: str) -> Path:
    """Like _safe_template_path but does NOT require the file to exist.
    Used by the write endpoint — the file may not exist yet if exporting
    to a new path. Still rejects path-traversal and non-.md extensions.
    """
    candidate = (_AGENTIC_STUDIO_DIR / rel_path).resolve()
    try:
        candidate.relative_to(_AGENTIC_STUDIO_DIR.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"path escapes agentic-studio: {rel_path}")
    if candidate.suffix != ".md":
        raise HTTPException(status_code=400, detail=f"not a markdown file: {rel_path}")
    return candidate


@app.post("/api/agentic/templates/file")
async def write_agentic_template_file(request: TemplateWriteRequest):
    """Cycle 5.5 Step 7 — write raw text back to a template path.

    Computes the dirty flag (true if the new bytes differ from existing
    bytes, or if the file did not exist). Emits
    `agentic_studio.template_exported` to SAG with payload
    `{template_path, target_path, dirty}` per the studio's declared
    catalog (modules/agentic-studio/src/sag-adapter/manifest.ts).

    Path safety: file must be under modules/agentic-studio/ and have a
    .md extension. No traversal.

    Returns: {"ok": true, "path": str, "bytes_written": int, "dirty": bool}.
    """
    candidate = _safe_template_write_path(request.path)
    dirty = True
    if candidate.exists() and candidate.is_file():
        existing = candidate.read_text(encoding="utf-8")
        dirty = existing != request.text

    # Ensure parent dir exists for new-path exports.
    candidate.parent.mkdir(parents=True, exist_ok=True)

    # T06 — atomic write via temp + replace. Prevents partial-file corruption
    # if Android's Phantom Process Killer (or any SIGKILL) terminates the
    # backend mid-write. Path.replace() is atomic on POSIX same-fs (Bionic
    # confirmed). Orphan .tmp files from interrupted writes are overwritten
    # on next successful invocation (write_text truncates).
    tmp_path = candidate.parent / (candidate.name + ".tmp")
    try:
        tmp_path.write_text(request.text, encoding="utf-8")
        tmp_path.replace(candidate)
    except Exception:
        # Best-effort cleanup if temp landed but replace failed
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except Exception:
            pass
        raise

    # Emit the SAG event. Target path is the same as the source path here
    # because we always write to the requested path (no rename). dirty
    # carries whether the file actually changed; round-trip exports of an
    # unedited template will land with dirty=false.
    try:
        sag.record_event(
            DATABASE_PATH,
            kind="agentic_studio.template_exported",
            session_id=request.session_id or "agentic-studio",
            caller_id="backend.agentic-studio",
            payload={
                "template_path": request.path,
                "target_path": request.path,
                "dirty": dirty,
            },
            owner_namespace="agentic_studio",
        )
    except Exception as e:
        # SAG emission failure is non-fatal — the write itself succeeded.
        # Log so it's debuggable; do not raise.
        print(f"[template_exported] SAG emission failed: {e}", flush=True)

    return {
        "ok": True,
        "path": request.path,
        "bytes_written": len(request.text.encode("utf-8")),
        "dirty": dirty,
    }


@app.post("/api/rag/projects/import/cookbook")
async def import_cookbook_rag_project():
    """Import OpenAI Cookbook bundle sources/config into a KG Factory project."""
    try:
        return rag_studio.import_cookbook_bundle()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Cookbook import failed: {str(e)}")


@app.get("/api/rag/projects/{project_id}/sources")
async def list_rag_project_sources(project_id: str):
    """List sources imported into a bundle-backed RAG project."""
    try:
        return rag_studio.list_project_sources(project_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Source list failed: {str(e)}")


@app.post("/api/rag/projects/{project_id}/sources")
async def add_rag_project_source(project_id: str, request: RagSourceRequest):
    """Add pasted text or allowlisted local path sources to a RAG project bundle."""
    try:
        return rag_studio.add_project_source(
            project_id=project_id,
            title=request.title,
            content=request.content,
            source_type=request.source_type,
            path=request.path,
            metadata=request.metadata,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Source import failed: {str(e)}")


@app.post("/api/rag/projects/{project_id}/pipeline-runs")
async def create_rag_pipeline_run(project_id: str, request: PipelineRunRequest):
    """Start a background NLKE pipeline run for a bundle-backed RAG project."""
    try:
        return rag_studio.create_pipeline_run(project_id, config=request.config)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline start failed: {str(e)}")


@app.get("/api/rag/projects/{project_id}/pipeline-runs")
async def list_rag_pipeline_runs(project_id: str):
    """List recent NLKE pipeline runs for a project."""
    try:
        return rag_studio.list_pipeline_runs(project_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline run list failed: {str(e)}")


@app.get("/api/rag/pipeline-runs/{run_id}")
async def get_rag_pipeline_run(run_id: str):
    """Get one NLKE pipeline run."""
    try:
        run = rag_studio.get_pipeline_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Run not found")
        return run
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline run get failed: {str(e)}")


@app.post("/api/rag/pipeline-runs/{run_id}/cancel")
async def cancel_rag_pipeline_run(run_id: str):
    """Request cancellation for an NLKE pipeline run."""
    try:
        return rag_studio.cancel_pipeline_run(run_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline cancel failed: {str(e)}")


@app.get("/api/rag/pipeline-runs/{run_id}/logs")
async def get_rag_pipeline_run_logs(run_id: str, lines: int = 160):
    """Get bounded logs for an NLKE pipeline run."""
    try:
        return rag_studio.pipeline_run_logs(run_id, lines=lines)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline logs failed: {str(e)}")


@app.post("/api/rag/projects/{project_id}/nl-command-preview")
async def preview_rag_nl_command(project_id: str, request: NaturalLanguagePreviewRequest):
    """Translate natural-language project intent into a confirmable pipeline action preview."""
    try:
        return rag_studio.nl_command_preview(project_id, request.intent)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"NL command preview failed: {str(e)}")


@app.get("/api/rag/runtime")
async def get_rag_runtime():
    """List allowlisted local runtime profiles and managed process status."""
    try:
        return rag_studio.runtime_status()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Runtime status failed: {str(e)}")


@app.post("/api/rag/runtime/start")
async def start_rag_runtime(request: RuntimeStartRequest):
    """Start an allowlisted GGUF embedding runtime profile."""
    try:
        return rag_studio.start_runtime(
            request.profile_id,
            {
                "port": request.port,
                "threads": request.threads,
                "ctx_size": request.ctx_size,
                "cache_ram_mib": request.cache_ram_mib,
                "gpu_layers": request.gpu_layers,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Runtime start failed: {str(e)}")


@app.post("/api/rag/runtime/stop")
async def stop_rag_runtime(request: RuntimeStopRequest):
    """Stop a KG Factory-managed GGUF embedding runtime profile."""
    try:
        return rag_studio.stop_runtime(request.profile_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Runtime stop failed: {str(e)}")


@app.get("/api/rag/runtime/{profile_id}/logs")
async def get_rag_runtime_logs(profile_id: str, lines: int = 120):
    """Get bounded logs for an allowlisted runtime profile."""
    try:
        return rag_studio.runtime_logs(profile_id, lines=lines)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Runtime logs failed: {str(e)}")


@app.get("/api/ai/proposals")
async def list_ai_proposals(status: Optional[str] = None, limit: int = 50):
    """List AI graph mutation proposals."""
    try:
        return {"proposals": intelligence.list_proposals(status=status, limit=limit)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Proposal list failed: {str(e)}")


@app.post("/api/ai/proposals")
async def create_ai_proposal(request: CreateProposalRequest):
    """Create a reviewed graph mutation proposal without applying it."""
    try:
        patches = [patch.dict(exclude_none=True) for patch in request.patches]
        return intelligence.create_proposal(
            title=request.title,
            intent=request.intent,
            patches=patches,
            provider=request.provider,
            confidence=request.confidence,
            provenance=request.provenance,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Proposal creation failed: {str(e)}")


@app.post("/api/ai/proposals/{proposal_id}/approve")
async def approve_ai_proposal(proposal_id: str, request: ReviewProposalRequest):
    """Approve and apply a pending AI proposal."""
    try:
        proposal = intelligence.approve_proposal(proposal_id, reviewer=request.reviewer)
        await collab.broadcast_message({
            "type": "database_updated",
            "changes": proposal.get("result", {}).get("applied", []),
            "reload_required": True,
        })
        return proposal
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Proposal approval failed: {str(e)}")


@app.post("/api/ai/proposals/{proposal_id}/reject")
async def reject_ai_proposal(proposal_id: str, request: ReviewProposalRequest):
    """Reject a pending AI proposal."""
    try:
        return intelligence.reject_proposal(proposal_id, reviewer=request.reviewer)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Proposal rejection failed: {str(e)}")


# ==================== COLLABORATION ENDPOINTS ====================

def _resolve_active_db_meta() -> tuple[Optional[str], Optional[str]]:
    """Match the running DATABASE_PATH against kg_databases.json and return
    (database_id, schema_type) for the active database. Returns (None, None)
    if no registered database matches the active path — common during tests
    against a temp DB, and acceptable as the field is documented as optional.
    """
    try:
        active_resolved = str(db.DATABASE_PATH.resolve())
        registry = rag_studio.kg_databases()
        for entry in registry.get("databases", []):
            if entry.get("resolved_path") == active_resolved:
                return entry.get("id"), entry.get("schema_type")
    except Exception:
        # Filesystem or JSON errors must not break /api/context.
        pass
    return None, None


@app.get("/api/context")
async def get_context():
    """Get current collaboration context (for Claude)"""
    try:
        return collab.get_current_context()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/context")
async def update_context(context: ContextUpdate):
    """Update collaboration context (from user interactions). When the
    caller does not supply active_db / schema_type, the backend resolves
    them from kg_databases.json so the agent always sees which DB the
    user is working against."""
    try:
        active_db = context.active_db
        schema_type = context.schema_type
        if active_db is None or schema_type is None:
            resolved_db, resolved_schema = _resolve_active_db_meta()
            active_db = active_db or resolved_db
            schema_type = schema_type or resolved_schema

        updated = collab.update_context(
            active_node=context.active_node,
            selected_nodes=context.selected_nodes,
            view_mode=context.view_mode,
            filters=context.filters,
            user_message=context.user_message,
            active_db=active_db,
            schema_type=schema_type,
            viewport_bounds=context.viewport_bounds,
            search_state=context.search_state,
            undo_redo_history=context.undo_redo_history,
            panel_state=context.panel_state,
            session_id=context.session_id,
            active_profile=context.active_profile,
        )

        # Stage 9: dual-emit retired — only the versioned envelope ships.
        envelope = collab._emit_event(
            "context_updated",
            {"context": updated},
            active_profile=context.active_profile,
        )
        await collab.broadcast_message(envelope)

        return updated
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/llm/generate")
async def llm_generate(body: LLMGenerateRequest):
    """Carrier swap M2 (2026-06-28) — synchronous LLM-prompt endpoint.

    canvas-os's AtlasCopilot binds here. v0.1 returns a structured stub
    that exercises AtlasCopilot's JSON-action parser path so the canvas
    can be steered programmatically even without a real LLM hop. A future
    milestone routes through ~/NLKE-cascade/ for real provider routing
    (Anthropic / OpenAI / Gemini / local).

    Stub behavior: if the prompt mentions "test" or "demo", returns a
    structured JSON-action block that adds 3 nodes + 2 edges. Otherwise
    returns a friendly canned response. Either way the response shape
    matches what AtlasCopilot expects: { text: string }.
    """
    prompt_lower = body.prompt.lower().strip()

    if "test" in prompt_lower or "demo" in prompt_lower or "build" in prompt_lower:
        text = (
            "Acknowledged. Wiring a minimal test workflow onto the canvas.\n\n"
            "```json\n"
            "{\n"
            '  "actions": [\n'
            '    { "type": "clear_canvas" },\n'
            '    { "type": "add_node", "id": "n_trig", "nodeType": "trigger",\n'
            '      "label": "Trigger", "x": 120, "y": 200 },\n'
            '    { "type": "add_node", "id": "n_agent", "nodeType": "agent",\n'
            '      "label": "LLM Agent", "x": 420, "y": 200 },\n'
            '    { "type": "add_node", "id": "n_view", "nodeType": "viewport",\n'
            '      "label": "Viewport Sink", "x": 720, "y": 200 },\n'
            '    { "type": "add_edge", "source": "n_trig", "target": "n_agent" },\n'
            '    { "type": "add_edge", "source": "n_agent", "target": "n_view" }\n'
            "  ]\n"
            "}\n"
            "```"
        )
    else:
        text = (
            "I'm Atlas, the canvas-os copilot. I'm currently running on the "
            "kg-factory M2 stub — a real LLM provider router lands in a future "
            "milestone. Try a prompt with 'test' or 'demo' to see the canvas "
            "scaffolding flow."
        )

    return {"text": text, "stub": True, "model": body.model or "kg-factory-stub-v0.1"}


# ── M5b (2026-06-28) — canvas-os memory endpoints (NLKE-backed) ─────────
# These four endpoints are what the M5a hook scripts at
# scripts/canvas-os-memory/ post to. Closing the contract: the hooks
# fire-and-forget, these endpoints validate + delegate to NLKE.
# The bridge module (backend/nlke_bridge.py) handles the singleton
# init + the SQL connection lifecycle.

@app.get("/api/nlke/memory/healthz")
async def nlke_memory_healthz():
    """Cheap health probe. Does not trigger NLKE init."""
    import nlke_bridge
    return nlke_bridge.health()


@app.post("/api/nlke/memory/store_episode")
async def nlke_memory_store_episode(body: NLKEMemoryStoreRequest):
    """Store an episode via NLKE's MemoryStore. Returns the episode id."""
    import nlke_bridge
    try:
        episode_id = nlke_bridge.store_episode(
            content=body.content,
            session_id=body.session_id,
            source=body.source,
            speaker=body.speaker,
            metadata=body.metadata,
        )
        return {"ok": True, "episode_id": episode_id}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"store_episode failed: {e}")


@app.get("/api/nlke/memory/recent")
async def nlke_memory_recent(limit: int = 10):
    """Last N episodes. Used by the M5a SessionStart hook for context injection."""
    import nlke_bridge
    try:
        episodes = nlke_bridge.recent_episodes(limit=limit)
        return {"episodes": episodes, "count": len(episodes)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"recent_episodes failed: {e}")


@app.post("/api/nlke/memory/recall")
async def nlke_memory_recall(body: NLKEMemoryRecallRequest):
    """Hybrid-search recall (BM25 + NLKE's threshold-gated semantic layer).

    This is the Gap-#2 closure from the claude-mem comparison — NLKE already
    has hybrid retrieval shipped, we just expose it. ChromaDB is intentionally
    not adopted; NLKE's depth is sufficient and stays Termux-native.
    """
    import nlke_bridge
    try:
        hits = nlke_bridge.recall(
            query=body.query,
            k=body.k,
            include_episodes=body.include_episodes,
        )
        return {"hits": hits, "count": len(hits)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"recall failed: {e}")


# ─── coding-expert bridge endpoints (UPGRADE 2 of lazy-coalescing-abelson Cycle 1 amendment) ───
# Read-only proxy to ~/gemini-KG-RAG-coding-expert/kg_rag.db. Composes the shipped
# substrate (1220 nodes / 371 deprecated entries) into Atlas's persona-tool surface.
# Per case study §5.2 + plan §13.9 — the dissolution of UPGRADE 1' (stdio MCP from browser)
# forced the substrate-honest reframe: composition via kg-factory backend HTTP, not MCP.

@app.get("/api/coding-expert/stats")
async def coding_expert_stats():
    """Diagnostic. Mirrors mcp__gemini-kg-rag__kg_stats for verification parity."""
    import coding_expert_bridge
    try:
        return coding_expert_bridge.stats()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"coding_expert_stats failed: {e}")


@app.post("/api/coding-expert/search")
async def coding_expert_search(body: dict):
    """LIKE-based name+content search, deprecation-filtered by default.

    Body: {"query": str, "filter_deprecated": bool = True, "limit": int = 10}
    """
    import coding_expert_bridge
    query = body.get("query", "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")
    try:
        hits = coding_expert_bridge.search(
            query=query,
            filter_deprecated=body.get("filter_deprecated", True),
            limit=int(body.get("limit", 10)),
        )
        return {"hits": hits, "count": len(hits), "query": query}
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"coding_expert_search failed: {e}")


@app.post("/api/coding-expert/get_impact")
async def coding_expert_get_impact(body: dict):
    """For a given API symbol name, return deprecation status + replacement (if any).

    Body: {"api_name": str}
    """
    import coding_expert_bridge
    api_name = body.get("api_name", "").strip()
    if not api_name:
        raise HTTPException(status_code=400, detail="api_name is required")
    try:
        return coding_expert_bridge.get_impact(api_name)
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"coding_expert_get_impact failed: {e}")


@app.post("/api/coding-expert/find_exemplar")
async def coding_expert_find_exemplar(body: dict):
    """Find Exemplar nodes (shipped MVP code blocks) by name match.

    Body: {"mvp_name": str, "limit": int = 5}
    """
    import coding_expert_bridge
    mvp_name = body.get("mvp_name", "").strip()
    if not mvp_name:
        raise HTTPException(status_code=400, detail="mvp_name is required")
    try:
        hits = coding_expert_bridge.find_exemplar(
            mvp_name=mvp_name, limit=int(body.get("limit", 5))
        )
        return {"exemplars": hits, "count": len(hits)}
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"coding_expert_find_exemplar failed: {e}")


# ─── ngf-kernel KIND-library bridge (Cycle 4 Phase 4.2 — 2026-06-30) ──────────
# Read-only proxy to ~/ngf-kernel/kinds/*.ngf.md. Same HTTP-backend-as-proxy
# pattern as coding-expert + su + devhub bridges. Per lazy-coalescing-abelson
# plan §13.9 — composition via kg-factory backend HTTP, not stdio MCP.
# 40 KIND specs registered as of 2026-06-30 (incl. 9 from Cycle 4).

@app.get("/api/ngf-kernel/stats")
async def ngf_kernel_stats():
    """Diagnostic — KIND library scale + root path."""
    import ngf_kernel_bridge
    try:
        return ngf_kernel_bridge.stats()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_kernel_stats failed: {e}")


@app.get("/api/ngf-kernel/kinds")
async def ngf_kernel_list_kinds():
    """List all KINDs in ~/ngf-kernel/kinds/ with brief metadata.

    Returns {source, count, kinds: [{kind_name, title, status, slot_count, written, file}]}.
    """
    import ngf_kernel_bridge
    try:
        return ngf_kernel_bridge.list_kinds()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_kernel_list_kinds failed: {e}")


@app.get("/api/ngf-kernel/kinds/{name}")
async def ngf_kernel_get_kind(name: str):
    """Raw .ngf.md content for one KIND. Accepts `voice_command` or `KIND-voice_command`."""
    import ngf_kernel_bridge
    try:
        return ngf_kernel_bridge.get_kind(name)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_kernel_get_kind failed: {e}")


@app.get("/api/ngf-kernel/kinds/{name}/spec")
async def ngf_kernel_get_spec(name: str):
    """Parsed frontmatter + slot extraction for one KIND.

    Returns {kind_name, title, written, intent_user, intent_ai, edges,
    slot_count, kind_contract, all_slots}.
    """
    import ngf_kernel_bridge
    try:
        return ngf_kernel_bridge.get_spec(name)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_kernel_get_spec failed: {e}")


# ─── claude-tools bridge endpoints (M10b 2026-06-30) ───────────────────────────
# Read + install ~/.claude/{skills,agents,commands,hooks}/*.md as kernel-
# validated NLKE episodes. The 5th bridge in the series; HTTP-backend-as-
# proxy composition per Cycle 1 §13.9. Strict-by-default kernel validation
# (must-have A); NLKE indexing (must-have B); SCD2 supersession (good-have C);
# provenance metadata (must-have F). Voice flow lives in extended-tools.ts.

@app.get("/api/claude-tools/stats")
async def claude_tools_stats(agent_id: str = Depends(verify_agent_key)):
    """Counts per kind. Backs the DevHub Claude Tools panel + persona tools."""
    import claude_tools_bridge
    try:
        return claude_tools_bridge.stats()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"claude_tools_stats failed: {e}")


@app.get("/api/claude-tools/{kind}")
async def claude_tools_list(kind: str, agent_id: str = Depends(verify_agent_key)):
    """List tools for one kind. kind ∈ {skills, agents, commands, hooks}."""
    import claude_tools_bridge
    try:
        return claude_tools_bridge.list_tools(kind)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"claude_tools_list failed: {e}")


@app.get("/api/claude-tools/{kind}/{name}")
async def claude_tools_get(kind: str, name: str, agent_id: str = Depends(verify_agent_key)):
    """Get one tool's content + frontmatter + validation result."""
    import claude_tools_bridge
    try:
        return claude_tools_bridge.get_tool(kind, name)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"claude_tools_get failed: {e}")


@app.post("/api/claude-tools/install")
async def claude_tools_install(
    body: ClaudeToolsInstallRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Validate + ingest a Claude tool into NLKE. Emits 3 SAG events
    (validated_against_kind, optionally superseded, loaded). When strict
    and validation fails, returns ok=False without ingesting.
    """
    import claude_tools_bridge
    import uuid as _uuid
    session_id = body.session_id or f"claude-tools-install-{_uuid.uuid4()}"
    trace_id = body.trace_id or str(_uuid.uuid4())
    request_id = str(_uuid.uuid4())

    try:
        # Pre-validate so we can emit the validation event even on strict reject
        try:
            tool = claude_tools_bridge.get_tool(body.kind, body.name)
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        val = tool["validation"]
        val_event = sag.record_event(
            DATABASE_PATH,
            kind="canvas_os.claude_tool_validated_against_kind",
            session_id=session_id,
            caller_id=agent_id,
            owner_namespace="canvas_os",
            trace_id=trace_id,
            payload={
                "request_id": request_id,
                "trace_id": trace_id,
                "parent_event_id": None,
                "tool_kind": tool["kind"],
                "tool_name": tool["name"],
                "kind_lookup_result": {
                    "kind_spec_version": val["kind_spec_version"],
                    "kernel_spec_used": val["kernel_spec_used"],
                },
                "validation_passed": bool(val["validation_passed"]),
                "missing_slots": list(val["missing_slots"]),
            },
        )

        result = claude_tools_bridge.install_tool(body.kind, body.name, strict=body.strict)
        if not result.get("ok"):
            return {**result, "session_id": session_id, "trace_id": trace_id}

        if result.get("superseded"):
            sag.record_event(
                DATABASE_PATH,
                kind="canvas_os.claude_tool_superseded",
                session_id=session_id,
                caller_id=agent_id,
                owner_namespace="canvas_os",
                trace_id=trace_id,
                payload={
                    "request_id": request_id,
                    "trace_id": trace_id,
                    "parent_event_id": val_event.get("id"),
                    "tool_name": result["tool_name"],
                    "prior_episode_id": result.get("prior_episode_id") or "",
                    "new_episode_id": result.get("episode_id") or "",
                    "diff_summary": f"content_hash changed → {result.get('content_hash')}",
                },
            )

        sag.record_event(
            DATABASE_PATH,
            kind="canvas_os.claude_tool_loaded",
            session_id=session_id,
            caller_id=agent_id,
            owner_namespace="canvas_os",
            trace_id=trace_id,
            payload={
                "request_id": request_id,
                "trace_id": trace_id,
                "parent_event_id": val_event.get("id"),
                "tool_kind": result["kind"],
                "tool_name": result["tool_name"],
                "kind_spec_version": val["kind_spec_version"],
                "provenance_path": tool["path"],
                "nlke_episode_id": result.get("episode_id"),
            },
        )
        return {**result, "session_id": session_id, "trace_id": trace_id}
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"claude_tools_install failed: {e}")


@app.post("/api/claude-tools/validate")
async def claude_tools_validate(
    body: ClaudeToolsInstallRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Dry-run validate. Does not write to NLKE; does not emit loaded event."""
    import claude_tools_bridge
    import uuid as _uuid
    session_id = body.session_id or f"claude-tools-validate-{_uuid.uuid4()}"
    trace_id = body.trace_id or str(_uuid.uuid4())
    request_id = str(_uuid.uuid4())
    try:
        result = claude_tools_bridge.validate_only(body.kind, body.name)
        sag.record_event(
            DATABASE_PATH,
            kind="canvas_os.claude_tool_validated_against_kind",
            session_id=session_id,
            caller_id=agent_id,
            owner_namespace="canvas_os",
            trace_id=trace_id,
            payload={
                "request_id": request_id,
                "trace_id": trace_id,
                "parent_event_id": None,
                "tool_kind": result["kind"],
                "tool_name": result["name"],
                "kind_lookup_result": {
                    "kind_spec_version": result["validation"]["kind_spec_version"],
                    "kernel_spec_used": result["validation"]["kernel_spec_used"],
                },
                "validation_passed": bool(result["validation"]["validation_passed"]),
                "missing_slots": list(result["validation"]["missing_slots"]),
            },
        )
        return {**result, "session_id": session_id, "trace_id": trace_id}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"claude_tools_validate failed: {e}")


@app.post("/api/claude-tools/recall")
async def claude_tools_recall(
    body: ClaudeToolsRecallRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Recall installed Claude tools by semantic query. Filters NLKE hits to
    source=claude_tools_install client-side. Emits one recall_invoked event."""
    import nlke_bridge
    import uuid as _uuid
    session_id = body.session_id or f"claude-tools-recall-{_uuid.uuid4()}"
    trace_id = body.trace_id or str(_uuid.uuid4())
    request_id = str(_uuid.uuid4())
    try:
        all_hits = nlke_bridge.recall(query=body.query, k=max(body.k * 3, 30), include_episodes=True)
        hits = [h for h in all_hits if h.get("source") == "claude_tools_install"][: body.k]
        sag.record_event(
            DATABASE_PATH,
            kind="canvas_os.claude_tool_recall_invoked",
            session_id=session_id,
            caller_id=agent_id,
            owner_namespace="canvas_os",
            trace_id=trace_id,
            payload={
                "request_id": request_id,
                "trace_id": trace_id,
                "parent_event_id": None,
                "query": body.query,
                "matches": len(hits),
                "faithfulness_band": None,
            },
        )
        return {"hits": hits, "count": len(hits), "session_id": session_id, "trace_id": trace_id}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"claude_tools_recall failed: {e}")


# ─── ngf-export bridge endpoints (M10e 2026-07-01 — sister to M10b) ──────────
# Export canvas → .ngf.md + sidecar; import .ngf.md → kernel-validated canvas
# state. Same shape as claude_tools_bridge but opposite direction. STRICT
# KIND-graph validation on import; ?force=true override emits override event.

@app.get("/api/ngf-export/stats")
async def ngf_export_stats(agent_id: str = Depends(verify_agent_key)):
    """Counts + total bytes for exports dir."""
    import ngf_export_bridge
    try:
        return ngf_export_bridge.stats()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_export_stats failed: {e}")


@app.get("/api/ngf-export/list")
async def ngf_export_list(limit: int = 50, agent_id: str = Depends(verify_agent_key)):
    """List recent exports with title + sidecar presence."""
    import ngf_export_bridge
    try:
        return ngf_export_bridge.list_exports(limit=limit)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_export_list failed: {e}")


@app.get("/api/ngf-export/{filename}")
async def ngf_export_read(filename: str, agent_id: str = Depends(verify_agent_key)):
    """Read one export's content + sidecar + validation."""
    import ngf_export_bridge
    try:
        return ngf_export_bridge.read_export(filename)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_export_read failed: {e}")


@app.post("/api/ngf-export/canvas")
async def ngf_export_canvas(
    body: NgfExportRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Write .ngf.md + optional sidecar; ingest provenance into NLKE.
    Emits canvas_os.canvas_exported_to_ngf on success."""
    import ngf_export_bridge
    import uuid as _uuid
    session_id = body.session_id or f"ngf-export-{_uuid.uuid4()}"
    trace_id = body.trace_id or str(_uuid.uuid4())
    request_id = str(_uuid.uuid4())
    try:
        result = ngf_export_bridge.write_export(
            title=body.title,
            ngf_content=body.ngf_content,
            sidecar=body.sidecar,
            nodes_count=body.nodes_count,
            edges_count=body.edges_count,
        )
        sag.record_event(
            DATABASE_PATH,
            kind="canvas_os.canvas_exported_to_ngf",
            session_id=session_id,
            caller_id=agent_id,
            owner_namespace="canvas_os",
            trace_id=trace_id,
            payload={
                "request_id": request_id,
                "trace_id": trace_id,
                "parent_event_id": None,
                "export_path": result["path"],
                "title": body.title,
                "nodes_count": body.nodes_count,
                "edges_count": body.edges_count,
                "sidecar_emitted": bool(result.get("sidecar_emitted")),
                "provenance_episode_id": result.get("provenance_episode_id"),
            },
        )
        return {**result, "session_id": session_id, "trace_id": trace_id}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_export_canvas failed: {e}")


@app.post("/api/ngf-export/import")
async def ngf_export_import(
    body: NgfImportRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Read a .ngf.md path; STRICT KIND-graph validation by default.
    Emits canvas_os.ngf_imported_to_canvas on success; additionally fires
    canvas_os.ngf_import_force_used when force=true on a failing file."""
    import ngf_export_bridge
    import uuid as _uuid
    session_id = body.session_id or f"ngf-import-{_uuid.uuid4()}"
    trace_id = body.trace_id or str(_uuid.uuid4())
    request_id = str(_uuid.uuid4())
    try:
        result = ngf_export_bridge.import_ngf(path=body.path, force=body.force)
        if not result.get("ok"):
            return {**result, "session_id": session_id, "trace_id": trace_id}

        if result.get("force_used"):
            sag.record_event(
                DATABASE_PATH,
                kind="canvas_os.ngf_import_force_used",
                session_id=session_id,
                caller_id=agent_id,
                owner_namespace="canvas_os",
                trace_id=trace_id,
                payload={
                    "request_id": request_id,
                    "trace_id": trace_id,
                    "parent_event_id": None,
                    "import_path": result["path"],
                    "missing_slots": list(result["validation"]["missing_slots"]),
                    "reason": "architect override on KIND-graph validation failure",
                },
            )

        sag.record_event(
            DATABASE_PATH,
            kind="canvas_os.ngf_imported_to_canvas",
            session_id=session_id,
            caller_id=agent_id,
            owner_namespace="canvas_os",
            trace_id=trace_id,
            payload={
                "request_id": request_id,
                "trace_id": trace_id,
                "parent_event_id": None,
                "import_path": result["path"],
                "title": None,
                "nodes_count": 0,
                "edges_count": 0,
                "sidecar_loaded": bool(result.get("sidecar_loaded")),
                "kind_validation_passed": bool(result["validation"]["validation_passed"]),
                "missing_slots": list(result["validation"]["missing_slots"]),
            },
        )
        return {**result, "session_id": session_id, "trace_id": trace_id}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_export_import failed: {e}")


@app.post("/api/ngf-export/recall")
async def ngf_export_recall(
    body: NgfExportRecallRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Semantic recall over canvas exports (NLKE domain=canvas-exports)."""
    import nlke_bridge
    try:
        all_hits = nlke_bridge.recall(query=body.query, k=max(body.k * 3, 30), include_episodes=True)
        hits = [h for h in all_hits if h.get("source") == "canvas_exports"][: body.k]
        return {"hits": hits, "count": len(hits)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"ngf_export_recall failed: {e}")


# ─── /su bridge endpoints (Cycle 2 Phase 3.1 — substrate-grounded /su lens) ───
# Read-only parser of ~/.../ARIA-Therapeutic--main/src/{store,components/su}/*.
# Substrate truth per case-study-cycle-2-2026-06-30.ngf.md §5.0:
#   ObjectType union = 12 values (lab.ts:25)
#   LogicBlockType union = 10 values (lab.ts:68)
#   12 distinct lab type definitions in lab.ts
#   5 function categories in constants.ts
#   130 voice commands in voiceHandler.ts
# All endpoints are GET (read-only). 60s in-memory cache per endpoint.

@app.get("/api/su/object-types")
async def su_object_types():
    """The 12 ObjectType values from lab.ts."""
    import su_bridge
    try:
        return su_bridge.object_types()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/su/logic-block-types")
async def su_logic_block_types():
    """The 10 LogicBlockType values from lab.ts."""
    import su_bridge
    try:
        return su_bridge.logic_block_types()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/su/lab-type-system")
async def su_lab_type_system():
    """Full 12-type catalog from lab.ts (types + interfaces)."""
    import su_bridge
    try:
        return su_bridge.lab_type_system()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/su/function-categories")
async def su_function_categories():
    """The 5 named function arrays from constants.ts."""
    import su_bridge
    try:
        return su_bridge.function_categories()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/su/color-map")
async def su_color_map():
    """UI BLOCK_TYPE_COLORS from LogicEditor (with divergence flagged)."""
    import su_bridge
    try:
        return su_bridge.color_map()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/su/stats")
async def su_stats():
    """Diagnostic — voice command count + per-file LOC."""
    import su_bridge
    try:
        return su_bridge.stats()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


# ─── /api/devhub/* — Unified Atlas DevHub bridge (Cycle 3 Phase 3.2) ───
# Read-only queries over collaboration_events for the DevHub sheet's 6 panels
# (logs / commands / mutations / journeys / outcomes / health). Errors panel
# stays on existing /api/atlas/* surface (atlas-console transport).
#
# Declarum-correct ID scheme declared at Phase 3.2 start: event kinds
# canvas_os.devhub_query_invoked/returned carry request_id + optional
# trace_id + parent_event_id for cross-panel joinability.

@app.get("/api/devhub/logs")
async def devhub_logs(since_id: int = 0, limit: int = 50, level: Optional[str] = None):
    """Recent canvas_os.log_recorded entries. Optional level filter."""
    import devhub_bridge
    try:
        return devhub_bridge.query_logs(since_id=since_id, limit=limit, level=level)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"devhub_logs failed: {e}")


@app.get("/api/devhub/commands")
async def devhub_commands(since_id: int = 0, limit: int = 50, command_name: Optional[str] = None):
    """Recent aria_command_dispatched + completed pairs (Cycle 1 Day 2 events)."""
    import devhub_bridge
    try:
        return devhub_bridge.query_commands(since_id=since_id, limit=limit, command_name=command_name)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"devhub_commands failed: {e}")


@app.get("/api/devhub/mutations")
async def devhub_mutations(since_id: int = 0, limit: int = 50):
    """Recent canvas state changes: node_added, edge_added, lens_switched, etc."""
    import devhub_bridge
    try:
        return devhub_bridge.query_mutations(since_id=since_id, limit=limit)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"devhub_mutations failed: {e}")


@app.get("/api/devhub/journeys")
async def devhub_journeys(since_id: int = 0, limit: int = 30):
    """Recent canvas_os.journey_classified records (Cycle 3 Phase 3.1 primitive)."""
    import devhub_bridge
    try:
        return devhub_bridge.query_journeys(since_id=since_id, limit=limit)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"devhub_journeys failed: {e}")


@app.get("/api/devhub/outcomes")
async def devhub_outcomes(since_id: int = 0, limit: int = 30):
    """Recent canvas_os.outcome_derived records (Cycle 3 Phase 3.1 primitive)."""
    import devhub_bridge
    try:
        return devhub_bridge.query_outcomes(since_id=since_id, limit=limit)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"devhub_outcomes failed: {e}")


@app.get("/api/devhub/health")
async def devhub_health():
    """Aggregate: per-source event counts + last-seen + error indicator."""
    import devhub_bridge
    try:
        return devhub_bridge.query_health()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"devhub_health failed: {e}")


@app.get("/api/devhub/stats")
async def devhub_stats():
    """Diagnostic — devhub bridge health probe."""
    import devhub_bridge
    return devhub_bridge.stats()


@app.post("/api/chat")
async def send_chat_message(message: ChatMessage):
    """Send chat message from user to Claude"""
    try:
        # Update context with user message if provided
        if message.context:
            resolved_db, resolved_schema = _resolve_active_db_meta()
            collab.update_context(
                active_node=message.context.get("active_node"),
                selected_nodes=message.context.get("selected_nodes"),
                view_mode=message.context.get("view_mode"),
                filters=message.context.get("filters"),
                user_message=message.message,
                active_db=message.context.get("active_db") or resolved_db,
                schema_type=message.context.get("schema_type") or resolved_schema,
                viewport_bounds=message.context.get("viewport_bounds"),
                search_state=message.context.get("search_state"),
                panel_state=message.context.get("panel_state"),
                session_id=message.context.get("session_id"),
                active_profile=message.context.get("active_profile"),
            )

        # Add message to collaboration messages
        msg = collab.add_message(
            sender="user",
            message=message.message,
            highlight_nodes=[]
        )

        # Stage 9: dual-emit retired — only the versioned envelope ships.
        envelope = collab._emit_event(
            "user_message",
            {"message": msg},
            active_profile=(message.context or {}).get("active_profile"),
        )
        await collab.broadcast_message(envelope)

        return {
            "message_id": msg["message_id"],
            "status": "delivered",
            "timestamp": msg["timestamp"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def _deliver_agent_chat(
    agent_id: str,
    message: str,
    highlight_nodes: Optional[List[str]],
    action_required: bool,
) -> Dict[str, Any]:
    """Shared handler for chat-from-agent messages.

    Stage 7: both /api/chat/claude (legacy, unauth) and /api/chat/agent
    (provider-neutral, X-Agent-Key required) funnel through here so the
    persisted row and the broadcast envelopes are identical regardless of
    route. We dual-emit BOTH event types during the transition:

      * `claude_response` — legacy, existing consumers.
      * `agent_response`  — provider-neutral, new consumers (and Stage 9's
        survivor once `claude_response` is retired).

    Each event type also dual-emits its legacy bare-dict frame alongside
    the envelope, mirroring the Stage 4 pattern. So a single chat lands
    four WebSocket frames during the transition window — Stage 9 collapses
    this to one (agent_response envelope only).
    """
    msg = collab.add_message(
        sender="claude",
        message=message,
        highlight_nodes=highlight_nodes,
        action_required=action_required,
        agent_id=agent_id,
    )

    base_payload = {
        "agent_id": agent_id,
        "message": msg["message"],
        "highlight_nodes": msg["highlight_nodes"],
        "action_required": msg["action_required"],
        "timestamp": msg["timestamp"],
    }

    # Stage 9: legacy bare-dict frames retired. We still emit BOTH
    # event types (claude_response + agent_response) per Stage 7 since
    # the deprecation of claude_response is a separate downstream cut.
    legacy_envelope = collab._emit_event("claude_response", base_payload)
    await collab.broadcast_message(legacy_envelope)

    neutral_envelope = collab._emit_event("agent_response", base_payload)
    await collab.broadcast_message(neutral_envelope)

    return {
        "message_id": msg["message_id"],
        "agent_id": agent_id,
        "status": "delivered",
        "timestamp": msg["timestamp"],
    }


@app.post("/api/chat/claude")
async def send_claude_message(message: ClaudeMessage):
    """Send message from Claude to user (legacy alias for /api/chat/agent).

    Stage 7: unauth-friendly, routes through the shared helper with the
    bootstrap "claude-legacy" identity so the persisted row gets an
    agent_id like every other agent message. Stage 9 will deprecate this.
    """
    try:
        return await _deliver_agent_chat(
            agent_id="claude-legacy",
            message=message.message,
            highlight_nodes=message.highlight_nodes,
            action_required=message.action_required,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat/agent")
async def send_agent_message(
    message: AgentMessage,
    agent_id: str = Depends(verify_agent_key),
):
    """Send message from an agent to the user — provider-neutral.

    Stage 7: requires X-Agent-Key. The verified agent_id is used as the
    message's agent identity (so the persisted row reflects exactly who
    posted it). Behaves identically to /api/chat/claude otherwise — the
    shared `_deliver_agent_chat` helper handles row insert and the
    dual event-type / dual-shape broadcast.
    """
    try:
        return await _deliver_agent_chat(
            agent_id=agent_id,
            message=message.message,
            highlight_nodes=message.highlight_nodes,
            action_required=message.action_required,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/messages")
async def get_messages(limit: int = 50):
    """Get recent chat messages"""
    try:
        return {
            "messages": collab.get_recent_messages(limit=limit)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/messages/unread")
async def get_unread_messages(
    recipient: str = "agent",
    agent_id: str = Depends(verify_agent_key),
):
    """Get unread messages addressed to a recipient.

    recipient="agent" (default) returns user-sent messages the agent has
    not yet acknowledged. recipient="user" returns agent-sent messages
    the UI has not yet displayed. Backed by CollaborationManager.get_unread_messages.

    Requires X-Agent-Key header.
    """
    # CollaborationManager keys unread state by sender, where for_sender is
    # the *requesting* party. "agent" and "claude" are equivalent here
    # during the provider-neutral transition (Stage 7).
    for_sender = "claude" if recipient in ("agent", "claude") else "user"
    try:
        return {"messages": collab.get_unread_messages(for_sender=for_sender)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/messages/read")
async def mark_messages_read(
    request: MarkMessagesReadRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Mark a list of message ids as read. Idempotent — re-marking is a no-op.

    Requires X-Agent-Key header.
    """
    try:
        if not request.message_ids:
            return {"marked_read": 0}
        collab.mark_messages_read(request.message_ids)
        return {"marked_read": len(request.message_ids)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/profiles")
async def list_profiles():
    """List available Context Visibility Profiles and the currently
    active one. Frontend uses this to populate the profile selector
    dropdown in the Layout header."""
    return {
        "active_profile": sag_profiles.get_active_profile(),
        "available_profiles": sag_profiles.list_profiles(),
    }


@app.post("/api/profile/activate")
async def activate_profile(request: ProfileActivateRequest):
    """Switch the active Context Visibility Profile. Emits a
    `profile_changed` envelope so connected clients can sync their
    local state (and so the event log records the moment of switch)."""
    if not sag_profiles.has_profile(request.profile_name):
        raise HTTPException(
            status_code=404,
            detail=f"unknown profile: {request.profile_name!r}",
        )
    previous = sag_profiles.get_active_profile()
    sag_profiles.set_active_profile(request.profile_name)

    envelope = collab._emit_event(
        "profile_changed",
        {
            "previous": previous,
            "active_profile": request.profile_name,
            "available_profiles": sag_profiles.list_profiles(),
        },
        active_profile=request.profile_name,
    )
    # Stage 9: legacy bare-dict frame retired.
    await collab.broadcast_message(envelope)
    return {"active_profile": request.profile_name, "previous": previous}


@app.get("/api/events")
async def get_events(
    since_sequence: int = 0,
    limit: int = 100,
    agent_id: str = Depends(verify_agent_key),
):
    """Catch-up: return envelope events with sequence > since_sequence,
    ordered oldest-first.

    Auth: X-Agent-Key required. Events expose strictly more data than
    the unread message queue (full envelope log incl. context changes
    and mutation history), so they inherit the same auth floor as the
    Stage 3 endpoints. If a future replay UI needs frontend access,
    revisit with a session-token or pass-through auth flow.
    """
    try:
        return {
            "events": collab.get_events_since(
                since_sequence=since_sequence, limit=limit
            )
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _command_target(cmd_type: str, node_id: Optional[str], edge_id: Optional[str]) -> str:
    """Short, audit-friendly description of what a command touches."""
    return f"{cmd_type}:{node_id or edge_id or 'new'}"


@app.post("/api/command")
async def propose_command(
    command: CommandRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Stage 8: agents propose commands; users approve them.

    Authoritative behavior:
      1. Verify X-Agent-Key (FastAPI dependency).
      2. Resolve the verified agent's allowlist.
      3. Check the active profile's allowlist (set_active_profile in
         sag_profiles tracks the current selection).
      4. Intersect them. If the requested command_type is in BOTH,
         insert the proposal as `pending`, emit `command_proposed`,
         and audit `allowed`. Otherwise audit `denied` + 403.
      5. Return the pending id so the agent can reference it later.
    """
    try:
        agent = collab.get_agent(agent_id) or {}
        agent_allowed = set(agent.get("allowed_command_types") or [])
        active_profile = sag_profiles.get_active_profile()
        profile_def = sag_profiles.get_profile(active_profile)
        profile_allowed_raw = profile_def.get("allowed_command_types", [])
        if profile_allowed_raw == "*":
            profile_allowed = agent_allowed  # wildcard ⇒ no profile-side restriction
        else:
            profile_allowed = set(profile_allowed_raw)

        intersection = agent_allowed & profile_allowed
        target = _command_target(command.command_type, command.node_id, command.edge_id)

        if command.command_type not in intersection:
            collab.write_audit(
                agent_id=agent_id,
                action="command_proposed",
                target=target,
                request_payload=command.model_dump(),
                result="denied",
                result_detail=(
                    f"profile={active_profile} agent_allowed={sorted(agent_allowed)} "
                    f"profile_allowed={sorted(profile_allowed)}"
                ),
            )
            raise HTTPException(
                status_code=403,
                detail=(
                    f"command_type {command.command_type!r} not in "
                    f"agent ∩ profile allowlist (profile={active_profile})"
                ),
            )

        # Emit the envelope FIRST so its event_id can be persisted on the
        # command row, then insert the proposal row, then broadcast.
        envelope_payload = {
            "agent_id": agent_id,
            "command_type": command.command_type,
            "node_id": command.node_id,
            "edge_id": command.edge_id,
            "updates": command.updates,
            "reason": command.reason,
        }
        envelope = collab._emit_event("command_proposed", envelope_payload)

        cmd_record = collab.add_command(
            command_type=command.command_type,
            node_id=command.node_id,
            edge_id=command.edge_id,
            updates=command.updates,
            reason=command.reason,
            agent_id=agent_id,
            active_profile=active_profile,
            proposal_event_id=envelope["event_id"],
        )

        # Stage 9: legacy bare-dict frame retired. Envelope payload is
        # re-broadcast with the command_id injected — the command_id
        # didn't exist when _emit_event ran (envelope predates the row).
        await collab.broadcast_message({**envelope, "payload": {
            **envelope_payload,
            "command_id": cmd_record["command_id"],
        }})

        collab.write_audit(
            agent_id=agent_id,
            action="command_proposed",
            target=target,
            request_payload=command.model_dump(),
            result="allowed",
            result_detail=f"command_id={cmd_record['command_id']} profile={active_profile}",
        )

        return {
            "success": True,
            "command_id": cmd_record["command_id"],
            "status": "pending",
            "agent_id": agent_id,
            "active_profile": active_profile,
            "proposal_event_id": envelope["event_id"],
            "message": (
                f"Proposed; awaiting user approval (id={cmd_record['command_id']})"
            ),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/commands/pending")
async def list_pending_commands(agent_id: str = Depends(verify_agent_key)):
    """List pending proposals. Auth-gated so callers can scope to their
    own proposals (UI uses this without auth via the bootstrap agent)."""
    return {"commands": collab.get_pending_commands()}


async def _run_approved_command(cmd_row: Dict[str, Any]) -> Dict[str, Any]:
    """Execute a `pending` command after approval and broadcast the result.

    Returns the result dict from `_execute_command` plus a `database_updated`
    envelope side-effect on success. Status is rolled forward to
    executed/failed and the execution event_id is stamped on the row.
    """
    exec_input = {
        "command_id": cmd_row["command_id"],
        "command_type": cmd_row["command_type"],
        "node_id": cmd_row["node_id"],
        "edge_id": cmd_row["edge_id"],
        "updates": cmd_row["updates"],
        "reason": cmd_row["reason"],
    }
    result = await _execute_command(exec_input)

    if result.get("success"):
        envelope_payload = {
            "command_id": cmd_row["command_id"],
            "agent_id": cmd_row.get("agent_id"),
            "command_type": cmd_row["command_type"],
            "changes": result.get("changes", []),
        }
        envelope = collab._emit_event("command_executed", envelope_payload)
        collab.update_command_status(
            cmd_row["command_id"],
            "executed",
            json_lib.dumps(result),
            execution_event_id=envelope["event_id"],
        )
        # database_updated envelope so existing UI consumers refresh.
        db_env = collab._emit_event(
            "database_updated",
            {
                "changes": result.get("changes", []),
                "reload_required": True,
            },
        )
        # Stage 9: legacy bare-dict frames retired; only envelopes ship.
        await collab.broadcast_message(envelope)
        await collab.broadcast_message(db_env)
    else:
        collab.update_command_status(
            cmd_row["command_id"],
            "failed",
            json_lib.dumps(result),
        )
    return result


@app.post("/api/commands/{command_id}/approve")
async def approve_command(command_id: int, decision: CommandDecisionRequest):
    """User approves a pending proposal — the mutation runs now.

    Currently unauth (the local frontend is the only caller); Stage 8 of
    a future security pass can add a per-user token if needed. The
    reviewer field is stamped 'user' to make that future swap clean.
    """
    cmd_row = collab.get_pending_command(command_id)
    if cmd_row is None:
        raise HTTPException(status_code=404, detail="command not found")
    if cmd_row["status"] != "pending":
        raise HTTPException(
            status_code=409,
            detail=f"command is {cmd_row['status']}, cannot approve",
        )

    collab.mark_command_reviewed(
        command_id,
        reviewer="user",
        decision="approved",
        decision_note=decision.note,
    )
    collab.write_audit(
        agent_id=cmd_row.get("agent_id"),
        action="command_approved",
        target=_command_target(
            cmd_row["command_type"], cmd_row.get("node_id"), cmd_row.get("edge_id")
        ),
        request_payload={"note": decision.note},
        result="approved",
        result_detail=f"command_id={command_id}",
    )

    # Stage 10b: ui_directive rows are dispatched as envelopes, not run
    # through _execute_command (which only handles graph mutations).
    if cmd_row.get("kind") == "ui_directive":
        params = cmd_row.get("updates") or {}
        directive_type = cmd_row["command_type"]
        active_profile = sag_profiles.get_active_profile()
        envelope = collab._emit_event(
            "ui_directive",
            {
                "directive_type": directive_type,
                "params": params,
                "agent_id": cmd_row.get("agent_id"),
                "tier": _directive_tier(directive_type) or "view_shift",
                "policy": "approve",  # ran via the approval path
                "approved_command_id": command_id,
            },
            active_profile=active_profile,
        )
        await collab.broadcast_message(envelope)
        collab.update_command_status(
            command_id, "executed", json_lib.dumps({"approved": True}),
            execution_event_id=envelope["event_id"],
        )
        collab.write_audit(
            agent_id=cmd_row.get("agent_id"),
            action="ui_directive",
            target=f"{directive_type}:{params.get('node_id') or params.get('tab') or '(no-target)'}",
            request_payload=params,
            result="dispatched",
            result_detail=f"after_approval command_id={command_id}",
        )
        return {
            "command_id": command_id,
            "kind": "ui_directive",
            "status": "executed",
            "directive_type": directive_type,
        }

    result = await _run_approved_command(cmd_row)

    collab.write_audit(
        agent_id=cmd_row.get("agent_id"),
        action="command_executed" if result.get("success") else "command_failed",
        target=_command_target(
            cmd_row["command_type"], cmd_row.get("node_id"), cmd_row.get("edge_id")
        ),
        request_payload=None,
        result="executed" if result.get("success") else "failed",
        result_detail=result.get("message") or result.get("error"),
    )

    return {
        "command_id": command_id,
        "status": "executed" if result.get("success") else "failed",
        "result": result,
    }


@app.post("/api/commands/{command_id}/reject")
async def reject_command(command_id: int, decision: CommandDecisionRequest):
    """User rejects a pending proposal — no mutation runs."""
    cmd_row = collab.get_pending_command(command_id)
    if cmd_row is None:
        raise HTTPException(status_code=404, detail="command not found")
    if cmd_row["status"] != "pending":
        raise HTTPException(
            status_code=409,
            detail=f"command is {cmd_row['status']}, cannot reject",
        )

    collab.mark_command_reviewed(
        command_id,
        reviewer="user",
        decision="rejected",
        decision_note=decision.note,
    )

    envelope = collab._emit_event(
        "command_rejected",
        {
            "command_id": command_id,
            "agent_id": cmd_row.get("agent_id"),
            "command_type": cmd_row["command_type"],
            "note": decision.note,
        },
    )
    # Stage 9: legacy bare-dict frame retired.
    await collab.broadcast_message(envelope)

    collab.write_audit(
        agent_id=cmd_row.get("agent_id"),
        action="command_rejected",
        target=_command_target(
            cmd_row["command_type"], cmd_row.get("node_id"), cmd_row.get("edge_id")
        ),
        request_payload={"note": decision.note},
        result="rejected",
        result_detail=f"command_id={command_id}",
    )

    return {"command_id": command_id, "status": "rejected"}


@app.get("/api/snapshot")
async def get_snapshot(
    audit_limit: int = 25,
    events_limit: int = 50,
    agent_id: str = Depends(verify_agent_key),
):
    """Stage 10b: one-shot supervisor read.

    Returns enough state for a periodic-tick LLM (or human) to know what
    has happened recently without making 5 separate REST calls. This is
    the load-bearing surface for the 'cheap dumb workers + smart
    supervisor' pattern from the intelligence-neutral deepdive thesis.

    Payload:
      * context        — current SAG context row (active_node, profile, ...)
      * pending_commands — commands awaiting user approval
      * recent_events  — newest envelope tail (since the supervisor's
                         last seen sequence, capped by events_limit)
      * recent_audit   — last N audit rows (newest first)
      * agents         — registered agent roster (no key hashes)
      * directive_state — pause + bucket
      * profiles       — available + active
      * tier_policy    — defaults overlaid with active overrides
      * graph_view     — slim topology summary (counts + top-degree nodes)
                         so the supervisor can reason about graph shape
                         without a separate /api/graph/view call
    """
    return {
        "context": collab.get_current_context(),
        "pending_commands": collab.get_pending_commands(),
        "recent_events": collab.get_events_since(0, limit=events_limit)[-events_limit:],
        "recent_audit": collab.get_audit_log(limit=audit_limit),
        "agents": collab.list_agents(),
        "directive_state": collab.get_directive_rate_state(),
        "profiles": {
            "active": sag_profiles.get_active_profile(),
            "available": sag_profiles.list_profiles(),
        },
        "tier_policy": {
            "defaults": dict(_UI_DIRECTIVE_TIER_DEFAULTS),
            "active_overrides": dict(_UI_DIRECTIVE_TIER_OVERRIDES),
            "effective": {
                t: _directive_policy(t) for t in _UI_DIRECTIVE_TIER_DEFAULTS
            },
        },
        "graph_view": _graph_view_summary(),
    }


@app.get("/api/audit")
async def get_audit_log(
    agent_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = 100,
    _admin: None = Depends(verify_admin_key),
):
    """Admin-only audit log. Gated by SAG_ADMIN_KEY env var via X-Admin-Key."""
    return {
        "entries": collab.get_audit_log(
            agent_id=agent_id, action=action, limit=limit
        )
    }


@app.post("/api/audit/archive")
async def archive_audit_events(
    days: int = 30,
    _admin: None = Depends(verify_admin_key),
):
    """Commit 14: prune events.kind='audit' rows older than `days` days.

    Audit rows accumulate forever otherwise — on a busy SAG deployment
    that's tens of thousands of rows per week. Operators who need
    long-term retention should `pg_dump events WHERE kind='audit'`
    before invoking this endpoint; we just shrink the live table.

    Admin-gated. Returns the row count deleted. SQLite path falls back
    to a no-op (legacy single-file deploys handle pruning differently).
    """
    if repo.backend_mode() == "sqlite":
        return {
            "status": "skipped",
            "reason": "sqlite backend — events table is Postgres-only",
            "deleted": 0,
        }
    try:
        from sqlalchemy import text
        from db_postgres import get_engine
        with get_engine().begin() as conn:
            result = conn.execute(
                text(
                    "DELETE FROM events "
                    "WHERE kind = 'audit' "
                    "  AND timestamp < (now() - make_interval(days => :d)) "
                    "RETURNING id"
                ),
                {"d": days},
            )
            deleted = len(result.fetchall())
        return {"status": "ok", "deleted": deleted, "older_than_days": days}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ==================== Stage 10a: UI DIRECTIVES ====================
#
# The directive surface — agent issues "drive my view" commands.
# Tier policy: read-only/selection/soft-structural auto-dispatch under
# the active profile's allowlist; view-shift blocked by default until
# the Stage 10b config panel flips it to auto or approve. Tier policy
# is intentionally in-code here (not YAML) so it can't be loosened by
# editing config — Stage 10b widens the override surface via DB-backed
# runtime config, not file edits.

_UI_DIRECTIVE_TIERS: Dict[str, str] = {
    # Tier 1 — read-only navigation (canvas + page)
    "scroll_to_node":        "read_only_nav",
    "fit_view":              "read_only_nav",
    "center_on_selection":   "read_only_nav",
    "scroll_page":           "read_only_nav",  # Stage 10a+ page scroll
    # Tier 2 — selection manipulation
    "select_nodes":          "selection",
    "add_to_selection":      "selection",
    "clear_selection":       "selection",
    # Tier 3 — soft structural (open/close panels)
    "open_panel":            "soft_structural",
    "close_panel":           "soft_structural",
    "open_command_sheet":    "soft_structural",
    "close_command_sheet":   "soft_structural",
    "open_review_dock":      "soft_structural",
    # Tier 4 — view-shift (changes the page/view-mode the user is on)
    "switch_task_tab":       "view_shift",
    "switch_view_mode":      "view_shift",
}

# Default tier behaviour in 10a. Stage 10b loads overrides from DB and
# overlays them on top of this map. Values: "auto" | "approve" | "block".
_UI_DIRECTIVE_TIER_DEFAULTS: Dict[str, str] = {
    "read_only_nav":   "auto",
    "selection":       "auto",
    "soft_structural": "auto",
    "view_shift":      "block",  # 10b unlocks
}

# Stage 10a+ (proto-10b): runtime in-process overrides. Stage 10b will
# persist this in sag_runtime_config + expose a config-panel UI; for
# Checkpoint C / AI-less dogfood we just need the override surface so
# Tier 4 can be flipped to auto without restarting.
_UI_DIRECTIVE_TIER_OVERRIDES: Dict[str, str] = {}


def _directive_tier(directive_type: str) -> Optional[str]:
    return _UI_DIRECTIVE_TIERS.get(directive_type)


def _directive_policy(tier: str) -> str:
    """Resolve the effective auto|approve|block policy for a tier.

    Override map (in-memory) wins over the hardcoded defaults. Stage 10b
    will persist overrides to a sag_runtime_config table.
    """
    if tier in _UI_DIRECTIVE_TIER_OVERRIDES:
        return _UI_DIRECTIVE_TIER_OVERRIDES[tier]
    return _UI_DIRECTIVE_TIER_DEFAULTS.get(tier, "block")


class TierPolicyRequest(BaseModel):
    tier: str
    policy: str  # "auto" | "approve" | "block"


def _load_persistent_tier_overrides() -> None:
    """Stage 10b: load tier overrides from sag_runtime_config on startup.

    Keys shaped `tier_policy:<tier>` with value `auto`|`approve`|`block`.
    Unknown tiers or invalid policies are skipped (defensive — schema
    drift between commits shouldn't crash the backend).
    """
    cfg = collab.runtime_config_all()
    for key, value in cfg.items():
        if not key.startswith("tier_policy:"):
            continue
        tier = key.split(":", 1)[1]
        if tier in _UI_DIRECTIVE_TIER_DEFAULTS and value in ("auto", "approve", "block"):
            _UI_DIRECTIVE_TIER_OVERRIDES[tier] = value


def _load_persistent_bucket_config() -> None:
    """Stage 10b: load rate-limit knobs from sag_runtime_config on startup."""
    size_s = collab.runtime_config_get("directive_bucket_size")
    refill_s = collab.runtime_config_get("directive_refill_per_sec")
    try:
        size = float(size_s) if size_s is not None else None
        refill = float(refill_s) if refill_s is not None else None
        if size is not None or refill is not None:
            collab.configure_directive_bucket(
                bucket_size=size, refill_per_sec=refill
            )
    except (TypeError, ValueError):
        # Skip invalid persisted values rather than crashing startup.
        pass


@app.post("/api/agent/ui/tier-policy")
async def set_tier_policy(
    request: TierPolicyRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Stage 10b: override the tier auto|approve|block policy, persistently.

    Writes to sag_runtime_config so the override survives backend restarts.
    Empty `policy` deletes the override (restores tier default).
    """
    if request.tier not in _UI_DIRECTIVE_TIER_DEFAULTS:
        raise HTTPException(
            status_code=400,
            detail=f"unknown tier {request.tier!r}",
        )
    if request.policy not in ("auto", "approve", "block"):
        raise HTTPException(
            status_code=400,
            detail=f"policy must be auto|approve|block, got {request.policy!r}",
        )
    _UI_DIRECTIVE_TIER_OVERRIDES[request.tier] = request.policy
    collab.runtime_config_set(
        f"tier_policy:{request.tier}", request.policy, updated_by=agent_id
    )
    collab.write_audit(
        agent_id=agent_id,
        action="tier_policy",
        target=request.tier,
        request_payload={"tier": request.tier, "policy": request.policy},
        result="updated",
        result_detail=f"override map size={len(_UI_DIRECTIVE_TIER_OVERRIDES)}",
    )
    return {
        "tier": request.tier,
        "policy": request.policy,
        "active_overrides": dict(_UI_DIRECTIVE_TIER_OVERRIDES),
        "defaults": dict(_UI_DIRECTIVE_TIER_DEFAULTS),
    }


class BucketConfigRequest(BaseModel):
    bucket_size: Optional[float] = None
    refill_per_sec: Optional[float] = None


@app.post("/api/agent/ui/rate-config")
async def set_rate_config(
    request: BucketConfigRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Stage 10b: tune the token bucket. Either knob can be set
    independently. Persisted via sag_runtime_config so it survives restart."""
    if request.bucket_size is None and request.refill_per_sec is None:
        raise HTTPException(400, detail="provide bucket_size and/or refill_per_sec")
    collab.configure_directive_bucket(
        bucket_size=request.bucket_size,
        refill_per_sec=request.refill_per_sec,
    )
    if request.bucket_size is not None:
        collab.runtime_config_set(
            "directive_bucket_size", str(request.bucket_size), updated_by=agent_id
        )
    if request.refill_per_sec is not None:
        collab.runtime_config_set(
            "directive_refill_per_sec", str(request.refill_per_sec), updated_by=agent_id
        )
    collab.write_audit(
        agent_id=agent_id, action="rate_config", target=None,
        request_payload=request.model_dump(exclude_none=True),
        result="updated", result_detail=None,
    )
    return collab.get_directive_rate_state()


@app.get("/api/agent/ui/state")
async def directive_state():
    """Public read of pause + rate-bucket state. Used by the header
    pause button + the Stage 10b config panel."""
    return collab.get_directive_rate_state()


@app.post("/api/agent/ui/pause")
async def set_directive_pause(request: DirectivePauseRequest):
    """Toggle the directive pause. Unauth: this is the user clicking the
    pause button in their own UI, no key required (the only caller is the
    local frontend). Emits an envelope so subscribers can react."""
    collab.set_directives_paused(request.paused)
    envelope = collab._emit_event(
        "directive_pause_changed",
        {"paused": request.paused},
    )
    await collab.broadcast_message(envelope)
    collab.write_audit(
        agent_id=None,
        action="directive_pause",
        target=None,
        request_payload={"paused": request.paused},
        result="paused" if request.paused else "resumed",
        result_detail=None,
    )
    return collab.get_directive_rate_state()


@app.post("/api/agent/ui")
async def dispatch_ui_directive(
    request: UIDirectiveRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Stage 10a: agent issues a UI directive.

    Order of checks (cheapest first, fail-fast on each):
      1. Pause state — paused → 503, audit `paused`.
      2. Unknown directive_type → 400 + audit `unknown`.
      3. Profile allowlist (sag_profiles.is_directive_allowed) → 403 + audit `denied`.
      4. Tier policy (auto|approve|block):
           block   → 403 + audit `blocked_by_tier`
           approve → 501 in 10a + audit `approve_required` (10b adds the queue)
           auto    → continue
      5. Rate limit (token bucket) → 429 + audit `throttled`.
      6. Emit `ui_directive` envelope, audit `dispatched`, return 200.
    """
    target = f"{request.directive_type}:{(request.params or {}).get('node_id') or (request.params or {}).get('panel') or (request.params or {}).get('tab') or '(no-target)'}"
    payload = {
        "directive_type": request.directive_type,
        "params": request.params or {},
        "agent_id": agent_id,
    }

    if collab.directives_paused():
        collab.write_audit(
            agent_id=agent_id, action="ui_directive", target=target,
            request_payload=payload, result="paused",
            result_detail="directives paused by user",
        )
        raise HTTPException(status_code=503, detail="directives paused")

    tier = _directive_tier(request.directive_type)
    if tier is None:
        collab.write_audit(
            agent_id=agent_id, action="ui_directive", target=target,
            request_payload=payload, result="unknown",
            result_detail=f"unknown directive_type {request.directive_type!r}",
        )
        raise HTTPException(
            status_code=400,
            detail=f"unknown directive_type {request.directive_type!r}",
        )

    active_profile = sag_profiles.get_active_profile()
    if not sag_profiles.is_directive_allowed(active_profile, request.directive_type):
        collab.write_audit(
            agent_id=agent_id, action="ui_directive", target=target,
            request_payload=payload, result="denied",
            result_detail=f"profile {active_profile} does not allow directive",
        )
        raise HTTPException(
            status_code=403,
            detail=(
                f"directive {request.directive_type!r} not in profile "
                f"{active_profile!r}'s allowlist"
            ),
        )

    policy = _directive_policy(tier)
    if policy == "block":
        collab.write_audit(
            agent_id=agent_id, action="ui_directive", target=target,
            request_payload=payload, result="blocked_by_tier",
            result_detail=f"tier={tier}",
        )
        raise HTTPException(
            status_code=403,
            detail=f"tier {tier!r} currently blocked (configure via Stage 10b)",
        )
    if policy == "approve":
        # Stage 10b: land in the review dock as a pending row alongside
        # command proposals. Frontend renders directive proposals with a
        # distinct verb but the approve/reject buttons reuse the existing
        # /api/commands/{id}/approve|reject endpoints.
        proposal_env = collab._emit_event(
            "ui_directive_proposed",
            payload,
            active_profile=active_profile,
        )
        record = collab.add_directive_proposal(
            directive_type=request.directive_type,
            params=request.params,
            agent_id=agent_id,
            active_profile=active_profile,
            proposal_event_id=proposal_env["event_id"],
        )
        await collab.broadcast_message({
            **proposal_env,
            "payload": {**payload, "command_id": record["command_id"]},
        })
        collab.write_audit(
            agent_id=agent_id, action="ui_directive", target=target,
            request_payload=payload, result="approve_required",
            result_detail=f"command_id={record['command_id']} tier={tier}",
        )
        return {
            "success": True,
            "status": "pending",
            "command_id": record["command_id"],
            "kind": "ui_directive",
            "directive_type": request.directive_type,
            "tier": tier,
            "policy": policy,
            "proposal_event_id": proposal_env["event_id"],
        }

    # policy == "auto" — token bucket + dispatch
    if not collab.consume_directive_token():
        collab.write_audit(
            agent_id=agent_id, action="ui_directive", target=target,
            request_payload=payload, result="throttled",
            result_detail="token bucket exhausted",
        )
        raise HTTPException(status_code=429, detail="rate limit exceeded")

    envelope = collab._emit_event(
        "ui_directive",
        {**payload, "tier": tier, "policy": policy},
        active_profile=active_profile,
    )
    await collab.broadcast_message(envelope)

    collab.write_audit(
        agent_id=agent_id, action="ui_directive", target=target,
        request_payload=payload, result="dispatched",
        result_detail=f"tier={tier} event_id={envelope['event_id']}",
    )
    return {
        "success": True,
        "directive_type": request.directive_type,
        "tier": tier,
        "policy": policy,
        "event_id": envelope["event_id"],
    }


async def _execute_command(command: Dict[str, Any]) -> Dict[str, Any]:
    """Execute a single command"""
    cmd_type = command["command_type"]

    try:
        if cmd_type == "update_node":
            node_id = command["node_id"]
            updates = command["updates"]
            db.update_node(node_id, updates)
            return {
                "success": True,
                "message": f"Updated node: {node_id}",
                "changes": [f"node:{node_id}"]
            }

        elif cmd_type == "update_edge":
            edge_id = command["edge_id"]
            updates = command["updates"]
            db.update_edge(edge_id, updates)
            return {
                "success": True,
                "message": f"Updated edge: {edge_id}",
                "changes": [f"edge:{edge_id}"]
            }

        elif cmd_type == "create_node":
            updates = command["updates"]
            node_id = db.create_node(updates)
            return {
                "success": True,
                "message": f"Created node: {node_id}",
                "changes": [f"node:{node_id}"]
            }

        elif cmd_type == "create_edge":
            updates = command["updates"]
            edge_id = db.create_edge(updates)
            return {
                "success": True,
                "message": f"Created edge: {edge_id}",
                "changes": [f"edge:{edge_id}"]
            }

        elif cmd_type == "delete_node":
            node_id = command["node_id"]
            db.delete_node(node_id)
            return {
                "success": True,
                "message": f"Deleted node: {node_id}",
                "changes": [f"node:{node_id}"]
            }

        elif cmd_type == "delete_edge":
            edge_id = command["edge_id"]
            db.delete_edge(edge_id)
            return {
                "success": True,
                "message": f"Deleted edge: {edge_id}",
                "changes": [f"edge:{edge_id}"]
            }

        else:
            return {
                "success": False,
                "error": f"Unknown command type: {cmd_type}"
            }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ==================== META-KILLER-FEATURE: COLLABORATIVE EDGE CREATION ====================

@app.post("/api/edges/suggest")
async def suggest_edges(request: EdgeSuggestionRequest):
    """
    AI-powered edge suggestions for selected nodes.
    The dual-core collaborative OS in action: Human selects nodes, AI suggests relationships.
    """
    try:
        # Validate request
        if len(request.node_ids) < 2:
            raise HTTPException(
                status_code=400,
                detail="At least 2 nodes required for edge suggestions"
            )

        # Fetch node details
        nodes = []
        for node_id in request.node_ids:
            node = db.get_node_by_id(node_id)
            if not node:
                raise HTTPException(
                    status_code=404,
                    detail=f"Node {node_id} not found"
                )
            nodes.append(node)

        # Get existing relationships between these nodes
        existing_edges = []
        for node in nodes:
            rels = db.get_node_relationships(node['id'])
            # Filter to only relationships between selected nodes
            for rel in rels.get('outgoing', []) + rels.get('incoming', []):
                # Handle both 'from_node' and 'from' field names
                from_id = rel.get('from_node') or rel.get('from') or rel.get('source')
                to_id = rel.get('to_node') or rel.get('to') or rel.get('target')

                if from_id in request.node_ids and to_id in request.node_ids:
                    existing_edges.append(rel)

        # Build context for AI
        context = _build_edge_suggestion_context(
            nodes=nodes,
            existing_edges=existing_edges,
            user_question=request.user_question
        )

        # Get AI suggestions
        suggestions = await _get_ai_edge_suggestions(
            nodes=nodes,
            context=context,
            provider=request.ai_provider,
            max_suggestions=request.max_suggestions
        )

        return {
            "success": True,
            "node_count": len(nodes),
            "existing_edges": len(existing_edges),
            "suggestions": suggestions,
            "context": {
                "nodes": [{"id": n['id'], "name": n['name'], "type": n['type']} for n in nodes],
                "user_question": request.user_question
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Edge suggestion failed: {str(e)}")


@app.post("/api/edges/analyze")
async def analyze_relationships(request: EdgeAnalysisRequest):
    """
    Comprehensive AI analysis of relationships between selected nodes.
    Returns natural language insights + structured suggestions.
    """
    try:
        # Validate request
        if len(request.node_ids) < 1:
            raise HTTPException(
                status_code=400,
                detail="At least 1 node required for analysis"
            )

        # Fetch node details
        nodes = []
        for node_id in request.node_ids:
            node = db.get_node_by_id(node_id)
            if not node:
                raise HTTPException(
                    status_code=404,
                    detail=f"Node {node_id} not found"
                )
            nodes.append(node)

        # Get all relationships for these nodes
        all_relationships = {}
        for node in nodes:
            rels = db.get_node_relationships(node['id'])
            all_relationships[node['id']] = rels

        # Build analysis context
        context = _build_analysis_context(
            nodes=nodes,
            relationships=all_relationships,
            analysis_type=request.analysis_type,
            user_context=request.context
        )

        # Get AI analysis
        analysis_result = await _get_ai_analysis(
            context=context,
            analysis_type=request.analysis_type,
            provider="gemini"  # Default to Gemini for now
        )

        return {
            "success": True,
            "analysis": analysis_result["analysis"],
            "conflicts": analysis_result.get("conflicts", []),
            "synergies": analysis_result.get("synergies", []),
            "workflow_suggestion": analysis_result.get("workflow_suggestion", ""),
            "missing_links": analysis_result.get("missing_links", []),
            "suggestions": analysis_result["suggestions"],
            "existing_connections": analysis_result["existing_connections"],
            "insights": analysis_result["insights"],
            "metadata": {
                "node_count": len(nodes),
                "analysis_type": request.analysis_type
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Analysis error: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


# ==================== AI INTEGRATION HELPERS ====================

def _build_edge_suggestion_context(
    nodes: List[Dict[str, Any]],
    existing_edges: List[Dict[str, Any]],
    user_question: Optional[str]
) -> str:
    """Build context string for AI edge suggestion"""
    context_parts = [
        "# Knowledge Graph Context\n",
        "\n## Selected Nodes\n"
    ]

    for node in nodes:
        context_parts.append(f"\n### {node['name']} ({node['type']})\n")
        context_parts.append(f"ID: {node['id']}\n")
        if node.get('description'):
            context_parts.append(f"Description: {node['description']}\n")

    if existing_edges:
        context_parts.append("\n## Existing Relationships\n")
        for edge in existing_edges:
            context_parts.append(
                f"- {edge['from_node']} --[{edge['type']}]--> {edge['to_node']}\n"
            )

    if user_question:
        context_parts.append(f"\n## User Question\n{user_question}\n")

    context_parts.append("\n## Task\n")
    context_parts.append(
        "Suggest meaningful relationships (edges) between these nodes. "
        "Consider their types, descriptions, and existing relationships. "
        "Provide edge_type, description, confidence (0.0-1.0), and reasoning for each suggestion."
    )

    return "".join(context_parts)


def _build_analysis_context(
    nodes: List[Dict[str, Any]],
    relationships: Dict[str, Dict[str, Any]],
    analysis_type: str,
    user_context: Optional[str]
) -> str:
    """Build context string for AI relationship analysis"""
    context_parts = [
        "# Knowledge Graph Analysis Context\n",
        f"\nAnalysis Type: {analysis_type}\n",
        "\n## Nodes Being Analyzed\n"
    ]

    for node in nodes:
        context_parts.append(f"\n### {node['name']} ({node['type']})\n")
        context_parts.append(f"ID: {node['id']}\n")
        if node.get('description'):
            context_parts.append(f"Description: {node['description']}\n")

        # Add relationship summary
        rels = relationships.get(node['id'], {})
        outgoing = rels.get('outgoing', [])
        incoming = rels.get('incoming', [])

        if outgoing or incoming:
            context_parts.append(f"\nRelationships:\n")
            if outgoing:
                context_parts.append(f"  Outgoing: {len(outgoing)}\n")
            if incoming:
                context_parts.append(f"  Incoming: {len(incoming)}\n")

    if user_context:
        context_parts.append(f"\n## User Context\n{user_context}\n")

    context_parts.append("\n## Task\n")
    if analysis_type == "relationships":
        context_parts.append(
            "Analyze the relationships between these nodes. "
            "Identify patterns, missing connections, and potential improvements."
        )
    elif analysis_type == "gaps":
        context_parts.append(
            "Identify missing relationships that should exist between these nodes. "
            "Focus on logical connections that would enhance the knowledge graph."
        )
    elif analysis_type == "patterns":
        context_parts.append(
            "Identify patterns in how these nodes are connected. "
            "Look for clusters, hierarchies, and common relationship types."
        )

    return "".join(context_parts)


async def _get_ai_edge_suggestions(
    nodes: List[Dict[str, Any]],
    context: str,
    provider: str,
    max_suggestions: int
) -> List[Dict[str, Any]]:
    """
    Get edge suggestions from AI provider.
    This is where the dual-core OS magic happens: AI pattern recognition + human judgment.
    """
    # Check if AI is configured
    if not genai or not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        # Fallback to mock suggestions if no API key
        return _get_mock_edge_suggestions(nodes, max_suggestions)

    try:
        if provider == "gemini":
            return await _get_gemini_edge_suggestions(nodes, context, max_suggestions)
        else:
            # Fallback to mock for unsupported providers
            return _get_mock_edge_suggestions(nodes, max_suggestions)
    except Exception as e:
        print(f"AI edge suggestion error: {e}")
        # Fallback to mock on error
        return _get_mock_edge_suggestions(nodes, max_suggestions)


def _get_mock_edge_suggestions(nodes: List[Dict[str, Any]], max_suggestions: int) -> List[Dict[str, Any]]:
    """Fallback mock suggestions when AI is unavailable"""
    mock_suggestions = []

    # Generate suggestions between pairs of nodes
    for i in range(len(nodes)):
        for j in range(i + 1, min(i + 3, len(nodes))):
            from_node = nodes[i]
            to_node = nodes[j]

            # Mock edge type based on node types
            if from_node['type'] == 'pattern' and to_node['type'] == 'workflow':
                edge_type = "enables"
                description = f"{from_node['name']} pattern enables the {to_node['name']}"
                reasoning = "Patterns typically enable workflows by providing reusable methodologies"
            elif from_node['type'] == 'pattern' and to_node['type'] == 'pattern':
                edge_type = "complements"
                description = f"{from_node['name']} complements {to_node['name']}"
                reasoning = "Both patterns work together in the development process"
            else:
                edge_type = "requires"
                description = f"{from_node['name']} requires {to_node['name']}"
                reasoning = "Sequential dependency detected between these concepts"

            mock_suggestions.append({
                "from_node": from_node['id'],
                "to_node": to_node['id'],
                "edge_type": edge_type,
                "description": description,
                "confidence": 0.75 + (i * 0.05),
                "reasoning": reasoning
            })

    return mock_suggestions[:max_suggestions]


async def _get_gemini_edge_suggestions(
    nodes: List[Dict[str, Any]],
    context: str,
    max_suggestions: int
) -> List[Dict[str, Any]]:
    """Get edge suggestions from Gemini AI"""

    # Create the prompt for Gemini
    prompt = f"""{context}

Please analyze these nodes and suggest meaningful relationships (edges) between them.

For each suggestion, provide:
1. from_node: The ID of the source node
2. to_node: The ID of the target node
3. edge_type: A concise relationship type (e.g., "requires", "enables", "implements", "complements", "extends")
4. description: A clear description of the relationship
5. confidence: A number between 0.0 and 1.0 indicating how confident you are in this suggestion
6. reasoning: Your reasoning for suggesting this relationship

Return your response as a JSON array of suggestions. Example format:
[
  {{
    "from_node": "node_id_1",
    "to_node": "node_id_2",
    "edge_type": "enables",
    "description": "Node 1 enables Node 2 by providing foundational patterns",
    "confidence": 0.85,
    "reasoning": "Based on the node types and descriptions, Node 1 provides the methodological foundation that Node 2 builds upon"
  }}
]

Provide up to {max_suggestions} suggestions. Only suggest edges that make logical sense based on the node types, descriptions, and existing relationships.

Available node IDs: {', '.join([n['id'] for n in nodes])}

IMPORTANT: Return ONLY the JSON array, no additional text or formatting.
"""

    # Initialize Gemini model
    model = genai.GenerativeModel('gemini-2.5-flash')

    # Generate suggestions
    response = model.generate_content(prompt)

    # Parse the response
    try:
        # Extract JSON from response
        response_text = response.text.strip()

        # Remove markdown code blocks if present
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        response_text = response_text.strip()

        # Parse JSON
        suggestions = json_lib.loads(response_text)

        # Validate and filter suggestions
        valid_suggestions = []
        node_ids = {n['id'] for n in nodes}

        for suggestion in suggestions:
            # Validate required fields
            if all(k in suggestion for k in ['from_node', 'to_node', 'edge_type', 'description', 'confidence', 'reasoning']):
                # Validate node IDs exist
                if suggestion['from_node'] in node_ids and suggestion['to_node'] in node_ids:
                    # Ensure confidence is between 0 and 1
                    suggestion['confidence'] = max(0.0, min(1.0, float(suggestion['confidence'])))
                    valid_suggestions.append(suggestion)

        return valid_suggestions[:max_suggestions]

    except Exception as e:
        print(f"Error parsing Gemini response: {e}")
        print(f"Response text: {response.text}")
        # Fallback to mock on parse error
        return _get_mock_edge_suggestions(nodes, max_suggestions)


async def _get_ai_analysis(
    context: str,
    analysis_type: str,
    provider: str
) -> Dict[str, Any]:
    """
    Get comprehensive analysis from AI provider.
    Returns natural language insights + structured suggestions.
    """
    # Check if AI is configured
    if not genai or not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        # Fallback to mock analysis if no API key
        return _get_mock_analysis()

    try:
        if provider == "gemini":
            return await _get_gemini_analysis(context, analysis_type)
        else:
            return _get_mock_analysis()
    except Exception as e:
        print(f"AI analysis error: {e}")
        return _get_mock_analysis()


def _get_mock_analysis() -> Dict[str, Any]:
    """Fallback mock analysis when AI is unavailable"""
    return {
        "analysis": "AI analysis is not configured. Please add GEMINI_API_KEY to enable intelligent relationship analysis.",
        "suggestions": [],
        "existing_connections": [],
        "insights": [
            "Configure AI provider to get intelligent insights",
            "Add GEMINI_API_KEY to .env file"
        ]
    }


async def _get_gemini_analysis(
    context: str,
    analysis_type: str
) -> Dict[str, Any]:
    """
    Get enhanced structured analysis from Gemini AI.
    Returns: summary, conflicts, synergies, workflow_suggestion, missing_links, insights
    """

    # Create enhanced prompt for structured analysis
    prompt = f"""{context}

Please provide a comprehensive analysis of these knowledge graph nodes and their relationships.

Structure your response as a JSON object with the following fields:

1. **summary**: A high-level overview (2-3 sentences) of how these nodes relate to each other
2. **conflicts**: Array of potential conflicts or contradictions
   - Each conflict should have: description (string), nodes (array of node names involved)
3. **synergies**: Array of powerful combinations or amplifications
   - Each synergy should have: description (string), nodes (array of node names), strength (0.0-1.0)
4. **workflow_suggestion**: A suggested order or flow for using these nodes together (string)
5. **missing_links**: Array of connections that should exist but don't
   - Each missing link: from_node (name), to_node (name), edge_type (string), reasoning (string)
6. **insights**: Array of key insights (strings) - high-level patterns or observations

Example format:
{{
  "summary": "These nodes form a coherent workflow for...",
  "conflicts": [
    {{
      "description": "Node A and Node B have opposing approaches to...",
      "nodes": ["Node A", "Node B"]
    }}
  ],
  "synergies": [
    {{
      "description": "When combined, Node X amplifies Node Y by...",
      "nodes": ["Node X", "Node Y"],
      "strength": 0.85
    }}
  ],
  "workflow_suggestion": "Start with Node A, then apply Node B, finally integrate Node C...",
  "missing_links": [
    {{
      "from_node": "Node A",
      "to_node": "Node B",
      "edge_type": "enables",
      "reasoning": "Node A provides the foundation that Node B builds upon"
    }}
  ],
  "insights": [
    "Pattern: These nodes follow a hierarchical structure",
    "Opportunity: Combining these could create a powerful workflow"
  ]
}}

IMPORTANT: Return ONLY the JSON object, no additional text or formatting.
"""

    # Initialize Gemini model (use Flash for speed)
    model = genai.GenerativeModel('gemini-2.0-flash-exp')

    # Generate analysis
    response = model.generate_content(prompt)

    # Parse the response
    try:
        # Extract JSON from response
        response_text = response.text.strip()

        # Remove markdown code blocks if present
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        response_text = response_text.strip()

        # Parse JSON
        analysis = json_lib.loads(response_text)

        # Validate structure and provide defaults
        result = {
            "analysis": analysis.get("summary", "Analysis complete."),
            "conflicts": analysis.get("conflicts", []),
            "synergies": analysis.get("synergies", []),
            "workflow_suggestion": analysis.get("workflow_suggestion", ""),
            "missing_links": analysis.get("missing_links", []),
            "suggestions": [],  # Legacy field for compatibility
            "existing_connections": [],  # Will be populated by caller
            "insights": analysis.get("insights", [])
        }

        return result

    except Exception as e:
        print(f"Error parsing Gemini analysis response: {e}")
        print(f"Response text: {response.text}")
        return _get_mock_analysis()


# ==================== POSITION PERSISTENCE ENDPOINTS ====================

@app.post("/api/positions/save")
async def save_node_position(position: NodePosition):
    """Save node position for persistent layout"""
    try:
        conn = db.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO node_positions (node_id, x, y, updated_at)
            VALUES (?, ?, ?, datetime('now'))
        """, (position.node_id, position.x, position.y))

        conn.commit()
        conn.close()

        return {"success": True, "node_id": position.node_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/positions/save-batch")
async def save_node_positions_batch(positions: List[NodePosition]):
    """Save multiple node positions at once"""
    try:
        conn = db.get_connection()
        cursor = conn.cursor()

        for pos in positions:
            cursor.execute("""
                INSERT OR REPLACE INTO node_positions (node_id, x, y, updated_at)
                VALUES (?, ?, ?, datetime('now'))
            """, (pos.node_id, pos.x, pos.y))

        conn.commit()
        conn.close()

        return {"success": True, "count": len(positions)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/positions")
async def get_all_positions():
    """Get all saved node positions"""
    try:
        conn = db.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT node_id, x, y FROM node_positions")
        rows = cursor.fetchall()
        conn.close()

        # Return as array of NodePosition objects to match frontend expectations
        positions = [
            {"node_id": row[0], "x": row[1], "y": row[2]}
            for row in rows
        ]

        return positions
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/positions/clear")
async def clear_all_positions():
    """Clear all saved positions (reset layout)"""
    try:
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM node_positions")
        conn.commit()
        conn.close()

        return {"success": True, "message": "All positions cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== SELECTION SETS ENDPOINTS ====================

@app.post("/api/selections/save")
async def save_selection_set(selection: SelectionSet):
    """Save a named selection set"""
    try:
        import json
        conn = db.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO selection_sets (name, description, node_ids, created_at)
            VALUES (?, ?, ?, datetime('now'))
        """, (selection.name, selection.description, json.dumps(selection.node_ids)))

        selection_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return {"success": True, "selection_id": selection_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/selections")
async def get_selection_sets():
    """Get all saved selection sets"""
    try:
        import json
        conn = db.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name, description, node_ids, created_at
            FROM selection_sets
            ORDER BY created_at DESC
        """)

        rows = cursor.fetchall()
        conn.close()

        selections = []
        for row in rows:
            selections.append({
                "id": row[0],
                "name": row[1],
                "description": row[2],
                "node_ids": json.loads(row[3]),
                "created_at": row[4]
            })

        return {"selections": selections}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/selections/{selection_id}")
async def delete_selection_set(selection_id: int):
    """Delete a selection set"""
    try:
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM selection_sets WHERE id = ?", (selection_id,))
        conn.commit()
        conn.close()

        return {"success": True, "message": f"Selection {selection_id} deleted"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== WORKFLOW CONNECTIONS ENDPOINTS ====================

@app.post("/api/workflows/save")
async def save_workflow_connection(workflow: WorkflowConnection):
    """Save a workflow connection (visual pipeline)"""
    try:
        import json
        conn = db.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO workflow_connections (name, node_ids, connection_type, metadata, created_at)
            VALUES (?, ?, ?, ?, datetime('now'))
        """, (workflow.name, json.dumps(workflow.node_ids), workflow.connection_type,
              json.dumps(workflow.metadata) if workflow.metadata else None))

        workflow_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return {"success": True, "workflow_id": workflow_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/workflows")
async def get_workflow_connections():
    """Get all saved workflow connections"""
    try:
        import json
        conn = db.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name, node_ids, connection_type, metadata, created_at
            FROM workflow_connections
            ORDER BY created_at DESC
        """)

        rows = cursor.fetchall()
        conn.close()

        workflows = []
        for row in rows:
            workflows.append({
                "id": row[0],
                "name": row[1],
                "node_ids": json.loads(row[2]),
                "connection_type": row[3],
                "metadata": json.loads(row[4]) if row[4] else {},
                "created_at": row[5]
            })

        return {"workflows": workflows}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/workflows/{workflow_id}")
async def delete_workflow_connection(workflow_id: int):
    """Delete a workflow connection"""
    try:
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM workflow_connections WHERE id = ?", (workflow_id,))
        conn.commit()
        conn.close()

        return {"success": True, "message": f"Workflow {workflow_id} deleted"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== WEBSOCKET ENDPOINT ====================

@app.websocket("/ws/collaboration")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time collaboration"""
    await websocket.accept()
    collab.register_connection(websocket)

    try:
        # Send initial context
        context = collab.get_current_context()
        await websocket.send_json({
            "type": "context",
            "context": context
        })

        # Listen for messages
        while True:
            data = await websocket.receive_json()

            # Handle different message types
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

            elif data.get("type") == "request_context":
                context = collab.get_current_context()
                await websocket.send_json({
                    "type": "context",
                    "context": context
                })

            elif data.get("type") == "user_message":
                # Handle user message (already handled by REST API)
                pass

    except WebSocketDisconnect:
        collab.unregister_connection(websocket)
        print("WebSocket client disconnected")
    except Exception as e:
        print(f"WebSocket error: {e}")
        collab.unregister_connection(websocket)


# ==================== MCP MOUNT (Commit 14) ====================
#
# FastApiMCP introspects the OpenAPI schema and exposes every route as
# an MCP tool under /mcp. This is the cycle's "ship SAG as an MCP server"
# shortcut — 10 LOC of integration replaces what was a 30-commit project.
#
# Opt-out: set KG_DISABLE_MCP=1 to skip the mount. Useful for tests that
# probe the OpenAPI schema directly and don't want the /mcp routes adding
# noise.
if os.getenv("KG_DISABLE_MCP", "").lower() not in ("1", "true", "yes"):
    try:
        from fastapi_mcp import FastApiMCP
        _mcp = FastApiMCP(app)
        _mcp.mount_http()
    except Exception as exc:  # noqa: BLE001
        # Don't crash startup if fastapi_mcp has a transient init issue —
        # the rest of the API is still load-bearing. Log and continue.
        import logging as _logging
        _logging.getLogger(__name__).warning(
            "FastApiMCP mount failed: %s — /mcp will be unavailable", exc,
        )


# ==================== HUB / SAG ENDPOINTS ====================
# Backing the modules/Hub/HUB-BUILD-PROMPT.md contract.
# Spec: modules/SAG/SAG-EVENT-PROTOCOL.md (sag-event-protocol/1.0).
# Wire summary: backend/HUB-WIRING.md.


class SAGOperationRequest(BaseModel):
    target: Dict[str, Any]
    input: str
    payload: Dict[str, Any] = {}
    session_id: str
    intent_user: Optional[Dict[str, Any]] = None
    intent_ai: Optional[Dict[str, Any]] = None
    trace_id: Optional[str] = None
    from_studio: Optional[str] = None  # used in sag.signal_routed on dispatch path


class SAGDeicticQueryRequest(BaseModel):
    query: Dict[str, Any]
    session_id: str


class SAGCatalogKindEntry(BaseModel):
    kind: str
    schema_version: str = "1.0"
    payload_schema: Dict[str, Any]
    intent_user_schema: Optional[Dict[str, Any]] = None
    intent_ai_schema: Optional[Dict[str, Any]] = None


class SAGCatalogRegisterRequest(BaseModel):
    studio_id: str
    kinds: List[SAGCatalogKindEntry]


class SAGRegisterStudioRequest(BaseModel):
    studio_id: str
    namespace: str
    display_name: Optional[str] = None
    manifest_path: Optional[str] = None


# ─── Atlas (v2) ─────────────────────────────────────────────────────────
# Awareness backend + context-tracks surface per
# docs/plans/triple-module-plan-completion-2026-06-13.md §2.1.


class AtlasStudioStateRequest(BaseModel):
    studio_id: str
    session_id: str
    state_data: Dict[str, Any] = {}


class AtlasErrorRequest(BaseModel):
    error_type: str
    message: str
    studio_id: str = ""
    session_id: str = ""
    stack_trace: str = ""
    # 2026-06-16 comprehensive-error-logging cycle. severity classifies
    # React warnings vs real bugs; recent_event_sequences gives each error
    # a breadcrumb trail of the SAG events that preceded it in this session.
    severity: str = "error"
    recent_event_sequences: list[int] = []


class AtlasContextCreateRequest(BaseModel):
    name: str
    session_id: str
    metadata: Optional[Dict[str, Any]] = None


class AtlasContextMessageRequest(BaseModel):
    role: str  # 'user' | 'assistant' | 'system'
    content: str
    model_id: str = ""
    metadata: Optional[Dict[str, Any]] = None


class AtlasContextExportRequest(BaseModel):
    format: str = "claude_jsonl"


@app.get("/api/studios")
async def hub_list_studios(agent_id: str = Depends(verify_agent_key)):
    """List studios discovered under modules/*/ (Hub build prompt §5.2).

    Returns one entry per directory, with manifest_status reflecting whether
    a parseable NOF/concept file was found. Registered studios include their
    SAG namespace and registration timestamp.
    """
    try:
        return {"studios": sag.list_studios(DATABASE_PATH)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"list_studios failed: {e}")


@app.get("/api/studios/{studio_id}/manifest")
async def hub_get_studio_manifest(
    studio_id: str,
    agent_id: str = Depends(verify_agent_key),
):
    """Return the parsed manifest for a single studio (Hub build prompt §5.2)."""
    manifest = sag.get_manifest(studio_id)
    if manifest is None:
        raise HTTPException(status_code=404, detail=f"studio {studio_id!r} not found")
    return manifest


@app.post("/api/sag/operation")
async def hub_sag_operation(
    body: SAGOperationRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Operation call per SAG spec §5.

    Target shapes:
      - {"system": "sag", "kind": "<reserved>"} — emit a meta.*/sag.* event directly.
      - {"node_id": "<id>", "studio": "<studio_id>"} — call into a studio input.
      - {"deictic": {<query>}, "studio": "<studio_id>"} — deictic-resolved target.

    For v1, the studio-dispatch path records the call as a fact but does not
    yet dispatch to a studio handler (no studios are registered with handlers
    in this release). The meta.* path is fully functional.
    """
    try:
        event = sag.operation_call(
            DATABASE_PATH,
            target=body.target,
            input_name=body.input,
            payload=body.payload,
            session_id=body.session_id,
            caller_id=agent_id,
            intent_user=body.intent_user,
            intent_ai=body.intent_ai,
            trace_id=body.trace_id,
            from_studio=body.from_studio,
        )
        return {"event": event}
    except sag.CallRejected as rejected:
        # Rejection event was already recorded by sag.operation_call.
        raise HTTPException(status_code=400, detail=str(rejected))
    except ValueError as bad:
        raise HTTPException(status_code=400, detail=str(bad))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"operation_call failed: {e}")


@app.post("/api/sag/deictic-query")
async def hub_sag_deictic(
    body: SAGDeicticQueryRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Deictic query per SAG spec §7.

    Accepts either a structured query or a named-shortcut form like
    {"shortcut": "last_touch"}. Returns the matching events (possibly empty).
    """
    try:
        events = sag.resolve_deictic(
            DATABASE_PATH,
            body.query,
            session_id=body.session_id,
        )
        return {"events": events}
    except ValueError as bad:
        raise HTTPException(status_code=400, detail=str(bad))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"deictic_query failed: {e}")


@app.get("/api/sag/catalog")
async def hub_sag_catalog(agent_id: str = Depends(verify_agent_key)):
    """Return the full SAG event-kind catalog (§3.3) for Hub Browser pane."""
    try:
        return {"catalog": sag.list_catalog(DATABASE_PATH)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"list_catalog failed: {e}")


@app.post("/api/sag/catalog/register")
async def hub_sag_catalog_register(
    body: SAGCatalogRegisterRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Register one or more event kinds into the SAG catalog (§3.3).

    Body shape:
      {
        "studio_id": "skill_catalog",
        "kinds": [
          {
            "kind": "skill_catalog.skills_selected",
            "schema_version": "1.0",
            "payload_schema": {...},
            "intent_user_schema": null,
            "intent_ai_schema": null
          },
          ...
        ]
      }

    Each kind's namespace MUST equal `studio_id`. Reserved namespaces
    (sag.*, meta.*) are rejected — only SAG itself owns those.

    Idempotent on (kind, schema_version) — pre-existing entries are reported
    in `skipped`, new inserts in `registered`. Reports per-kind errors in
    `errors` (does not raise unless the request body is malformed).
    """
    registered: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    for entry in body.kinds:
        try:
            result = sag.register_kind(
                DATABASE_PATH,
                kind=entry.kind,
                schema_version=entry.schema_version,
                payload_schema=entry.payload_schema,
                owner_studio=body.studio_id,
                intent_user_schema=entry.intent_user_schema,
                intent_ai_schema=entry.intent_ai_schema,
            )
            (registered if result["created"] else skipped).append(result)
        except ValueError as bad:
            errors.append({"kind": entry.kind, "error": str(bad)})
        except Exception as e:  # noqa: BLE001
            errors.append({"kind": entry.kind, "error": f"register_kind failed: {e}"})

    return {
        "studio_id": body.studio_id,
        "registered": registered,
        "skipped": skipped,
        "errors": errors,
    }


@app.post("/api/atlas/studio_state")
async def atlas_upsert_studio_state(
    body: AtlasStudioStateRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Push a studio state snapshot.

    Studios push their canvas / UI state here so /api/atlas/snapshot can
    answer "what's the system state right now?" without replaying events.
    Mirrors the awareness.py state-snapshot pattern documented in
    triple-module-plan-completion-2026-06-13.md §2.1.A.

    Requires studio_id to be registered in sag_studios (400 otherwise).
    """
    try:
        result = sag.upsert_studio_state(
            DATABASE_PATH,
            studio_id=body.studio_id,
            session_id=body.session_id,
            state_data=body.state_data,
        )
        return result
    except ValueError as bad:
        raise HTTPException(status_code=400, detail=str(bad))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"upsert_studio_state failed: {e}")


@app.post("/api/atlas/contexts")
async def atlas_create_context(
    body: AtlasContextCreateRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Create a new context-track. Per completion doc §2.1.B."""
    try:
        return sag.create_context(
            DATABASE_PATH,
            name=body.name,
            session_id=body.session_id,
            metadata=body.metadata,
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"create_context failed: {e}")


@app.get("/api/atlas/contexts")
async def atlas_list_contexts(
    session_id: str,
    agent_id: str = Depends(verify_agent_key),
):
    """List context-tracks for a session, newest-updated first."""
    try:
        return {"contexts": sag.list_contexts(DATABASE_PATH, session_id=session_id)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"list_contexts failed: {e}")


@app.post("/api/atlas/contexts/{context_id}/messages")
async def atlas_append_message(
    context_id: str,
    body: AtlasContextMessageRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Append a message to a context-track. 404 if context_id is unknown."""
    try:
        return sag.append_message(
            DATABASE_PATH,
            context_id=context_id,
            role=body.role,
            content=body.content,
            model_id=body.model_id,
            metadata=body.metadata,
        )
    except ValueError as missing:
        raise HTTPException(status_code=404, detail=str(missing))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"append_message failed: {e}")


@app.get("/api/atlas/contexts/{context_id}/messages")
async def atlas_read_messages(
    context_id: str,
    limit: Optional[int] = None,
    agent_id: str = Depends(verify_agent_key),
):
    """Read messages from a context-track in timestamp ASC order."""
    try:
        return {
            "context_id": context_id,
            "messages": sag.read_messages(
                DATABASE_PATH, context_id=context_id, limit=limit
            ),
        }
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"read_messages failed: {e}")


@app.post("/api/atlas/contexts/{context_id}/export")
async def atlas_export_context(
    context_id: str,
    body: AtlasContextExportRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Export a context-track as a Claude-shaped .jsonl string.

    Per completion doc §2.1.B + AC-S0-18. Returned as a plain-text
    response so the client can pipe it directly into Claude Code (or
    save to disk for `claude --resume <path>`-style consumption).

    Stage 0 emits the minimal canonical shape (see sag.export_context_as_claude_jsonl
    docstring); Stage 5's claude-bridge studio is the slot for full
    parentUuid-chained transcript shape if Checkpoint A/B surfaces want.
    """
    if body.format != "claude_jsonl":
        raise HTTPException(
            status_code=400,
            detail=f"format {body.format!r} not supported (only 'claude_jsonl')",
        )
    try:
        jsonl = sag.export_context_as_claude_jsonl(
            DATABASE_PATH, context_id=context_id
        )
        return Response(content=jsonl, media_type="application/x-ndjson")
    except ValueError as missing:
        raise HTTPException(status_code=404, detail=str(missing))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"export_context failed: {e}")


@app.delete("/api/atlas/contexts/{context_id}")
async def atlas_delete_context(
    context_id: str,
    agent_id: str = Depends(verify_agent_key),
):
    """Delete a context-track and all its messages (FK CASCADE).

    404 if context_id is unknown. Returns the count of messages dropped.
    """
    try:
        return sag.delete_context(DATABASE_PATH, context_id=context_id)
    except ValueError as missing:
        raise HTTPException(status_code=404, detail=str(missing))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"delete_context failed: {e}")


@app.get("/api/atlas/snapshot")
async def atlas_get_snapshot(
    session_id: str,
    limit_events: int = 30,
    limit_errors: int = 10,
    agent_id: str = Depends(verify_agent_key),
):
    """Return Atlas's self-knowledge snapshot for one session.

    Shape: { timestamp, session_id, studios: {<id>: {state_data, updated_at}},
    recent_events: [...], unresolved_errors: [...], stats }. Cached per-process
    with a 1-second TTL (R12 mitigation). See completion doc §2.1.A and
    AC-S0-14.
    """
    try:
        return sag.get_atlas_snapshot(
            DATABASE_PATH,
            session_id=session_id,
            limit_events=limit_events,
            limit_errors=limit_errors,
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"get_atlas_snapshot failed: {e}")


@app.post("/api/atlas/errors")
async def atlas_record_error(
    body: AtlasErrorRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Record an error with dedup on (error_type, message, studio_id).

    Same error_type + message + studio_id (when unresolved) increments
    `occurrences` instead of inserting a new row — keeps the error board
    quiet under runaway loops. Per completion doc §2.1.A.
    """
    try:
        return sag.record_error(
            DATABASE_PATH,
            error_type=body.error_type,
            message=body.message,
            studio_id=body.studio_id,
            session_id=body.session_id,
            stack_trace=body.stack_trace,
            severity=body.severity,
            recent_event_sequences=body.recent_event_sequences,
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"record_error failed: {e}")


@app.post("/api/atlas/errors/{error_id}/resolve")
async def atlas_resolve_error(
    error_id: int,
    agent_id: str = Depends(verify_agent_key),
):
    """Mark an error row as resolved so it disappears from the Atlas console."""
    try:
        return sag.resolve_error(DATABASE_PATH, error_id=error_id)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"resolve_error failed: {e}")


@app.post("/api/sag/register_studio")
async def hub_sag_register_studio(
    body: SAGRegisterStudioRequest,
    agent_id: str = Depends(verify_agent_key),
):
    """Register a studio into sag_studios (§8.4).

    Required before a studio can be the target of operation_call dispatch
    (closes the v1.2 gap from poc-seam-d/REVIEW.md §1.5). Idempotent on
    studio_id — a second call with the same (studio_id, namespace) is a
    no-op rewrite preserving registered_at semantics via INSERT OR REPLACE.

    Errors:
      - 400 if namespace is reserved (sag.*, meta.*).
      - 400 if namespace is already owned by a different active studio_id.
    """
    try:
        result = sag.register_studio(
            DATABASE_PATH,
            studio_id=body.studio_id,
            namespace=body.namespace,
            display_name=body.display_name,
            manifest_path=body.manifest_path,
        )
        return result
    except ValueError as bad:
        raise HTTPException(status_code=400, detail=str(bad))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"register_studio failed: {e}")


# ==================== STARTUP ====================

@app.on_event("startup")
async def startup_event():
    """Initialize on startup"""
    print("=" * 60)
    print("Knowledge Graph Factory Backend")
    print("=" * 60)
    print(f"Database: {DATABASE_PATH}")
    print(f"CORS Origins: {CORS_ORIGINS}")

    try:
        intelligence.ensure_intelligence_tables()
        rag_studio.ensure_tables()
        collab._ensure_sag_tables()
        sag.ensure_sag_schema(DATABASE_PATH)
        sag_profiles.load_profiles(BACKEND_DIR / "sag_profiles.yaml")
        # Stage 10b: rehydrate persistent runtime config (tier overrides
        # + bucket knobs) from sag_runtime_config so restarts are silent.
        _load_persistent_tier_overrides()
        _load_persistent_bucket_config()
        stats = db.get_stats()
        print(f"Nodes: {stats['nodes']['total']}")
        print(f"Edges: {stats['edges']['total']}")
        print("Graph intelligence tables: ready")
        print("RAG Studio tables: ready")
        print("SAG schema (events, agent_registry, audit_log): ready")
        print(f"SAG profiles loaded: {[p['name'] for p in sag_profiles.list_profiles()]}")
        print(f"Active profile: {sag_profiles.get_active_profile()}")
        print("Backend ready!")
    except Exception as e:
        print(f"Warning: Could not load stats: {e}")

    print("=" * 60)


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    reload = os.getenv("RELOAD", "true").lower() == "true"

    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=reload
    )
