import { useMemo } from 'react';
import type { SAGEvent, StudioId, StudioState } from '../types.ts';

interface Props {
  events: SAGEvent[];
  sessionId: string;
  backendHealthy: boolean | null;
}

// Studio state is derived from the event log alone (§9 R4).
// loading → no studio_ready event yet
// loaded → studio_ready emitted (and not subsequently errored)
// errored → most recent state event for this studio is an api_error
function deriveStudioState(events: SAGEvent[], sessionId: string, studioId: StudioId): StudioState {
  const mine = events
    .filter((e) => e.session_id === sessionId && e.studio === studioId)
    .filter((e) =>
      e.event_type === `${studioId}.studio_ready` ||
      e.event_type === `${studioId}.api_error` ||
      e.event_type === `${studioId}.received_input`,
    );
  if (mine.length === 0) return 'loading';
  // Find the most recent state-affecting event.
  for (let i = mine.length - 1; i >= 0; i--) {
    const e = mine[i];
    if (e.event_type === `${studioId}.api_error`) return 'errored';
    if (e.event_type === `${studioId}.studio_ready`) return 'loaded';
    if (e.event_type === `${studioId}.received_input`) {
      // received_input alone doesn't change lifecycle; keep scanning.
      continue;
    }
  }
  return 'loaded';
}

const stateColor = (state: StudioState): string => {
  if (state === 'loaded') return '#22c55e';
  if (state === 'errored') return '#ef4444';
  return '#6b7280';
};

export function LifecycleHeader({ events, sessionId, backendHealthy }: Props) {
  const geminiState = useMemo(
    () => deriveStudioState(events, sessionId, 'gemini_suggester'),
    [events, sessionId],
  );
  const skillState = useMemo(
    () => deriveStudioState(events, sessionId, 'skill_catalog'),
    [events, sessionId],
  );

  return (
    <header style={{
      padding: '12px 24px', borderBottom: '1px solid #1f2937', background: '#0a0a0f',
      display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <h1 style={{ margin: 0, fontSize: 14, fontWeight: 700, color: '#a5b4fc' }}>
          Seam D POC
        </h1>
        <span style={{ fontSize: 11, color: '#4b5563' }}>dispatch · sag.signal_routed</span>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 16, fontSize: 11 }}>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          <span style={{
            width: 8, height: 8, borderRadius: '50%', background: stateColor(geminiState),
          }} />
          <code style={{ color: '#a5b4fc' }}>GeminiSuggester</code>
          <span style={{ color: '#6b7280' }}>{geminiState}</span>
        </span>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          <span style={{
            width: 8, height: 8, borderRadius: '50%', background: stateColor(skillState),
          }} />
          <code style={{ color: '#5eead4' }}>SkillCatalog</code>
          <span style={{ color: '#6b7280' }}>{skillState}</span>
        </span>
        <span style={{ color: '#4b5563', fontFamily: 'monospace' }}>
          Session: {sessionId.slice(0, 8)}…
        </span>
        <span style={{
          display: 'inline-flex', alignItems: 'center', gap: 6, color: '#6b7280',
        }}>
          backend
          <span style={{
            width: 8, height: 8, borderRadius: '50%',
            background: backendHealthy === false ? '#ef4444' : backendHealthy === true ? '#22c55e' : '#6b7280',
          }} />
        </span>
      </div>
    </header>
  );
}
