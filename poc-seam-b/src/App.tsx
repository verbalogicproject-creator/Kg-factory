import { useCallback, useEffect, useRef, useState } from 'react';
import { callGemini } from './api/gemini.ts';
import { checkBackendHealth, getEvents, postOperation } from './api/sag.ts';
import { InputArea } from './components/InputArea.tsx';
import { SuggestionCard } from './components/SuggestionCard.tsx';
import { EventPanel } from './components/EventPanel.tsx';
import type { SAGEvent, SuggestionState } from './types.ts';

// Stable session ID for this app mount — not persisted across reloads (§14)
const SESSION_ID = crypto.randomUUID();

const IDLE_STATE: SuggestionState = { status: 'idle', inFlight: false };

export default function App() {
  const [suggestion, setSuggestion] = useState<SuggestionState>(IDLE_STATE);
  const [events, setEvents] = useState<SAGEvent[]>([]);
  const [backendHealthy, setBackendHealthy] = useState<boolean | null>(null);
  const lastSequenceRef = useRef(0);

  // Backend health check on mount
  useEffect(() => {
    checkBackendHealth().then(ok => setBackendHealthy(ok));
  }, []);

  // 800ms polling per §3.9
  useEffect(() => {
    const poll = async () => {
      try {
        const newEvents = await getEvents(lastSequenceRef.current, 50);
        if (newEvents.length > 0) {
          lastSequenceRef.current = Math.max(...newEvents.map(e => e.sequence));
          setEvents(prev => [...prev, ...newEvents]);
        }
        setBackendHealthy(true);
      } catch {
        setBackendHealthy(false);
      }
    };
    poll();
    const id = setInterval(poll, 800);
    return () => clearInterval(id);
  }, []);

  // Main flow: user submits text → Gemini → SAG suggestion event → show card
  const handleSubmit = useCallback(async (text: string) => {
    if (!backendHealthy) return;
    setSuggestion({ status: 'loading', inFlight: true });

    // Step 1: call Gemini
    let geminiResult;
    try {
      geminiResult = await callGemini(text);
    } catch (err) {
      setSuggestion({
        status: 'error',
        inFlight: false,
        errorMessage: err instanceof Error ? err.message : String(err),
      });
      return;
    }

    const traceId = crypto.randomUUID();

    // Step 2: record SAG event BEFORE showing anything in the UI (§3.4 / R1)
    if (geminiResult.isAmbiguous) {
      // Path 3: ambiguous
      try {
        await postOperation({
          target: { system: 'sag', kind: 'gemini.suggestion_ambiguous' },
          input: 'record_event',
          payload: {
            raw_text: text,
            reason: geminiResult.ambiguousReason ?? 'ambiguous',
          },
          session_id: SESSION_ID,
          intent_user: { raw_text: text },
          intent_ai: { model: 'gemini-3.5-flash', confidence: geminiResult.confidence },
          trace_id: traceId,
        });
      } catch (err) {
        // SAG write failed — do NOT show the card (R1)
        setSuggestion({
          status: 'error',
          inFlight: false,
          errorMessage: `SAG write failed: ${err instanceof Error ? err.message : String(err)}`,
        });
        return;
      }
      setSuggestion({
        status: 'ambiguous',
        suggestion: geminiResult,
        traceId,
        inFlight: false,
      });
      return;
    }

    // Path 1 or 2: suggestion with confidence >= 0.6
    try {
      await postOperation({
        target: { system: 'sag', kind: 'gemini.suggestion_emitted' },
        input: 'record_event',
        payload: {
          operation: geminiResult.operation,
          args: geminiResult.args,
          confidence: geminiResult.confidence,
          raw_text: text,
        },
        session_id: SESSION_ID,
        intent_user: { raw_text: text },
        intent_ai: { model: 'gemini-3.5-flash', confidence: geminiResult.confidence },
        trace_id: traceId,
      });
    } catch (err) {
      // SAG write failed — do NOT show the card (R1)
      setSuggestion({
        status: 'error',
        inFlight: false,
        errorMessage: `SAG write failed: ${err instanceof Error ? err.message : String(err)}`,
      });
      return;
    }

    // Only set traceId in state after SAG write succeeds (enforces R2)
    setSuggestion({
      status: 'pending',
      suggestion: geminiResult,
      traceId,
      inFlight: false,
    });
  }, [backendHealthy]);

  // Path 1: user confirms
  const handleConfirm = useCallback(async () => {
    if (suggestion.status !== 'pending' || !suggestion.traceId || !suggestion.suggestion) return;
    const { suggestion: sug, traceId } = suggestion;

    setSuggestion(prev => ({ ...prev, inFlight: true }));

    // Map operation to confirmed SAG kind (§7 Path 1)
    const confirmedKindMap: Record<string, string> = {
      load_studio: 'sag.studio_loaded',
      unload_studio: 'sag.studio_unloaded',
      register_studio: 'sag.studio_registered',
      record_note: 'meta.system_notice',
    };
    const kind = confirmedKindMap[sug.operation];
    if (!kind) {
      setSuggestion(prev => ({ ...prev, inFlight: false, errorMessage: `Unknown operation: ${sug.operation}` }));
      return;
    }

    // Build payload per operation
    let payload: Record<string, unknown>;
    if (sug.operation === 'record_note') {
      payload = { text: sug.args.text as string, severity: 'info' };
    } else if (sug.operation === 'register_studio') {
      payload = { studio_id: sug.args.studio_id as string, namespace: sug.args.namespace as string };
    } else {
      payload = { studio_id: sug.args.studio_id as string };
    }

    try {
      await postOperation({
        target: { system: 'sag', kind },
        input: 'record_event',
        payload,
        session_id: SESSION_ID,
        intent_user: { raw_text: sug.rawText },
        intent_ai: { model: 'gemini-3.5-flash', confidence: sug.confidence },
        trace_id: traceId,  // R3: reuse suggestion trace_id
      });
      setSuggestion(IDLE_STATE);
    } catch (err) {
      setSuggestion(prev => ({
        ...prev,
        inFlight: false,
        errorMessage: err instanceof Error ? err.message : String(err),
      }));
    }
  }, [suggestion]);

  // Path 2: user rejects
  const handleReject = useCallback(async () => {
    if (suggestion.status !== 'pending' || !suggestion.traceId || !suggestion.suggestion) return;
    const { suggestion: sug, traceId } = suggestion;

    setSuggestion(prev => ({ ...prev, inFlight: true }));

    try {
      await postOperation({
        target: { system: 'sag', kind: 'gemini.suggestion_rejected' },
        input: 'record_event',
        payload: {
          operation: sug.operation,
          args: sug.args,
          reason: 'user rejected',
        },
        session_id: SESSION_ID,
        intent_user: { raw_text: sug.rawText },
        intent_ai: { model: 'gemini-3.5-flash', confidence: sug.confidence },
        trace_id: traceId,  // R4: reuse suggestion trace_id
      });
      setSuggestion(IDLE_STATE);
    } catch (err) {
      setSuggestion(prev => ({
        ...prev,
        inFlight: false,
        errorMessage: err instanceof Error ? err.message : String(err),
      }));
    }
  }, [suggestion]);

  // Clear ambiguous state (no SAG event — ambiguous event was already recorded)
  const handleClear = useCallback(() => {
    setSuggestion(IDLE_STATE);
  }, []);

  const inputDisabled =
    !backendHealthy ||
    suggestion.status === 'loading' ||
    suggestion.status === 'pending' ||
    suggestion.status === 'ambiguous' ||
    suggestion.inFlight;

  return (
    <div style={{
      minHeight: '100vh', background: '#0a0a0f', color: '#e5e7eb',
      fontFamily: "'Segoe UI', system-ui, sans-serif",
      display: 'flex', flexDirection: 'column',
    }}>
      {/* Backend error banner */}
      {backendHealthy === false && (
        <div style={{
          background: '#450a0a', borderBottom: '1px solid #7f1d1d',
          padding: '10px 24px', color: '#fca5a5', fontSize: '13px',
        }}>
          Backend unavailable at http://127.0.0.1:8000. Start the backend to continue.
        </div>
      )}

      <header style={{ padding: '16px 24px', borderBottom: '1px solid #1f2937' }}>
        <h1 style={{ margin: 0, fontSize: '16px', fontWeight: 700, color: '#a5b4fc' }}>
          Seam B POC — SAG Audit Trail
        </h1>
        <p style={{ margin: '2px 0 0', fontSize: '11px', color: '#4b5563' }}>
          Triple-fact structure: suggestion + decision + result, all auditable
        </p>
      </header>

      <main style={{ flex: 1, display: 'flex', gap: 0, overflow: 'hidden' }}>
        {/* Left column — input + suggestion card (60%) */}
        <div style={{
          width: '60%', padding: '20px 24px', display: 'flex',
          flexDirection: 'column', borderRight: '1px solid #1f2937', overflowY: 'auto',
        }}>
          <InputArea
            onSubmit={handleSubmit}
            disabled={inputDisabled}
            sessionId={SESSION_ID}
            backendHealthy={backendHealthy}
          />
          <SuggestionCard
            state={suggestion}
            onConfirm={handleConfirm}
            onReject={handleReject}
            onClear={handleClear}
          />
        </div>

        {/* Right column — event panel (40%) */}
        <div style={{ width: '40%', padding: '20px 16px', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
          <EventPanel events={events} sessionId={SESSION_ID} />
        </div>
      </main>
    </div>
  );
}
