/**
 * TemplatePicker — left-rail list of .agent.md templates + library entries.
 *
 * Mirrors WorkflowPicker's shape (Stage 5) — same flex column, monospace
 * IDs, hover/selected styling — so the visual grammar of the AgenticStudio
 * stays consistent across the two canvas modes.
 *
 * Two sections: "Templates" (day-one 4 agents) and "Library" (the 5 skill +
 * rag entries that templates ref into). Picking a library entry loads it
 * directly into the canvas; useful for editing primitives in isolation.
 */

import type { TemplateMeta } from "../api/templates"

export interface TemplatePickerProps {
  templates: TemplateMeta[]
  library: TemplateMeta[]
  selectedPath: string | null
  loading: boolean
  error: string | null
  onSelect: (entry: TemplateMeta) => void
}

const PANEL_WIDTH = 260

export function TemplatePicker({
  templates,
  library,
  selectedPath,
  loading,
  error,
  onSelect,
}: TemplatePickerProps): React.ReactElement {
  return (
    <div
      style={{
        width: PANEL_WIDTH,
        minWidth: PANEL_WIDTH,
        borderRight: "1px solid #2a2a2a",
        background: "#0a0a0a",
        color: "#ddd",
        fontFamily: "system-ui, sans-serif",
        fontSize: 13,
        overflowY: "auto",
        padding: "10px 0",
      }}
    >
      <SectionHeader label="Templates" count={templates.length} />
      {loading ? (
        <Empty>loading…</Empty>
      ) : error ? (
        <Empty tone="error">{error}</Empty>
      ) : templates.length === 0 ? (
        <Empty tone="muted">no templates discovered</Empty>
      ) : (
        templates.map((t) => (
          <Item
            key={t.path}
            entry={t}
            selected={selectedPath === t.path}
            onClick={() => onSelect(t)}
          />
        ))
      )}
      <SectionHeader label="Library" count={library.length} />
      {library.length === 0 ? (
        <Empty tone="muted">no library entries</Empty>
      ) : (
        library.map((t) => (
          <Item
            key={t.path}
            entry={t}
            selected={selectedPath === t.path}
            onClick={() => onSelect(t)}
          />
        ))
      )}
    </div>
  )
}

function SectionHeader({
  label,
  count,
}: {
  label: string
  count: number
}): React.ReactElement {
  return (
    <div
      style={{
        padding: "10px 14px 6px",
        fontSize: 11,
        textTransform: "uppercase",
        letterSpacing: 0.8,
        color: "#888",
      }}
    >
      {label} · <span style={{ color: "#555" }}>{count}</span>
    </div>
  )
}

function Item({
  entry,
  selected,
  onClick,
}: {
  entry: TemplateMeta
  selected: boolean
  onClick: () => void
}): React.ReactElement {
  const accentHue =
    entry.type === "agent"
      ? 30
      : entry.type === "skill"
        ? 200
        : entry.type === "rag"
          ? 165
          : 280
  return (
    <button
      type="button"
      onClick={onClick}
      style={{
        display: "block",
        width: "100%",
        textAlign: "left",
        background: selected ? "#1c1c1c" : "transparent",
        border: "none",
        borderLeft: selected
          ? `3px solid hsl(${accentHue}, 60%, 60%)`
          : "3px solid transparent",
        color: "#ddd",
        padding: "8px 14px",
        cursor: "pointer",
        fontFamily: "inherit",
        fontSize: 13,
      }}
      onMouseEnter={(e) => {
        if (!selected) e.currentTarget.style.background = "#141414"
      }}
      onMouseLeave={(e) => {
        if (!selected) e.currentTarget.style.background = "transparent"
      }}
    >
      <div style={{ fontWeight: 500 }}>{entry.name ?? entry.id}</div>
      <div style={{ fontSize: 10, opacity: 0.55, marginTop: 1 }}>
        {entry.type}
        {entry.color ? ` · ${entry.color}` : ""}
        {entry.model ? ` · ${entry.model}` : ""}
      </div>
    </button>
  )
}

function Empty({
  children,
  tone = "muted",
}: {
  children: React.ReactNode
  tone?: "muted" | "error"
}): React.ReactElement {
  return (
    <div
      style={{
        padding: "8px 14px",
        fontSize: 12,
        color: tone === "error" ? "#f88" : "#666",
      }}
    >
      {children}
    </div>
  )
}
