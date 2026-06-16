/**
 * AgentNode — custom React Flow node for a NOF WorkflowNode.
 *
 * Visual encoding:
 *   - color: NOF declares per-node color directly (purple/blue/green/amber,
 *     mapped to model class). We respect the field — no second-guessing
 *     the format spec — but provide a hash-derived fallback when missing.
 *   - label (name): bold first line.
 *   - agent + model: secondary line ("agent / model"), styled muted.
 *   - inputs / outputs counts: tiny badge so workflows with rich state
 *     contracts are scannable at a glance.
 *
 * Read-only in Stage 5; click → studio emits `node_clicked` SAG event.
 */

import { Handle, Position, type NodeProps } from "@xyflow/react"

export interface AgentNodeData extends Record<string, unknown> {
  name: string
  agent: string
  model: string
  color: string
  input_count: number
  output_count: number
}

const FALLBACK_HUE = 220

/**
 * NOF's declared color names → HSL hues. Unrecognized strings fall back
 * to a deterministic hash so the renderer never silently picks the same
 * default for two different colors.
 */
const COLOR_HUE: Record<string, number> = {
  purple: 270,
  violet: 270,
  blue: 220,
  green: 140,
  amber: 40,
  yellow: 50,
  red: 0,
  pink: 320,
  cyan: 180,
}

function hueForColor(color: string): number {
  const norm = (color || "").toLowerCase().trim()
  if (norm in COLOR_HUE) return COLOR_HUE[norm]
  if (!norm) return FALLBACK_HUE
  let h = 0
  for (let i = 0; i < norm.length; i++) {
    h = ((h << 5) - h + norm.charCodeAt(i)) | 0
  }
  return Math.abs(h) % 360
}

export function AgentNode({ data }: NodeProps): React.ReactElement {
  const d = (data ?? {}) as Partial<AgentNodeData>
  const name = String(d.name ?? "(unnamed)")
  const agent = String(d.agent ?? "")
  const model = String(d.model ?? "")
  const color = String(d.color ?? "blue")
  const inputCount = Number(d.input_count ?? 0)
  const outputCount = Number(d.output_count ?? 0)

  const hue = hueForColor(color)
  const bg = `hsl(${hue}, 55%, 22%)`
  const border = `hsl(${hue}, 70%, 55%)`

  return (
    <div
      style={{
        background: bg,
        color: "#f5f5f5",
        border: `2px solid ${border}`,
        borderRadius: 10,
        padding: "10px 14px",
        minWidth: 160,
        maxWidth: 240,
        fontSize: 13,
        fontFamily: "system-ui, sans-serif",
        boxShadow: "0 2px 10px rgba(0,0,0,0.35)",
      }}
    >
      <Handle type="target" position={Position.Top} style={{ opacity: 0 }} />
      <div style={{ fontWeight: 600, marginBottom: 2 }}>{name}</div>
      {(agent || model) && (
        <div style={{ fontSize: 11, opacity: 0.7 }}>
          {agent || "—"}
          {model ? ` · ${model}` : ""}
        </div>
      )}
      {(inputCount > 0 || outputCount > 0) && (
        <div
          style={{
            marginTop: 6,
            display: "flex",
            gap: 6,
            fontSize: 10,
            opacity: 0.6,
          }}
        >
          <span>in: {inputCount}</span>
          <span>out: {outputCount}</span>
        </div>
      )}
      <Handle type="source" position={Position.Bottom} style={{ opacity: 0 }} />
    </div>
  )
}
