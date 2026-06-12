import { useCallback, useEffect, useRef, useState } from 'react';
import { callGemini } from './api/gemini.ts';
import { checkBackendHealth, getEvents, postOperation } from './api/sag.ts';
import { GeminiSuggester } from './studios/GeminiSuggester.tsx';
import { SkillCatalog } from './studios/SkillCatalog.tsx';
import { LifecycleHeader } from './components/LifecycleHeader.tsx';
import { EventPanel } from './components/EventPanel.tsx';
import type { SAGEvent, SuggestionUiState } from './types.ts';
import { AVAILABLE_SKILL_IDS } from './types.ts';

const SESSION_ID = crypto.randomUUID();
const IDLE: SuggestionUiState = { status: 'idle', inFlight: false };
const GEMINI_MODEL = 'gemini-3.5-flash';

// Top-of-pipe poll feeds all subscribers (LifecycleHeader, both studios, EventPanel).
// "Decentralized polling" in C's spec §3.11 is logical — each component filters
// independently for its concerns; sharing the transport keeps the POC honest about
// what it tests (subscription model) vs. what it abstracts (HTTP polling).

export default function App() {
  const [events, setEvents] = useState<SAGEvent[]>([]);
  const [suggestion, setSuggestion] = useState<SuggestionUiState>(IDLE);
  const [backendHealthy, setBackendHealthy] = useState<boolean | null>(null);
  const lastSequenceRef = useRef(0);
  const studiosReadyRef = useRef(false);

  // Health check on mount.
  useEffect(() => {
    checkBackendHealth().then((ok) => setBackendHealthy(ok));
  }, []);

  // 800ms polling per §3.11.
  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      try {
        const fresh = await getEvents(lastSequenceRef.current, 100);
        if (cancelled) return;
        if (fresh.length > 0) {
          lastSequenceRef.current = Math.max(...fresh.map((e) => e.sequence));
          setEvents((prev) => [...prev, ...fresh]);
        }
        setBackendHealthy(true);
      } catch {
        if (!cancelled) setBackendHealthy(false);
      }
    };
    void poll();
    const id = setInterval(poll, 800);
    return () => { cancelled = true; clearInterval(id); };
  }, []);

  // Emit both studio_ready events on mount, once backend is reachable (§3.18).
  useEffect(() => {
    if (backendHealthy !== true) return;
    if (studiosReadyRef.current) return;
    studiosReadyRef.current = true;
    (async () => {
      try {
        await postOperation({
          target: { system: 'sag', kind: 'gemini_suggester.studio_ready' },
          input: 'record_event',
          payload: {
            studio_id: 'gemini_suggester',
            kinds: [
              'gemini_suggester.studio_ready',
              'gemini_suggester.received_input',
              'gemini_suggester.suggested_op',
              'gemini_suggester.suggestion_rejected',
              'gemini_suggester.suggestion_ambiguous',
              'gemini_suggester.api_error',
            ],
          },
          session_id: SESSION_ID,
        });
        await postOperation({
          target: { system: 'sag', kind: 'skill_catalog.studio_ready' },
          input: 'record_event',
          payload: {
            studio_id: 'skill_catalog',
            kinds: ['skill_catalog.studio_ready', 'skill_catalog.skills_selected'],
            available_ids: AVAILABLE_SKILL_IDS,
          },
          session_id: SESSION_ID,
        });
      } catch {
        // If studio_ready writes fail, lifecycle stays 'loading' — the audit log
        // surfaces the missing events. Don't crash the bus.
        studiosReadyRef.current = false;
      }
    })();
  }, [backendHealthy]);

  const emitReceivedInput = useCallback(async (text: string, traceId: string) => {
    await postOperation({
      target: { system: 'sag', kind: 'gemini_suggester.received_input' },
      input: 'record_event',
      payload: { raw_text: text },
      session_id: SESSION_ID,
      intent_user: { raw_text: text },
      trace_id: traceId,
    });
  }, []);

  const handleSubmit = useCallback(async (text: string) => {
    if (backendHealthy !== true) return;
    const traceId = crypto.randomUUID();
    setSuggestion({ status: 'loading', inFlight: true });

    // Emit received_input first (§7 each path begins here).
    try {
      await emitReceivedInput(text, traceId);
    } catch (err) {
      setSuggestion({
        status: 'error', inFlight: false,
        errorMessage: `SAG write failed (received_input): ${err instanceof Error ? err.message : String(err)}`,
      });
      return;
    }

    // Call Gemini.
    let result;
    try {
      result = await callGemini(text);
    } catch (err) {
      // Path 4 — API Error. Failure-as-fact.
      const reason = err instanceof Error ? err.message : String(err);
      try {
        await postOperation({
          target: { system: 'sag', kind: 'gemini_suggester.api_error' },
          input: 'record_event',
          payload: { reason, original_input: text },
          session_id: SESSION_ID,
          intent_user: { raw_text: text },
          trace_id: traceId,
        });
      } catch {
        // Even if the api_error write fails, surface the error in UI.
      }
      setSuggestion({ status: 'error', inFlight: false, errorMessage: reason, traceId });
      return;
    }

    // Path 3 — Ambiguous.
    if (result.isAmbiguous) {
      try {
        await postOperation({
          target: { system: 'sag', kind: 'gemini_suggester.suggestion_ambiguous' },
          input: 'record_event',
          payload: {
            raw_text: text,
            reason: result.ambiguousReason ?? 'ambiguous',
            alternatives: [],
          },
          session_id: SESSION_ID,
          intent_user: { raw_text: text },
          intent_ai: { model: GEMINI_MODEL, confidence: result.confidence },
          trace_id: traceId,
        });
      } catch (err) {
        setSuggestion({
          status: 'error', inFlight: false,
          errorMessage: `SAG write failed (ambiguous): ${err instanceof Error ? err.message : String(err)}`,
        });
        return;
      }
      setSuggestion({ status: 'ambiguous', suggestion: result, traceId, inFlight: false });
      return;
    }

    // Path 1 / 2 — emit suggested_op (interpretation as fact, BEFORE UI).
    try {
      await postOperation({
        target: { system: 'sag', kind: 'gemini_suggester.suggested_op' },
        input: 'record_event',
        payload: {
          target: 'skill_catalog',
          op: 'select_skills',
          ids: result.ids,
          confidence: result.confidence,
          raw_text: text,
        },
        session_id: SESSION_ID,
        intent_user: { raw_text: text },
        intent_ai: { model: GEMINI_MODEL, confidence: result.confidence },
        trace_id: traceId,
      });
    } catch (err) {
      setSuggestion({
        status: 'error', inFlight: false,
        errorMessage: `SAG write failed (suggested_op): ${err instanceof Error ? err.message : String(err)}`,
      });
      return;
    }
    setSuggestion({ status: 'pending', suggestion: result, traceId, inFlight: false });
  }, [backendHealthy, emitReceivedInput]);

  // Path 1 — Confirm via SAG studio dispatch.
  // Backend emits sag.signal_routed BEFORE skill_catalog.select_skills (both at
  // shared trace_id) so the cross-studio routing itself becomes a fact (D's E6).
  const handleConfirm = useCallback(async () => {
    if (suggestion.status !== 'pending' || !suggestion.traceId || !suggestion.suggestion) return;
    const { suggestion: sug, traceId } = suggestion;
    setSuggestion((prev) => ({ ...prev, inFlight: true }));
    try {
      await postOperation({
        target: { studio: 'skill_catalog' },
        input: 'select_skills',
        from_studio: 'gemini_suggester',  // 3.21 — names the routing source
        payload: { ids: sug.ids, source_trace_id: traceId },
        session_id: SESSION_ID,
        trace_id: traceId,  // R3 — reuse suggestion trace_id.
      });
      setSuggestion(IDLE);
    } catch (err) {
      setSuggestion((prev) => ({
        ...prev, inFlight: false,
        errorMessage: err instanceof Error ? err.message : String(err),
      }));
    }
  }, [suggestion]);

  // Path 2 — Reject.
  const handleReject = useCallback(async () => {
    if (suggestion.status !== 'pending' || !suggestion.traceId || !suggestion.suggestion) return;
    const { suggestion: sug, traceId } = suggestion;
    setSuggestion((prev) => ({ ...prev, inFlight: true }));
    try {
      await postOperation({
        target: { system: 'sag', kind: 'gemini_suggester.suggestion_rejected' },
        input: 'record_event',
        payload: {
          target: 'skill_catalog',
          op: 'select_skills',
          ids: sug.ids,
          reason: 'user_rejected',
        },
        session_id: SESSION_ID,
        trace_id: traceId,  // R4 — reuse suggestion trace_id.
      });
      setSuggestion(IDLE);
    } catch (err) {
      setSuggestion((prev) => ({
        ...prev, inFlight: false,
        errorMessage: err instanceof Error ? err.message : String(err),
      }));
    }
  }, [suggestion]);

  const handleClear = useCallback(() => { setSuggestion(IDLE); }, []);
  const handleRetry = useCallback(() => { setSuggestion(IDLE); }, []);

  // Studio state derived in LifecycleHeader from events directly — App passes events through.
  const studioStateFor = useCallback((studioId: 'gemini_suggester' | 'skill_catalog') => {
    // Mirrored from LifecycleHeader's derivation so child studios get the same state.
    const mine = events.filter((e) => e.session_id === SESSION_ID && e.studio === studioId);
    if (mine.length === 0) return 'loading' as const;
    for (let i = mine.length - 1; i >= 0; i--) {
      const k = mine[i].event_type;
      if (k === `${studioId}.api_error`) return 'errored' as const;
      if (k === `${studioId}.studio_ready`) return 'loaded' as const;
    }
    return 'loaded' as const;
  }, [events]);

  return (
    <div style={{
      minHeight: '100vh', background: '#020617', color: '#e5e7eb',
      fontFamily: "'Segoe UI', system-ui, sans-serif",
      display: 'flex', flexDirection: 'column',
    }}>
      {backendHealthy === false && (
        <div style={{
          background: '#450a0a', borderBottom: '1px solid #7f1d1d',
          padding: '10px 24px', color: '#fca5a5', fontSize: 12,
        }}>
          Backend unavailable at http://127.0.0.1:8000 — start it (./start-backend.sh) and seed the catalog (python3 bootstrap.py).
        </div>
      )}

      <LifecycleHeader events={events} sessionId={SESSION_ID} backendHealthy={backendHealthy} />

      <main style={{
        flex: 1, padding: 16, display: 'grid', gridTemplateColumns: '1fr 1fr',
        gap: 16, minHeight: 0,
      }}>
        <GeminiSuggester
          studioState={studioStateFor('gemini_suggester')}
          suggestion={suggestion}
          events={events}
          onSubmit={handleSubmit}
          onConfirm={handleConfirm}
          onReject={handleReject}
          onClear={handleClear}
          onRetry={handleRetry}
        />
        <SkillCatalog
          studioState={studioStateFor('skill_catalog')}
          events={events}
          sessionId={SESSION_ID}
        />
      </main>

      <div style={{ padding: '0 16px 16px', display: 'flex', minHeight: 240 }}>
        <EventPanel events={events} sessionId={SESSION_ID} />
      </div>
    </div>
  );
}
