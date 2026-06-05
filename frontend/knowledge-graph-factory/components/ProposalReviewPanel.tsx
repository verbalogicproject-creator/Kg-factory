/**
 * Stage 9 — Proposal Review Panel.
 *
 * The SAG safety boundary in UI form. Every /api/command POST from an
 * agent lands as a pending row (Stage 8); this panel is the user's only
 * way to approve or reject. Two data sources keep it correct:
 *   - REST poll on mount: GET /api/commands/pending seeds the list and
 *     recovers any events missed before the WebSocket attached.
 *   - WebSocket: live `command_proposed` envelopes append rows;
 *     `command_executed` and `command_rejected` envelopes remove them.
 *
 * UX:
 *   - Hidden entirely when no proposals are pending — zero visual cost
 *     during normal browsing.
 *   - Floating bottom-right dock the moment something arrives, with the
 *     pending count in the header so it's obvious at a glance.
 *   - Per-row note input, Approve/Reject buttons, last-error surface.
 *
 * Out of scope here (Stage 10+): inline diff preview of the proposed
 * mutation, batch approve/reject, undo of a recent approval.
 */

import React, { useCallback, useEffect, useState } from 'react';
import {
  approveCommand,
  fetchPendingCommands,
  rejectCommand,
} from '../services/apiClient';
import type { PendingCommand } from '../services/apiClient';
import { connectWebSocket, isEventEnvelope } from '../services/websocket';
import type { WebSocketMessage } from '../services/websocket';

interface ProposalReviewPanelProps {
  agentKey?: string;
  /** Stage 10a: controlled collapsed state so the dispatcher's
   * `open_review_dock` directive can expand the dock. */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}

interface RowState {
  busy: boolean;
  note: string;
  error: string | null;
}

const initialRow = (): RowState => ({ busy: false, note: '', error: null });

