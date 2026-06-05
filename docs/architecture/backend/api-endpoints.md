# Backend API Endpoints

```yaml
ai_card:
  id: backend.api_endpoints
  kind: architecture_doc
  audience: [human, ai_agent, graph_rag]
  status: implemented
  owner_area: backend
  main_files:
    - backend/main.py
    - frontend/knowledge-graph-factory/services/apiClient.ts
  public_interfaces:
    - REST endpoints under /api
    - WebSocket /ws/collaboration
  provides:
    - endpoint inventory
    - route grouping by subsystem
    - frontend SDK mapping
  depends_on:
    - FastAPI route decorators in backend/main.py
  safe_edit_points:
    - endpoint descriptions
    - adding route groups when new endpoints are added
  risk_areas:
    - missing new routes from this inventory
    - changing method/path without updating frontend SDK
    - raw SQL and command mutation endpoints
  graph_rag_entities:
    - Endpoint
    - RouteGroup
    - DataContract
  last_verified: 2026-06-04
```

This inventory is grouped by behavior. Keep it synchronized with `@app.*` decorators in `backend/main.py`.

## Health and Capabilities

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Backend/DB health and node/edge counts. |
| GET | `/api/stats` | Graph statistics. |
| GET | `/api/v1/capabilities` | Current server capability metadata. |

## Graph Read and Query

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/nodes` | List nodes with optional type/pagination filters. |
| GET | `/api/nodes/{node_id}` | Fetch one node. |
| GET | `/api/nodes/{node_id}/relationships` | Fetch incoming/outgoing relationships. |
| GET | `/api/edges` | List edges with optional filters. |
| GET | `/api/edges/{edge_id}` | Fetch one edge. |
| POST | `/api/search` | Search nodes by fields/types. |
| POST | `/api/query` | Execute raw SQL query. Powerful and high risk. |
| GET | `/api/gaps/analyze` | Analyze graph quality gaps. |
| POST | `/api/rag/query` | Graph-grounded retrieval query. |

## RAG Providers, Projects, Sources, and Runs

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/rag/providers` | Embedding provider availability/defaults. |
| GET | `/api/rag/generation-providers` | Extraction/generation provider availability. |
| GET | `/api/kg/databases` | KG registry and active database metadata. |
| POST | `/api/kg/databases/activate` | Activate a KG database. |
| GET | `/api/rag/projects` | List templates, projects, bundles, and active project. |
| POST | `/api/rag/projects` | Create a RAG project bundle. |
| GET | `/api/rag/projects/{project_id}` | Fetch one project/bundle summary. |
| POST | `/api/rag/projects/{project_id}/activate` | Activate RAG Studio project state. |
| POST | `/api/rag/projects/import/cookbook` | Import OpenAI Cookbook bundle project. |
| GET | `/api/rag/projects/{project_id}/sources` | List project sources. |
| POST | `/api/rag/projects/{project_id}/sources` | Add text/path source to bundle project. |
| POST | `/api/rag/projects/{project_id}/pipeline-runs` | Start background pipeline run. |
| GET | `/api/rag/projects/{project_id}/pipeline-runs` | List project runs. |
| GET | `/api/rag/pipeline-runs/{run_id}` | Fetch run status. |
| POST | `/api/rag/pipeline-runs/{run_id}/cancel` | Request run cancellation. |
| GET | `/api/rag/pipeline-runs/{run_id}/logs` | Fetch run logs. |
| POST | `/api/rag/projects/{project_id}/nl-command-preview` | Preview natural language pipeline command. |

## Runtime

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/rag/runtime` | Runtime profile status. |
| POST | `/api/rag/runtime/start` | Start a managed GGUF runtime profile. |
| POST | `/api/rag/runtime/stop` | Stop a managed GGUF runtime profile. |
| GET | `/api/rag/runtime/{profile_id}/logs` | Fetch runtime logs. |

## AI Proposals and Edge Intelligence

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/ai/proposals` | List proposals. |
| POST | `/api/ai/proposals` | Create proposal. |
| POST | `/api/ai/proposals/{proposal_id}/approve` | Approve proposal and apply patches. |
| POST | `/api/ai/proposals/{proposal_id}/reject` | Reject proposal. |
| POST | `/api/edges/suggest` | Suggest edges for selected nodes. |
| POST | `/api/edges/analyze` | Analyze selected-node relationships. |

## Collaboration

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/context` | Read latest collaboration context. |
| POST | `/api/context` | Update collaboration context. |
| POST | `/api/chat` | User sends chat message. |
| POST | `/api/chat/claude` | Claude/helper sends chat message. |
| GET | `/api/messages` | Read recent chat messages. |
| POST | `/api/command` | Execute Claude integration graph command. High risk. |
| WS | `/ws/collaboration` | Collaboration WebSocket. |

## Layout Persistence

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/positions/save` | Save one node position. |
| POST | `/api/positions/save-batch` | Save many node positions. |
| GET | `/api/positions` | Fetch saved positions. |
| DELETE | `/api/positions/clear` | Clear saved positions. |
| POST | `/api/selections/save` | Save selection set. |
| GET | `/api/selections` | List selection sets. |
| DELETE | `/api/selections/{selection_id}` | Delete selection set. |
| POST | `/api/workflows/save` | Save workflow connection. |
| GET | `/api/workflows` | List workflow connections. |
| DELETE | `/api/workflows/{workflow_id}` | Delete workflow connection. |

