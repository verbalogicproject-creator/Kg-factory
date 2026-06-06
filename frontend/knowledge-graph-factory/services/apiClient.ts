
import axios from 'axios';
import type {
  ApiNode,
  ApiEdge,
  ApiMessage,
  AppContext,
  EventsResponse,
  GapReport,
  GraphView,
  ProfileActivateResponse,
  ProfileInfo,
  ProfilesResponse,
  RagResult,
  AiProposal,
  KgDatabasesResponse,
  RagProject,
  RagProjectsResponse,
  RagGenerationProviderStatus,
  RagNlCommandPreview,
  RagPipelineRun,
  RagProviderStatus,
  RagRuntimeStatus,
  RagSource,
} from '../types';

const apiClient = axios.create({
  baseURL: '/api',
  timeout: 10000,
});

interface NodesResponse {
  total: number;
  nodes: ApiNode[];
}

interface EdgesResponse {
  total: number;
  edges: ApiEdge[];
}

interface MessagesResponse {
    messages: ApiMessage[];
}

export const fetchHealth = async () => {
    const response = await apiClient.get('/health');
    return response.data;
}

export const fetchNodes = async (params: { limit?: number } = {}): Promise<NodesResponse> => {
  const response = await apiClient.get<NodesResponse>('/nodes', { params });
  return response.data;
};

export const fetchEdges = async (params: { limit?: number } = {}): Promise<EdgesResponse> => {
  const response = await apiClient.get<EdgesResponse>('/edges', { params });
  return response.data;
};

// Commit 9: single-fetch rendering payload for the topology canvas
// (G6 in Commit 11). Replaces the legacy 4-call mount pattern
// (fetchNodes + fetchEdges + fetchPositions + analytics) with one
// round-trip. Metrics are opt-in to avoid 74.7M-op Brandes runs.
export const fetchGraphView = async (params: {
  graph_slug?: string;
  include_metrics?: boolean;
  include_betweenness?: boolean;
  limit?: number;
} = {}): Promise<GraphView> => {
  const response = await apiClient.get<GraphView>('/graph/view', { params });
  return response.data;
};

export const fetchNode = async (id: string): Promise<ApiNode> => {
  const response = await apiClient.get<ApiNode>(`/nodes/${id}`);
  return response.data;
};

export const updateContext = async (context: AppContext) => {
  const response = await apiClient.post('/context', context);
  return response.data;
};

export const sendMessage = async (message: string, context: Partial<AppContext>) => {
  const response = await apiClient.post('/chat', { message, context });
  return response.data;
};

export const fetchMessages = async (limit = 50): Promise<MessagesResponse> => {
  const response = await apiClient.get<MessagesResponse>('/messages', { params: { limit } });
  return response.data;
};

// Stage 5: SAG event log catch-up. Backed by GET /api/events which
// requires X-Agent-Key (Stage 3 auth floor). For now the caller passes
// in an agent key; future stage will plumb a key-storage UI.
export const fetchEvents = async (
  sinceSequence = 0,
  limit = 100,
  agentKey?: string,
): Promise<EventsResponse> => {
  const response = await apiClient.get<EventsResponse>('/events', {
    params: { since_sequence: sinceSequence, limit },
    headers: agentKey ? { 'X-Agent-Key': agentKey } : undefined,
  });
  return response.data;
};

// Stage 6: Context Visibility Profiles. fetchProfiles returns the
// available profile list + the currently-active one; activateProfile
// switches and emits a profile_changed envelope.
export const fetchProfiles = async (): Promise<ProfilesResponse> => {
  const response = await apiClient.get<ProfilesResponse>('/profiles');
  return response.data;
};

export const activateProfile = async (
  profileName: string,
): Promise<ProfileActivateResponse> => {
  const response = await apiClient.post<ProfileActivateResponse>(
    '/profile/activate',
    { profile_name: profileName },
  );
  return response.data;
};

// ─── Stage 8/9: command-proposal review flow ─────────────────────────────
// Agents POST /api/command (X-Agent-Key required) and get back a
// pending command_id. The frontend fetches that pending list, lets the
// user click Approve or Reject, and the backend runs the mutation then.
// GET /api/commands/pending requires X-Agent-Key — the UI uses the
// bootstrap key resolved from a meta tag / env. For now the simplest
// path is: pass the user-visible bootstrap key as a header, optional.

export interface PendingCommand {
  command_id: number;
  command_type: string;
  node_id: string | null;
  edge_id: string | null;
  updates: Record<string, unknown>;
  reason: string | null;
  timestamp: string;
  agent_id: string | null;
  active_profile: string | null;
  proposal_event_id: string | null;
}

export interface PendingCommandsResponse {
  commands: PendingCommand[];
}

