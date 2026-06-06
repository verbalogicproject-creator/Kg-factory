/**
 * Stage 10b — Claude Controls panel.
 *
 * Single surface for the user to control everything Claude (or any
 * registered agent) can do via SAG in real time:
 *   - Per-tier auto/approve/block toggles for UI directives.
 *   - Rate-limit knobs (bucket size + refill rate).
 *   - Agent roster view.
 *   - Audit log browse (filterable by action + agent).
 *   - Currently-active profile + pending command counter.
 *
 * Reads via /api/snapshot (one round-trip). Writes via the per-knob
 * endpoints. Auto-refresh every 5s while mounted; manual refresh button
 * for instant updates. Snapshot is auth-gated so this panel needs the
 * bootstrap key.
 */

import React, { useCallback, useEffect, useState } from 'react';
import {
  fetchSnapshot,
  setRateConfig,
  setTierPolicy,
} from '../services/apiClient';
import type {
  SnapshotResponse,
  TierName,
  TierPolicy,
} from '../services/apiClient';

interface ClaudeControlsPanelProps {
  agentKey?: string;
  /** When set, the panel renders a paste-key fallback inline whenever
   * agentKey is missing or auth fails. Solves the mobile-UX gotcha
   * where the right-sheet covers the header input the user would
   * otherwise need to reach. */
  onAgentKeyChange?: (key: string) => void;
}

const TIER_LABELS: Record<TierName, string> = {
  read_only_nav:   'Read-only navigation',
  selection:       'Selection',
  soft_structural: 'Soft structural (panels)',
  view_shift:      'View shift (tabs/modes)',
};

const TIER_HINTS: Record<TierName, string> = {
  read_only_nav:   'scroll_to_node, fit_view, scroll_page',
  selection:       'select_nodes, add_to_selection, clear_selection',
  soft_structural: 'open/close panel, command sheet, review dock',
  view_shift:      'switch_task_tab, switch_view_mode',
};

const POLICY_HINT: Record<TierPolicy, string> = {
  auto:    'Dispatches immediately (rate-limited)',
  approve: 'Lands in review dock; you approve each one',
  block:   'Rejected with 403; no action runs',
};

