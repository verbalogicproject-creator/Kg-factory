import { useMemo } from 'react';
import type { SAGEvent, StudioState } from '../types.ts';
import { AVAILABLE_SKILLS } from '../types.ts';

interface Props {
  studioState: StudioState;
  events: SAGEvent[];
  sessionId: string;
}

const stateDot = (state: StudioState): { color: string; label: string } => {
  if (state === 'loaded') return { color: '#22c55e', label: 'loaded' };
  if (state === 'errored') return { color: '#ef4444', label: 'errored' };
  return { color: '#6b7280', label: 'loading' };
};

// SkillCatalog derives its visible state entirely from the event log.
// It does NOT receive props for "selected" — encapsulation property E2 demands
// it reads from the bus, not from GeminiSuggester. In Seam D, the relevant
// event is the dispatched input kind (skill_catalog.select_skills), emitted by
// SAG itself when GeminiSuggester dispatched via target.studio.
function deriveSelectedIds(events: SAGEvent[], sessionId: string): string[] {
  const mine = events.filter(
    (e) => e.session_id === sessionId && e.event_type === 'skill_catalog.select_skills',
  );
  if (mine.length === 0) return [];
  const latest = mine[mine.length - 1];
  const ids = latest.payload?.ids;
  return Array.isArray(ids) ? ids.filter((x): x is string => typeof x === 'string') : [];
}

export function SkillCatalog({ studioState, events, sessionId }: Props) {
  const selectedIds = useMemo(() => deriveSelectedIds(events, sessionId), [events, sessionId]);
  const dot = stateDot(studioState);

  return (
    <section style={{
      background: '#0f1117', border: '1px solid #1f2937', borderRadius: 6,
      padding: 16, display: 'flex', flexDirection: 'column', gap: 12,
    }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span style={{
          width: 8, height: 8, borderRadius: '50%', background: dot.color, display: 'inline-block',
        }} aria-label={dot.label} />
        <h2 style={{ margin: 0, fontSize: 13, color: '#5eead4', fontWeight: 600 }}>
          SkillCatalog
        </h2>
        <span style={{ fontSize: 10, color: '#4b5563' }}>(deterministic)</span>
      </header>

      <div style={{ fontSize: 11, color: '#6b7280', marginBottom: -4 }}>Available skills</div>
      <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: 4 }}>
        {AVAILABLE_SKILLS.map((skill) => {
          const isSelected = selectedIds.includes(skill.id);
          return (
            <li
              key={skill.id}
              style={{
                background: isSelected ? '#134e4a' : '#0a0a0f',
                border: `1px solid ${isSelected ? '#5eead4' : '#1f2937'}`,
                borderRadius: 4,
                padding: '6px 10px',
                fontSize: 12,
                display: 'flex',
                justifyContent: 'space-between',
                color: isSelected ? '#ccfbf1' : '#9ca3af',
              }}
            >
              <code style={{ fontFamily: 'monospace' }}>{skill.id}</code>
              <span style={{ fontSize: 11 }}>{skill.name}</span>
            </li>
          );
        })}
      </ul>

      <div style={{ marginTop: 6, fontSize: 11, color: '#6b7280' }}>
        <strong style={{ color: '#9ca3af' }}>Selected:</strong>{' '}
        {selectedIds.length === 0 ? '(none yet)' : selectedIds.join(', ')}
      </div>
    </section>
  );
}
