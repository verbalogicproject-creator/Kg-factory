
// ─── SAG event envelope (Stage 4) ───────────────────────────────────────
// Every SAG-aware WebSocket broadcast (and every GET /api/events row) is
// wrapped in this envelope. Discriminate on `event_type` (envelope) vs
// the legacy `type` field still emitted during the dual-emit transition.
// Stage 5 narrows frontend consumers to this shape; Stage 9 retires the
// legacy frames.
export interface EventEnvelope<TPayload = Record<string, unknown>> {
  event_id: string;
  event_type: string;
  sequence: number;
  schema_version: string;
  session_id: string;
  timestamp: string;
  active_profile: string | null;
  payload: TPayload;
}

export interface EventsResponse {
  events: EventEnvelope[];
}

// ─── SAG Context Visibility Profiles (Stage 6) ──────────────────────────
// A Profile is a named policy that defines:
//   - which context fields are exposed to the agent (visible_fields)
//   - which command types the agent may request while this profile is
//     active (allowed_command_types — enforced by Stage 8)
// The active profile travels with every event envelope so the agent
// knows what category of context it is currently seeing.
export interface ProfileInfo {
  name: string;
  description: string;
}

export interface ProfilesResponse {
  active_profile: string;
  available_profiles: ProfileInfo[];
}

export interface ProfileActivateResponse {
  active_profile: string;
  previous: string;
}

// ─── Layout state vocab (shared between Layout, hooks, dispatcher) ──────
export type StudioMode =
  | 'rag-studio'
  | 'edit'
  | 'explore'
  | 'gaps'
  | 'rag'
  | 'workflow'
  | 'ai';

export type TaskId = 'build' | 'graph' | 'query' | 'review' | 'more';

// ─── Stage 10a: Agent UI Directives ──────────────────────────────────────
// The directive surface — agent drives the user's view. The envelope's
// payload carries directive_type + params + tier + policy. The frontend
// dispatcher (Layout.tsx) switches on directive_type and reduces over
// the host app's state setters (canvas, selection, panels, view-mode).
export type UIDirectiveTier =
  | 'read_only_nav'
  | 'selection'
  | 'soft_structural'
  | 'view_shift';

export interface UIDirectivePayload {
  directive_type: string;
  params: Record<string, unknown>;
  agent_id: string;
  tier: UIDirectiveTier;
  policy: 'auto' | 'approve' | 'block';
}

export interface DirectiveRateState {
  bucket_size: number;
  tokens: number;
  refill_per_sec: number;
  paused: boolean;
}


export interface ApiNode {
  id: string;
  type: string;
  name: string;
  description: string;
  complexity?: string;
  examples?: string[];
}

export interface ApiEdge {
  id: string;
  from_node: string;
  to_node: string;
  type: string;
  weight?: number;
  description?: string;
}

// Commit 9: single-fetch payload for the topology canvas (G6 in
// Commit 11). Combines nodes + edges + positions + optional centrality
// so the canvas mounts in one round-trip instead of four.
export interface NodePosition {
  node_id: string;
  x: number;
  y: number;
}

export interface GraphMetrics {
  graph_slug?: string;
  node_count?: number;
  edge_count?: number;
  centrality?: string;
  degree?: Record<string, number>;
  betweenness?: Record<string, number>;
  betweenness_status?: string;
  status?: string;
  from_cache?: boolean;
  computed_at?: number;
  fallback_reason?: string;
  error?: string;
}

export interface GraphView {
  graph_slug: string;
  nodes: ApiNode[];
  edges: ApiEdge[];
  positions: NodePosition[];
  node_count: number;
  edge_count: number;
  truncated: boolean;
  metrics?: GraphMetrics;
}

export interface ApiMessage {
  sender: 'user' | 'claude';
  message: string;
  highlight_nodes?: string[];
  timestamp: string;
  agent_id?: string | null;
}

// ─── SAG provider-neutral chat message (Stage 7) ────────────────────────
// `AgentMessage` is the wire-shape carried by both the new `agent_response`
// envelope and (during the dual-event transition) the legacy `claude_response`
// envelope. Backends fill `agent_id` from the verified X-Agent-Key on
// /api/chat/agent, or with "claude-legacy" on the legacy /api/chat/claude
// route. Stage 9 retires the claude_response form.
export interface AgentMessage {
  agent_id: string;
  message: string;
  highlight_nodes: string[];
  action_required: boolean;
  timestamp: string;
}

export interface AppContext {
  active_node: string | null;
  selected_nodes: string[];
  view_mode: 'graph' | 'table';
}

export type DetailItem = {
    type: 'node' | 'edge';
    data: ApiNode | ApiEdge;
};