const ClaudeControlsPanel: React.FC<ClaudeControlsPanelProps> = ({
  agentKey,
  onAgentKeyChange,
}) => {
  const [snap, setSnap] = useState<SnapshotResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [auditFilter, setAuditFilter] = useState('');
  const [bucketInput, setBucketInput] = useState('');
  const [refillInput, setRefillInput] = useState('');
  const [pendingKey, setPendingKey] = useState('');

  const refresh = useCallback(async () => {
    if (!agentKey) {
      setError('SAG_AGENT_KEY not available — config panel needs auth');
      return;
    }
    try {
      const s = await fetchSnapshot(agentKey);
      setSnap(s);
      setError(null);
      // Seed inputs only if user hasn't typed
      if (bucketInput === '') setBucketInput(String(s.directive_state.bucket_size));
      if (refillInput === '') {
        setRefillInput((s.directive_state.refill_per_sec * 60).toFixed(2));
      }
    } catch (e) {
      setError(extractErr(e));
    }
  }, [agentKey, bucketInput, refillInput]);

  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, 5000);
    return () => window.clearInterval(id);
  }, [refresh]);

  const handleTierChange = async (tier: TierName, policy: TierPolicy) => {
    if (!agentKey) return;
    setBusy(true);
    try {
      const resp = await setTierPolicy(tier, policy, agentKey);
      // Mirror into local snap so the UI flips immediately.
      setSnap((prev) =>
        prev
          ? {
              ...prev,
              tier_policy: {
                ...prev.tier_policy,
                active_overrides: resp.active_overrides,
                effective: { ...prev.tier_policy.effective, [tier]: policy },
              },
            }
          : prev,
      );
    } catch (e) {
      setError(extractErr(e));
    } finally {
      setBusy(false);
    }
  };

  const handleRateApply = async () => {
    if (!agentKey) return;
    const bucket = Number(bucketInput);
    const refillPerMin = Number(refillInput);
    if (!Number.isFinite(bucket) || !Number.isFinite(refillPerMin)) {
      setError('bucket size and refill rate must be numbers');
      return;
    }
    setBusy(true);
    try {
      const state = await setRateConfig(
        {
          bucket_size: bucket,
          refill_per_sec: refillPerMin / 60,
        },
        agentKey,
      );
      setSnap((prev) => (prev ? { ...prev, directive_state: state } : prev));
      setError(null);
    } catch (e) {
      setError(extractErr(e));
    } finally {
      setBusy(false);
    }
  };

  if (!snap) {
    // Mobile-friendly fallback: paste-key input inline when auth is the
    // blocker. Avoids the right-sheet-covers-header-input chicken-and-egg
    // problem on narrow viewports.
    const needsKey = !agentKey && onAgentKeyChange;
    return (
      <div className="kg-controls-panel kg-controls-empty">
        {error ? <p className="kg-controls-error">{error}</p> : <p>Loading…</p>}
        {needsKey && (
          <form
            className="kg-controls-key-form"
            onSubmit={(e) => {
              e.preventDefault();
              const trimmed = pendingKey.trim();
              if (trimmed) onAgentKeyChange?.(trimmed);
            }}
          >
            <label className="kg-controls-hint">
              Paste your SAG bootstrap key (from{' '}
              <code>backend/.sag-bootstrap-key</code>):
            </label>
            <input
              type="password"
              className="kg-agent-key-input kg-controls-key-input"
              placeholder="agent key…"
              value={pendingKey}
              onChange={(e) => setPendingKey(e.target.value)}
              autoComplete="off"
            />
            <button
              type="submit"
              className="kg-controls-apply"
              disabled={!pendingKey.trim()}
            >
              Save & load
            </button>
          </form>
        )}
      </div>
    );
  }

  const filteredAudit = snap.recent_audit.filter((row) => {
    if (!auditFilter.trim()) return true;
    const q = auditFilter.toLowerCase();
    return (
      row.action.toLowerCase().includes(q) ||
      (row.agent_id ?? '').toLowerCase().includes(q) ||
      (row.target ?? '').toLowerCase().includes(q) ||
      (row.result ?? '').toLowerCase().includes(q)
    );
  });

  const pendingDirectives = snap.pending_commands.filter(
    (c) => c.command_type && (c as { kind?: string }).kind === 'ui_directive',
  ).length;
  const pendingMutations = snap.pending_commands.length - pendingDirectives;

  return (
    <div className="kg-controls-panel">
      {error && <p className="kg-controls-error">{error}</p>}

      <section className="kg-controls-section">
        <header className="kg-controls-section-header">
          <h3>Tier policy</h3>
          <span className="kg-controls-hint">
            Active profile: <code>{snap.profiles.active}</code>
          </span>
        </header>
        <ul className="kg-controls-tier-list">
          {(Object.keys(TIER_LABELS) as TierName[]).map((tier) => {
            const policy = snap.tier_policy.effective[tier];
            return (
              <li key={tier} className="kg-controls-tier-row">
                <div className="kg-controls-tier-info">
                  <strong>{TIER_LABELS[tier]}</strong>
                  <span className="kg-controls-hint">{TIER_HINTS[tier]}</span>
                </div>
                <div className="kg-controls-tier-toggle">
                  {(['auto', 'approve', 'block'] as TierPolicy[]).map((p) => (
                    <button
                      key={p}
                      type="button"
                      className={`kg-controls-toggle kg-controls-toggle--${p} ${policy === p ? 'is-active' : ''}`}
                      onClick={() => handleTierChange(tier, p)}
                      disabled={busy}
                      title={POLICY_HINT[p]}
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </li>
            );
          })}
        </ul>
      </section>

      <section className="kg-controls-section">
        <header className="kg-controls-section-header">
          <h3>Rate limit</h3>
          <span className="kg-controls-hint">
            {snap.directive_state.tokens.toFixed(1)} / {snap.directive_state.bucket_size} tokens
          </span>
        </header>
        <div className="kg-controls-rate-row">
          <label>
            <span>Burst size</span>
            <input
              type="number"
              value={bucketInput}
              onChange={(e) => setBucketInput(e.target.value)}
              min={1}
              max={200}
            />
          </label>
          <label>
            <span>Refill /min</span>
            <input
              type="number"
              value={refillInput}
              onChange={(e) => setRefillInput(e.target.value)}
              min={0}
              max={3600}
              step={0.5}
            />
          </label>
          <button
            type="button"
            className="kg-controls-apply"
            onClick={handleRateApply}
            disabled={busy}
          >
            Apply
          </button>
        </div>
      </section>

      <section className="kg-controls-section">
        <header className="kg-controls-section-header">
          <h3>Pending review</h3>
          <span className="kg-controls-hint">
            {pendingMutations} mutation{pendingMutations === 1 ? '' : 's'} ·{' '}
            {pendingDirectives} directive{pendingDirectives === 1 ? '' : 's'}
          </span>
        </header>
      </section>

      <section className="kg-controls-section">
        <header className="kg-controls-section-header">
          <h3>Agents</h3>
          <span className="kg-controls-hint">{snap.agents.length} registered</span>
        </header>
        <ul className="kg-controls-agent-list">
          {snap.agents.map((a) => (
            <li key={a.agent_id} className="kg-controls-agent">
              <div>
                <strong>{a.display_name}</strong>
                <span className="kg-controls-hint">
                  {' '}— {a.permission_tier} ·{' '}
                  {a.allowed_command_types.length} allowed
                </span>
              </div>
              {a.last_seen && (
                <span className="kg-controls-hint">
                  last: {a.last_seen.slice(11, 19)}
                </span>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section className="kg-controls-section">
        <header className="kg-controls-section-header">
          <h3>Recent audit</h3>
          <input
            type="text"
            placeholder="filter…"
            value={auditFilter}
            onChange={(e) => setAuditFilter(e.target.value)}
            className="kg-controls-audit-filter"
          />
        </header>
        <ul className="kg-controls-audit-list">
          {filteredAudit.slice(0, 40).map((row) => (
            <li
              key={row.id}
              className={`kg-controls-audit-row kg-controls-audit-row--${row.result ?? 'ok'}`}
            >
              <span className="kg-controls-audit-ts">
                {row.timestamp.slice(11, 19)}
              </span>
              <span className="kg-controls-audit-action">{row.action}</span>
              <span className="kg-controls-audit-target">{row.target ?? '—'}</span>
              <span className="kg-controls-audit-result">{row.result ?? '?'}</span>
            </li>
          ))}
          {filteredAudit.length === 0 && (
            <li className="kg-controls-hint">No audit entries match.</li>
          )}
        </ul>
      </section>
    </div>
  );
};

function extractErr(e: unknown): string {
  if (e && typeof e === 'object' && 'message' in e) {
    return String((e as { message: unknown }).message);
  }
  return String(e);
}

export default ClaudeControlsPanel;
