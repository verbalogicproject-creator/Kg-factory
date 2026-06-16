/**
 * EntityNode — custom React Flow node renderer for a KG entity.
 *
 * Visual encoding:
 *   - type → color (deterministic hash → hue)
 *   - confidence → opacity (0.4 baseline + 0.6 * confidence)
 *   - degree (relation count) → border emphasis (computed upstream and
 *     passed as data.degree if used; not required for Stage 4)
 *
 * No editing in Stage 4 — `nodesDraggable={false}` on the canvas is the
 * intended posture. Click → fires the studio's `node_clicked` SAG event.
 */

import { Handle, Position, type NodeProps } from "@xyflow/react"

export interface EntityNodeData extends Record<string, unknown> {
  label: string
  type: string
  confidence: number
}

const TYPE_HUE_FALLBACK = 200 // calm blue when type missing

/**
 * Deterministic color from entity type string. Same type → same hue across
 * sessions / projects, so the user builds intuition over time.
 */
function hueForType(type: string): number {
  if (!type) return TYPE_HUE_FALLBACK
  let h = 0
  for (let i = 0; i < type.length; i++) {
    h = ((h << 5) - h + type.charCodeAt(i)) | 0
  }
  return Math.abs(h) % 360
}

export function EntityNode({ data }: NodeProps): React.ReactElement {
  const d = (data ?? {}) as Partial<EntityNodeData>
  const label = String(d.label ?? "")
  const type = String(d.type ?? "Concept")
  const confidence = Math.max(0, Math.min(1, Number(d.confidence ?? 0.5)))

  const hue = hueForType(type)
  const opacity = 0.4 + 0.6 * confidence
  const bg = `hsl(${hue}, 60%, 24%)`
  const border = `hsl(${hue}, 75%, 55%)`

  return (
    <div
      style={{
        background: bg,
        color: "#f5f5f5",
        border: `2px solid ${border}`,
        borderRadius: 10,
        padding: "10px 14px",
        minWidth: 140,
        maxWidth: 220,
        fontSize: 13,
        fontFamily: "system-ui, sans-serif",
        opacity,
        boxShadow: "0 2px 10px rgba(0,0,0,0.35)",
      }}
    >
      <Handle type="target" position={Position.Top} style={{ opacity: 0 }} />
      <div style={{ fontWeight: 600, marginBottom: 2 }}>{label}</div>
      <div style={{ fontSize: 11, opacity: 0.7 }}>
        {type} · {(confidence * 100).toFixed(0)}%
      </div>
      <Handle type="source" position={Position.Bottom} style={{ opacity: 0 }} />
    </div>
  )
}
