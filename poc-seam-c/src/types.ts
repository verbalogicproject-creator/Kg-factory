// DTOs for POC Seam C — studio-encapsulation prover.

export interface SAGEvent {
  event_id: string;
  event_type: string;
  sequence: number;
  timestamp: string;
  session_id: string;
  trace_id: string | null;
  payload: Record<string, unknown>;
  studio: string | null;
  intent_user: Record<string, unknown> | null;
  intent_ai: Record<string, unknown> | null;
  caller_id: string | null;
}

export interface SAGOperationRequest {
  target: { system: 'sag'; kind: string };
  input: string;
  payload: Record<string, unknown>;
  session_id: string;
  intent_user?: { raw_text: string };
  intent_ai?: { model: string; confidence: number };
  trace_id?: string;
}

export interface GeminiSuggestion {
  ids: string[];
  confidence: number;
  rawText: string;
  isAmbiguous: boolean;
  ambiguousReason?: string;
}

export type StudioId = 'gemini_suggester' | 'skill_catalog';

export type StudioState = 'loading' | 'loaded' | 'errored';

export type SuggestionStatus =
  | 'idle'
  | 'loading'
  | 'pending'
  | 'ambiguous'
  | 'error';

export interface SuggestionUiState {
  status: SuggestionStatus;
  suggestion?: GeminiSuggestion;
  traceId?: string;
  errorMessage?: string;
  inFlight: boolean;
}

export interface SkillDef {
  id: string;
  name: string;
}

export const AVAILABLE_SKILLS: SkillDef[] = [
  { id: 'rag_basic', name: 'Basic RAG' },
  { id: 'rag_advanced', name: 'Advanced RAG' },
  { id: 'kg_extract', name: 'Knowledge graph extraction' },
  { id: 'kg_visualize', name: 'Knowledge graph visualization' },
  { id: 'doc_summarize', name: 'Document summarization' },
  { id: 'doc_qna', name: 'Document Q&A' },
];

export const AVAILABLE_SKILL_IDS = AVAILABLE_SKILLS.map(s => s.id);