const ProposalReviewPanel: React.FC<ProposalReviewPanelProps> = ({
  agentKey,
  open,
  onOpenChange,
}) => {
  const [pending, setPending] = useState<PendingCommand[]>([]);
  const [rowState, setRowState] = useState<Record<number, RowState>>({});
  const [internalCollapsed, setInternalCollapsed] = useState(false);
  // Bridge controlled and uncontrolled. If `open` is provided we honor
  // it; otherwise we own the local collapsed state.
  const collapsed = open === undefined ? internalCollapsed : !open;
  const setCollapsed = (value: boolean) => {
    if (open === undefined) setInternalCollapsed(value);
    onOpenChange?.(!value);
  };

  const upsertRow = useCallback((cmd: PendingCommand) => {
    setPending((prev) => {
      if (prev.some((p) => p.command_id === cmd.command_id)) return prev;
      return [...prev, cmd].sort((a, b) => a.command_id - b.command_id);
    });
    setRowState((prev) =>
      prev[cmd.command_id] ? prev : { ...prev, [cmd.command_id]: initialRow() }
    );
  }, []);

  const removeRow = useCallback((commandId: number) => {
    setPending((prev) => prev.filter((p) => p.command_id !== commandId));
    setRowState((prev) => {
      const next = { ...prev };
      delete next[commandId];
      return next;
    });
  }, []);

  const setRow = useCallback(
    (commandId: number, patch: Partial<RowState>) =>
      setRowState((prev) => ({
        ...prev,
        [commandId]: { ...(prev[commandId] ?? initialRow()), ...patch },
      })),
    []
  );

  const refresh = useCallback(async () => {
    try {
      const resp = await fetchPendingCommands(agentKey);
      setPending(resp.commands.slice().sort((a, b) => a.command_id - b.command_id));
      setRowState((prev) => {
        const next: Record<number, RowState> = {};
        for (const c of resp.commands) next[c.command_id] = prev[c.command_id] ?? initialRow();
        return next;
      });
    } catch (err) {
      // Missing agentKey is the common case during early dev; surface
      // it once in console but don't blow up the UI — the panel just
      // stays empty until WS fills it.
      console.error('fetchPendingCommands failed', err);
    }
  }, [agentKey]);

  useEffect(() => {
    refresh();
    const ws = connectWebSocket((data: WebSocketMessage) => {
      if (!isEventEnvelope(data)) return;
      if (data.event_type === 'command_proposed') {
        const p = data.payload as Partial<PendingCommand> & {
          command_id?: number;
          command_type?: string;
        };
        if (typeof p.command_id !== 'number') return;
        upsertRow({
          command_id: p.command_id,
          command_type: p.command_type ?? 'unknown',
          node_id: p.node_id ?? null,
          edge_id: p.edge_id ?? null,
          updates: (p.updates as Record<string, unknown>) ?? {},
          reason: p.reason ?? null,
          timestamp: data.timestamp,
          agent_id: p.agent_id ?? null,
          active_profile: data.active_profile,
          proposal_event_id: data.event_id,
        });
      } else if (
        data.event_type === 'command_executed' ||
        data.event_type === 'command_rejected'
      ) {
        const p = data.payload as { command_id?: number };
        if (typeof p.command_id === 'number') removeRow(p.command_id);
      }
    });
    return () => ws.close();
  }, [refresh, upsertRow, removeRow]);

  const handleApprove = async (commandId: number) => {
    const note = rowState[commandId]?.note?.trim();
    setRow(commandId, { busy: true, error: null });
    try {
      await approveCommand(commandId, note || undefined);
      // WS command_executed envelope will remove the row; fallback in
      // case the envelope is lost or filtered: remove eagerly.
      removeRow(commandId);
    } catch (err) {
      setRow(commandId, { busy: false, error: errorMessage(err) });
    }
  };

  const handleReject = async (commandId: number) => {
    const note = rowState[commandId]?.note?.trim();
    setRow(commandId, { busy: true, error: null });
    try {
      await rejectCommand(commandId, note || undefined);
      removeRow(commandId);
    } catch (err) {
      setRow(commandId, { busy: false, error: errorMessage(err) });
    }
  };

  if (pending.length === 0) return null;

  return (
    <section className="kg-review-dock" aria-label="Pending command proposals">
      <header className="kg-review-dock-header">
        <h2>
          Pending proposals
          <span className="kg-review-count" aria-label={`${pending.length} pending`}>
            {pending.length}
          </span>
        </h2>
        <button
          type="button"
          className="kg-review-toggle"
          onClick={() => setCollapsed(!collapsed)}
          aria-expanded={!collapsed}
        >
          {collapsed ? 'Show' : 'Hide'}
        </button>
      </header>
      {!collapsed && (
        <ul className="kg-review-list">
          {pending.map((cmd) => {
            const state = rowState[cmd.command_id] ?? initialRow();
            const target = cmd.node_id ?? cmd.edge_id ?? '(new)';
            return (
              <li key={cmd.command_id} className="kg-review-row">
                <div className="kg-review-row-head">
                  <span className="kg-review-cmd-type">{cmd.command_type}</span>
                  <span className="kg-review-target">{target}</span>
                  {cmd.agent_id && (
                    <span className="kg-review-agent">{cmd.agent_id}</span>
                  )}
                </div>
                {cmd.reason && (
                  <p className="kg-review-reason">{cmd.reason}</p>
                )}
                {Object.keys(cmd.updates).length > 0 && (
                  <pre className="kg-review-updates" aria-label="proposed changes">
                    {JSON.stringify(cmd.updates, null, 2)}
                  </pre>
                )}
                <input
                  type="text"
                  className="kg-review-note"
                  placeholder="optional note"
                  value={state.note}
                  onChange={(e) =>
                    setRow(cmd.command_id, { note: e.target.value })
                  }
                  disabled={state.busy}
                />
                {state.error && (
                  <p className="kg-review-error" role="alert">
                    {state.error}
                  </p>
                )}
                <div className="kg-review-actions">
                  <button
                    type="button"
                    className="kg-review-approve"
                    onClick={() => handleApprove(cmd.command_id)}
                    disabled={state.busy}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    className="kg-review-reject"
                    onClick={() => handleReject(cmd.command_id)}
                    disabled={state.busy}
                  >
                    Reject
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
};

function errorMessage(err: unknown): string {
  if (err && typeof err === 'object' && 'message' in err) {
    return String((err as { message: unknown }).message);
  }
  return String(err);
}

export default ProposalReviewPanel;
