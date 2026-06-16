/**
 * ProjectPicker — vertical list of rag-projects with a selected highlight.
 *
 * Stage 4 minimum-viable: name, template, optional source/run counts. No
 * filtering or search; if the project list outgrows a single pane the
 * pattern can grow into search/sort later. Loading + error states are
 * surfaced inline.
 *
 * The picker doesn't fetch — the parent studio holds the fetched list
 * and passes it down. Keeps this component pure-presentational, which
 * matches node-studio's nodes/edges component shape.
 */

import type { ProjectListItem } from "../api/types"

export interface ProjectPickerProps {
  projects: ProjectListItem[]
  selectedProjectId: string | null
  loading: boolean
  error: string | null
  onSelect: (project: ProjectListItem) => void
}

export function ProjectPicker({
  projects,
  selectedProjectId,
  loading,
  error,
  onSelect,
}: ProjectPickerProps): React.ReactElement {
  if (loading) {
    return (
      <div style={containerStyle}>
        <div style={headerStyle}>Projects</div>
        <div style={infoStyle}>Loading…</div>
      </div>
    )
  }
  if (error) {
    return (
      <div style={containerStyle}>
        <div style={headerStyle}>Projects</div>
        <div style={{ ...infoStyle, color: "#f88" }}>Error: {error}</div>
      </div>
    )
  }
  if (projects.length === 0) {
    return (
      <div style={containerStyle}>
        <div style={headerStyle}>Projects</div>
        <div style={infoStyle}>
          No projects registered. Create one via /api/rag/projects or the legacy
          RAG Studio UI before this studio has anything to show.
        </div>
      </div>
    )
  }

  return (
    <div style={containerStyle}>
      <div style={headerStyle}>Projects · {projects.length}</div>
      <div style={{ overflowY: "auto", flex: 1 }}>
        {projects.map((p) => {
          const isSelected = p.id === selectedProjectId
          return (
            <button
              key={p.id}
              type="button"
              onClick={() => onSelect(p)}
              style={{
                display: "block",
                width: "100%",
                textAlign: "left",
                background: isSelected ? "#2d2350" : "#1c1c1c",
                color: isSelected ? "#fff" : "#ddd",
                border: "none",
                borderLeft: isSelected ? "3px solid #a78bfa" : "3px solid transparent",
                padding: "10px 12px",
                fontSize: 12,
                fontFamily: "system-ui, sans-serif",
                cursor: "pointer",
              }}
            >
              <div style={{ fontWeight: 600, marginBottom: 2 }}>{p.name}</div>
              <div style={{ fontSize: 11, opacity: 0.65 }}>
                {p.template ?? p.kind ?? "—"}
                {typeof p.run_count === "number" ? ` · ${p.run_count} run${p.run_count === 1 ? "" : "s"}` : ""}
                {typeof p.source_count === "number" ? ` · ${p.source_count} src` : ""}
              </div>
            </button>
          )
        })}
      </div>
    </div>
  )
}

const containerStyle: React.CSSProperties = {
  display: "flex",
  flexDirection: "column",
  width: 220,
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
