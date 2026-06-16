/**
 * WorkflowPicker — vertical list of discovered .nof.md files.
 *
 * Surfaces parse_error items as disabled rows with inline error message,
 * rather than hiding them. A broken file in the discovery root is data
 * the UI shows; silently dropping it would make the user wonder where
 * their workflow went. Same principle the backend uses for the
 * empty-discovery-root case (200 + message, not 404).
 *
 * Pure-presentational: parent owns fetch state and passes it in.
 */

import type { WorkflowItem } from "../api/types"

export interface WorkflowPickerProps {
  workflows: WorkflowItem[]
  selectedWorkflowId: string | null
  loading: boolean
  error: string | null
  rootHint?: string | null
  rootMessage?: string | null
  onSelect: (workflow: WorkflowItem) => void
}

export function WorkflowPicker({
  workflows,
  selectedWorkflowId,
  loading,
  error,
  rootHint,
  rootMessage,
  onSelect,
}: WorkflowPickerProps): React.ReactElement {
  if (loading) {
    return (
      <div style={containerStyle}>
        <div style={headerStyle}>Workflows</div>
        <div style={infoStyle}>Loading…</div>
      </div>
    )
  }
  if (error) {
    return (
      <div style={containerStyle}>
        <div style={headerStyle}>Workflows</div>
        <div style={{ ...infoStyle, color: "#f88" }}>Error: {error}</div>
      </div>
    )
  }
  if (workflows.length === 0) {
    return (
      <div style={containerStyle}>
        <div style={headerStyle}>Workflows</div>
        <div style={infoStyle}>
          {rootMessage ?? "No .nof.md files discovered."}
          {rootHint && (
            <div style={{ marginTop: 8, fontSize: 11, opacity: 0.7 }}>
              root: <code>{rootHint}</code>
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <div style={containerStyle}>
      <div style={headerStyle}>Workflows · {workflows.length}</div>
      <div style={{ overflowY: "auto", flex: 1 }}>
        {workflows.map((w) => {
          const isSelected = w.id === selectedWorkflowId
          const isBroken = w.parse_status === "parse_error"
          return (
            <button
              key={w.id}
              type="button"
              disabled={isBroken}
              onClick={() => onSelect(w)}
              style={{
                display: "block",
                width: "100%",
                textAlign: "left",
                background: isSelected ? "#2d2350" : "#1c1c1c",
                color: isBroken ? "#666" : isSelected ? "#fff" : "#ddd",
                border: "none",
                borderLeft: isSelected
                  ? "3px solid #a78bfa"
                  : "3px solid transparent",
                padding: "10px 12px",
                fontSize: 12,
                fontFamily: "system-ui, sans-serif",
                cursor: isBroken ? "not-allowed" : "pointer",
                opacity: isBroken ? 0.55 : 1,
              }}
            >
              <div style={{ fontWeight: 600, marginBottom: 2 }}>{w.name}</div>
              <div style={{ fontSize: 11, opacity: 0.65 }}>
                {isBroken
                  ? `parse_error · ${w.error ? w.error.slice(0, 80) : "unknown"}`
                  : `${w.node_count ?? 0} nodes · ${w.edge_count ?? 0} edges`}
              </div>
            </button>
          )
        })}
      </div>
      {rootHint && (
        <div style={{ ...infoStyle, borderTop: "1px solid #2a2a2a", fontSize: 10 }}>
          root: <code>{rootHint}</code>
        </div>
      )}
    </div>
  )
}

const containerStyle: React.CSSProperties = {
  display: "flex",
  flexDirection: "column",
  width: 240,
  height: "100%",
  background: "#141414",
  borderRight: "1px solid #2a2a2a",
}

const headerStyle: React.CSSProperties = {
  padding: "10px 12px",
  fontSize: 11,
  fontWeight: 700,
  textTransform: "uppercase",
  letterSpacing: 0.5,
  color: "#999",
  borderBottom: "1px solid #2a2a2a",
}

const infoStyle: React.CSSProperties = {
  padding: "16px 12px",
  fontSize: 12,
  color: "#aaa",
  lineHeight: 1.4,
}
