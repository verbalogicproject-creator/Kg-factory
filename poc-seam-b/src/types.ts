// DTOs for POC Seam B — triple-fact audit trail prover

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

export interface GeminiSuggestion {
  operation: string;
  args: Record<string, unknown>;
  confidence: number;
  rawText: string;
  isAmbiguous: boolean;
  ambiguousReason?: string;
}

export type SuggestionStatus = 'idle' | 'loading' | 'pending' | 'confirmed' | 'rejected' | 'ambiguous' | 'error';

export interface SuggestionState {
  status: SuggestionStatus;
  suggestion?: GeminiSuggestion;
  traceId?: string;      // set after gemini.suggestion_emitted lands in SAG
  errorMessage?: string;
  inFlight: boolean;     // true while any SAG POST is in-flight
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
