export interface SAGEvent {
  id: string;
  timestamp: string;
  session_id: string;
  trace_id: string;
  kind: string;
  schema_version: string;
  studio: string;
  source_node: string | null;
  target_node: string | null;
  payload: Record<string, any>;
  intent_user: Record<string, any> | null;
  intent_ai: Record<string, any> | null;
  caller_id: string;
  sequence: number;
}

export interface SAGCatalogEntry {
  kind: string;
  schema_version: string;
  payload_schema: Record<string, any> | null;
  intent_user_schema: Record<string, any> | null;
  intent_ai_schema: Record<string, any> | null;
  owner_studio: string;
  registered_at: string;
  deprecated_at: string | null;
}

export interface SAGOperationTarget {
  system?: 'sag';
  kind?: string;
  node_id?: string;
  studio?: string;
  deictic?: {
    shortcut: string;
    args?: Record<string, any>;
  };
}

export interface SAGOperationRequest {
  target: SAGOperationTarget;
  input: string;
  payload: Record<string, any>;
  session_id: string;
  intent_user?: Record<string, any> | null;
  intent_ai?: Record<string, any> | null;
  trace_id?: string | null;
}

export interface SAGDeicticQueryRequest {
  query: Record<string, any>;
  session_id: string;
}