export interface CommandDecisionResponse {
  command_id: number;
  status: 'executed' | 'failed' | 'rejected';
  result?: unknown;
}

export const fetchPendingCommands = async (
  agentKey?: string,
): Promise<PendingCommandsResponse> => {
  const response = await apiClient.get<PendingCommandsResponse>(
    '/commands/pending',
    {
      headers: agentKey ? { 'X-Agent-Key': agentKey } : undefined,
    },
  );
  return response.data;
};

export const approveCommand = async (
  commandId: number,
  note?: string,
): Promise<CommandDecisionResponse> => {
  const response = await apiClient.post<CommandDecisionResponse>(
    `/commands/${commandId}/approve`,
    { note: note ?? null },
  );
  return response.data;
};

export const rejectCommand = async (
  commandId: number,
  note?: string,
): Promise<CommandDecisionResponse> => {
  const response = await apiClient.post<CommandDecisionResponse>(
    `/commands/${commandId}/reject`,
    { note: note ?? null },
  );
  return response.data;
};

// ─── Stage 10a: UI directive control wrappers ────────────────────────────
// The frontend doesn't *issue* directives (that's the agent's job from
// CLI/MCP); it only reads the pause/rate state and toggles the pause.
// Dispatch happens via the WebSocket ui_directive envelope.

import type { DirectiveRateState } from '../types';

export const fetchDirectiveState = async (): Promise<DirectiveRateState> => {
  const response = await apiClient.get<DirectiveRateState>('/agent/ui/state');
  return response.data;
};

export const setDirectivePause = async (
  paused: boolean,
): Promise<DirectiveRateState> => {
  const response = await apiClient.post<DirectiveRateState>(
    '/agent/ui/pause',
    { paused },
  );
  return response.data;
};

// ─── Stage 10b: Claude Controls + snapshot ──────────────────────────────

export type TierName = 'read_only_nav' | 'selection' | 'soft_structural' | 'view_shift';
export type TierPolicy = 'auto' | 'approve' | 'block';

export interface TierPolicyResponse {
  tier: TierName;
  policy: TierPolicy;
  active_overrides: Record<TierName, TierPolicy>;
  defaults: Record<TierName, TierPolicy>;
}

export const setTierPolicy = async (
  tier: TierName,
  policy: TierPolicy,
  agentKey?: string,
): Promise<TierPolicyResponse> => {
  const response = await apiClient.post<TierPolicyResponse>(
    '/agent/ui/tier-policy',
    { tier, policy },
    { headers: agentKey ? { 'X-Agent-Key': agentKey } : undefined },
  );
  return response.data;
};

export const setRateConfig = async (
  config: { bucket_size?: number; refill_per_sec?: number },
  agentKey?: string,
): Promise<DirectiveRateState> => {
  const response = await apiClient.post<DirectiveRateState>(
    '/agent/ui/rate-config',
    config,
    { headers: agentKey ? { 'X-Agent-Key': agentKey } : undefined },
  );
  return response.data;
};

export interface SnapshotResponse {
  context: Record<string, unknown>;
  pending_commands: PendingCommand[];
  recent_events: Array<Record<string, unknown>>;
  recent_audit: Array<{
    id: number;
    timestamp: string;
    agent_id: string | null;
    action: string;
    target: string | null;
    result: string | null;
    result_detail: string | null;
  }>;
  agents: Array<{
    agent_id: string;
    display_name: string;
    permission_tier: string;
    allowed_command_types: string[];
    last_seen: string | null;
    active: boolean;
  }>;
  directive_state: DirectiveRateState;
  profiles: {
    active: string;
    available: ProfileInfo[];
  };
  tier_policy: {
    defaults: Record<TierName, TierPolicy>;
    active_overrides: Record<string, TierPolicy>;
    effective: Record<TierName, TierPolicy>;
  };
}

export const fetchSnapshot = async (
  agentKey?: string,
): Promise<SnapshotResponse> => {
  const response = await apiClient.get<SnapshotResponse>('/snapshot', {
    headers: agentKey ? { 'X-Agent-Key': agentKey } : undefined,
  });
  return response.data;
};

// Position Persistence API
export interface NodePosition {
  node_id: string;
  x: number;
  y: number;
}

export const saveNodePosition = async (position: NodePosition) => {
  const response = await apiClient.post('/positions/save', position);
  return response.data;
};

export const saveNodePositionsBatch = async (positions: NodePosition[]) => {
  const response = await apiClient.post('/positions/save-batch', positions);
  return response.data;
};

export const fetchNodePositions = async (): Promise<NodePosition[]> => {
  const response = await apiClient.get<NodePosition[]>('/positions');
  return response.data;
};