export interface GapItem {
  id: string;
  kind: string;
  severity: 'low' | 'medium' | 'high';
  node_ids: string[];
  title: string;
  description: string;
  recommendation: string;
}

export interface GapReport {
  generated_at: string;
  summary: {
    nodes: number;
    edges: number;
    gaps: number;
    suggested_edges: number;
  };
  gaps: GapItem[];
  suggestions: Array<{
    from_node: string;
    to_node: string;
    edge_type: string;
    description: string;
    confidence: number;
    reasoning: string;
  }>;
}

export interface RagResult {
  query: string;
  mode: string;
  answer: string;
  citations: Array<{
    kind: string;
    id: string;
    title: string;
    snippet: string;
    score?: number;
    semantic_score?: number;
    lexical_score?: number;
    expanded_from?: string;
    via_edge?: string;
  }>;
  graph_context?: {
    primary_node_ids: string[];
    expanded_node_ids: string[];
    relationships: Array<{
      edge_id: string;
      from_node: string;
      from_title?: string;
      to_node: string;
      to_title?: string;
      type: string;
      weight: number;
      description: string;
    }>;
  };
  coverage: {
    matched_nodes: number;
    matched_sources?: number;
    expanded_neighbors?: number;
    retrieval_ready: boolean;
    embedding_backend: string;
    embedding_model?: string;
    embedding_dimensions?: number;
    target_backend?: string;
  };
}

export interface RagStage {
  id: string;
  label: string;
  status: string;
  detail: string;
}

export interface RagProject {
  id: string;
  name: string;
  kind: string;
  path?: string;
  template?: string;
  available?: boolean;
  description?: string;
  counts?: Record<string, number>;
  config?: Record<string, unknown>;
  schema_summary?: Record<string, number>;
  prompt_presets?: string[];
  stages?: RagStage[];
  database_id?: string;
  metadata?: Record<string, unknown>;
}

export interface RagTemplate {
  id: string;
  name: string;
  description: string;
  schema_summary: Record<string, number>;
}

export interface RagProjectsResponse {
  templates: RagTemplate[];
  projects: RagProject[];
  active_project?: string | null;
}

export interface KgDatabase {
  id: string;
  name: string;
  description: string;
  path: string;
  resolved_path: string;
  schema_type: string;
  available: boolean;
  stats?: Record<string, number>;
}

export interface KgDatabasesResponse {
  default_database?: string;
  schema_types: Record<string, unknown>;
  databases: KgDatabase[];
}

export interface RagProviderStatus {
  selected: string;
  fallback_order: string[];
  providers: Record<string, {
    id: string;
    model_id: string;
    available: boolean;
    dimensions?: number | null;
    kind?: string;
    model_path?: string;
    url_configured?: boolean;
    url_env?: string;
  }>;
}

export interface RagRuntimeProfile {
  id: string;
  provider_id: string;
  name: string;
  model_path: string;
  model_available: boolean;
  default_port: number;
  pooling: string;
  running: boolean;
  pid?: number | null;
  url: string;
  env_name: string;
  start_command: string;
  backend_command: string;
  managed: boolean;
}

export interface RagRuntimeStatus {
  llama_server: string;
  llama_server_available: boolean;
  profiles: RagRuntimeProfile[];
}

export interface RagGenerationProviderStatus {
  selected: string;
  providers: Record<string, {
    id: string;
    available: boolean;
    model: string;
  }>;
}

export interface RagSource {
  id: string;
  project_id: string;
  title: string;
  source_type: string;
  path?: string;
  content_hash: string;
  metadata?: Record<string, unknown>;
  created_at: string;
  available?: boolean;
}

export interface RagPipelineRun {
  id: string;
  project_id: string;
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  stage: string;
  progress: number;
  config: Record<string, unknown>;
  summary: Record<string, unknown>;
  error?: string | null;
  proposal_id?: string | null;
  created_at: string;
  updated_at: string;
  finished_at?: string | null;
}

export interface RagNlCommandPreview {
  project_id: string;
  intent: string;
  actions: string[];
  config: Record<string, unknown>;
  requires_confirmation: boolean;
  notes: string[];
}

export interface AiProposal {
  id: string;
  title: string;
  intent: string;
  status: 'pending' | 'approved' | 'rejected';
  provider: string;
  confidence: number;
  patches: Array<Record<string, unknown>>;
  affected_nodes: string[];
  provenance?: Record<string, unknown>;
  validation?: {
    valid: boolean;
    errors: string[];
    checked_at: string;
  };
  created_at: string;
  reviewed_at?: string;
  reviewer?: string;
  result?: Record<string, unknown>;
}