export const clearNodePositions = async () => {
  const response = await apiClient.delete('/positions/clear');
  return response.data;
};

// Selection Sets API
export interface SelectionSet {
  id?: number;
  name: string;
  description?: string;
  node_ids: string[];
  created_at?: string;
}

export const saveSelectionSet = async (selection: Omit<SelectionSet, 'id' | 'created_at'>) => {
  const response = await apiClient.post('/selections/save', selection);
  return response.data;
};

export const fetchSelectionSets = async (): Promise<SelectionSet[]> => {
  const response = await apiClient.get<SelectionSet[]>('/selections');
  return response.data;
};

export const deleteSelectionSet = async (selectionId: number) => {
  const response = await apiClient.delete(`/selections/${selectionId}`);
  return response.data;
};

// Workflow Connections API
export interface WorkflowConnection {
  id?: number;
  name: string;
  node_ids: string[];
  connection_type?: string;
  metadata?: Record<string, any>;
  created_at?: string;
}

export const saveWorkflow = async (workflow: Omit<WorkflowConnection, 'id' | 'created_at'>) => {
  const response = await apiClient.post('/workflows/save', workflow);
  return response.data;
};

export const fetchWorkflows = async (): Promise<WorkflowConnection[]> => {
  const response = await apiClient.get<WorkflowConnection[]>('/workflows');
  return response.data;
};

export const deleteWorkflow = async (workflowId: number) => {
  const response = await apiClient.delete(`/workflows/${workflowId}`);
  return response.data;
};

// META-KILLER-FEATURE: Edge Suggestion & Analysis API
export interface EdgeSuggestionRequest {
  node_ids: string[];
  user_question?: string;
  ai_provider?: 'gemini' | 'claude';
  max_suggestions?: number;
}

export interface EdgeSuggestion {
  from_node: string;
  to_node: string;
  edge_type: string;
  description: string;
  confidence: number;
  reasoning: string;
}

export interface EdgeSuggestionResponse {
  success: boolean;
  node_count: number;
  existing_edges: number;
  suggestions: EdgeSuggestion[];
  context: {
    nodes: Array<{ id: string; name: string; type: string }>;
    user_question?: string;
  };
}

export interface EdgeAnalysisRequest {
  node_ids: string[];
  analysis_type?: 'relationships' | 'gaps' | 'patterns';
  context?: string;
}

export interface EdgeAnalysisResponse {
  success: boolean;
  analysis: string;
  suggestions: EdgeSuggestion[];
  existing_connections: any[];
  insights: string[];
  metadata: {
    node_count: number;
    analysis_type: string;
  };
}

export const suggestEdges = async (request: EdgeSuggestionRequest): Promise<EdgeSuggestionResponse> => {
  const response = await apiClient.post<EdgeSuggestionResponse>('/edges/suggest', request);
  return response.data;
};

export const analyzeRelationships = async (request: EdgeAnalysisRequest): Promise<EdgeAnalysisResponse> => {
  const response = await apiClient.post<EdgeAnalysisResponse>('/edges/analyze', request);
  return response.data;
};

// Edge Creation API
export interface CreateEdgeRequest {
  from_node: string;
  to_node: string;
  type: string;
  description?: string;
}

export const createEdge = async (edgeData: CreateEdgeRequest) => {
  const response = await apiClient.post<AiProposal>('/ai/proposals', {
    title: `Create ${edgeData.type} edge`,
    intent: 'User requested an AI-assisted edge creation proposal',
    provider: 'local',
    confidence: 0.78,
    provenance: {
      source: 'kg_studio_edge_suggestion'
    },
    patches: [{
      op: 'create_edge',
      edge: {
        from_node: edgeData.from_node,
        to_node: edgeData.to_node,
        type: edgeData.type,
        description: edgeData.description || `${edgeData.type} relationship`,
        weight: 0.7
      }
    }]
  });
  return response.data;
};

export const fetchCapabilities = async () => {
  const response = await apiClient.get('/v1/capabilities');
  return response.data;
};

export const analyzeGaps = async (limit = 20): Promise<GapReport> => {
  const response = await apiClient.get<GapReport>('/gaps/analyze', { params: { limit } });
  return response.data;
};

export const queryRag = async (query: string, limit = 8, embeddingProvider?: string): Promise<RagResult> => {
  const response = await apiClient.post<RagResult>('/rag/query', {
    query,
    limit,
    embedding_provider: embeddingProvider,
  });
  return response.data;
};

export const fetchRagProviders = async (): Promise<RagProviderStatus> => {
  const response = await apiClient.get<RagProviderStatus>('/rag/providers');
  return response.data;
};

export const fetchRagGenerationProviders = async (): Promise<RagGenerationProviderStatus> => {
  const response = await apiClient.get<RagGenerationProviderStatus>('/rag/generation-providers');
  return response.data;
};

export const fetchKgDatabases = async (): Promise<KgDatabasesResponse> => {
  const response = await apiClient.get<KgDatabasesResponse>('/kg/databases');
  return response.data;
};

export const activateKgDatabase = async (databaseId: string) => {
  const response = await apiClient.post('/kg/databases/activate', { database_id: databaseId });
  return response.data;
};

export const fetchRagProjects = async (): Promise<RagProjectsResponse> => {
  const response = await apiClient.get<RagProjectsResponse>('/rag/projects');
  return response.data;
};

export const createRagProject = async (name: string, template: string): Promise<RagProject> => {
  const response = await apiClient.post<RagProject>('/rag/projects', { name, template });
  return response.data;
};

export const activateRagProject = async (projectId: string) => {
  const response = await apiClient.post(`/rag/projects/${projectId}/activate`);
  return response.data;
};

export const importCookbookProject = async (): Promise<{ project: RagProject; imported_sources: number; source_bundle: string }> => {
  const response = await apiClient.post('/rag/projects/import/cookbook');
  return response.data;
};

export const fetchRagSources = async (projectId: string): Promise<{ project_id: string; sources: RagSource[] }> => {
  const response = await apiClient.get(`/rag/projects/${projectId}/sources`);
  return response.data;
};

export const addRagSource = async (
  projectId: string,
  payload: { title: string; content?: string; source_type: string; path?: string; metadata?: Record<string, unknown> }
): Promise<{ project: RagProject; sources: RagSource[] }> => {
  const response = await apiClient.post(`/rag/projects/${projectId}/sources`, payload);
  return response.data;
};

export const createRagPipelineRun = async (
  projectId: string,
  config: Record<string, unknown>
): Promise<RagPipelineRun> => {
  const response = await apiClient.post<RagPipelineRun>(`/rag/projects/${projectId}/pipeline-runs`, { config });
  return response.data;
};

export const fetchRagPipelineRuns = async (projectId: string): Promise<{ project_id: string; runs: RagPipelineRun[] }> => {
  const response = await apiClient.get(`/rag/projects/${projectId}/pipeline-runs`);
  return response.data;
};

export const fetchRagPipelineRun = async (runId: string): Promise<RagPipelineRun> => {
  const response = await apiClient.get<RagPipelineRun>(`/rag/pipeline-runs/${runId}`);
  return response.data;
};

export const cancelRagPipelineRun = async (runId: string): Promise<RagPipelineRun> => {
  const response = await apiClient.post<RagPipelineRun>(`/rag/pipeline-runs/${runId}/cancel`);
  return response.data;
};

export const fetchRagPipelineRunLogs = async (runId: string): Promise<{ run_id: string; logs: string[] }> => {
  const response = await apiClient.get(`/rag/pipeline-runs/${runId}/logs`, { params: { lines: 160 } });
  return response.data;
};

export const previewRagNlCommand = async (projectId: string, intent: string): Promise<RagNlCommandPreview> => {
  const response = await apiClient.post<RagNlCommandPreview>(`/rag/projects/${projectId}/nl-command-preview`, { intent });
  return response.data;
};

export const fetchRagRuntime = async (): Promise<RagRuntimeStatus> => {
  const response = await apiClient.get<RagRuntimeStatus>('/rag/runtime');
  return response.data;
};

export const startRagRuntime = async (profileId: string) => {
  const response = await apiClient.post('/rag/runtime/start', { profile_id: profileId });
  return response.data;
};

export const stopRagRuntime = async (profileId: string) => {
  const response = await apiClient.post('/rag/runtime/stop', { profile_id: profileId });
  return response.data;
};

export const fetchRagRuntimeLogs = async (profileId: string): Promise<{ profile_id: string; logs: string[] }> => {
  const response = await apiClient.get(`/rag/runtime/${profileId}/logs`, { params: { lines: 120 } });
  return response.data;
};

export const fetchAiProposals = async (status?: string): Promise<AiProposal[]> => {
  const response = await apiClient.get<{ proposals: AiProposal[] }>('/ai/proposals', {
    params: status ? { status } : undefined,
  });
  return response.data.proposals;
};

export const approveAiProposal = async (proposalId: string): Promise<AiProposal> => {
  const response = await apiClient.post<AiProposal>(`/ai/proposals/${proposalId}/approve`, {
    reviewer: 'kg-studio-user',
  });
  return response.data;
};

export const rejectAiProposal = async (proposalId: string): Promise<AiProposal> => {
  const response = await apiClient.post<AiProposal>(`/ai/proposals/${proposalId}/reject`, {
    reviewer: 'kg-studio-user',
  });
  return response.data;
};

export default apiClient;
