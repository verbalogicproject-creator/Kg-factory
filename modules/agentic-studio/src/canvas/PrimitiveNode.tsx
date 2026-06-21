/**
 * PrimitiveNode — custom React Flow node for a primitive in a .agent.md graph.
 *
 * Visual encoding (Cycle 5.5):
 *   - Each of the 18 primitive types gets its own HSL hue so the canvas is
 *     scannable at a glance — "this big blue blob is the system-prompt;
 *     the green chains are skills."
 *   - The label is the node's `label` field (or the type name as fallback).
 *   - A small badge in the corner shows the primitive type abbreviated.
 *   - If the node has a `ref:` field, a chevron indicates "double-click to drill in."
 *
 * Owned color palette lives in PRIMITIVE_HUE below. This is intentionally a
 * design decision the project author makes once and we propagate consistently
 * — see comment on PRIMITIVE_HUE.
 *
 * Read-only at the canvas level: clicks fire SAG events (node_clicked /
 * subgraph_entered), but the rendering itself doesn't mutate state.
 */

import { Handle, Position, type NodeProps } from "@xyflow/react"

export interface PrimitiveNodeData extends Record<string, unknown> {
  /** The primitive type — one of the 18 declared in the format spec. */
  type: string
  /** Display label (falls back to type name). */
  label: string
  /** If present, double-click drills into the ref'd sub-graph. */
  ref?: string
  /** True if this node is currently the drill-into target (highlight). */
  highlighted?: boolean
}

/**
 * PRIMITIVE_HUE — HSL hue (0-359) per primitive type. The author of this
 * project (Eyal) is encouraged to tune this map; the visual identity of
 * the editor depends on it being coherent rather than arbitrary.
 *
 * Design intent (current default):
 *   - Content primitives (the "what the agent says")            → blues
 *   - Resource primitives (model/tool/rag/memory — "what it uses") → greens
 *   - Boundary primitives (permissions/trigger/sink — "borders")  → ambers
 *   - Process primitives (validator/gate/dispatch — "control")    → violets
 *   - Tuning primitives (effort/cost-ceiling)                    → grays
 *
 * Cross-category families share a hue range (e.g. all content is in
 * 200-240) so the user sees "this side of the graph is about content,
 * that side is about boundaries" at a glance, without reading labels.
 */
export const PRIMITIVE_HUE: Record<string, number> = {
  // Content primitives — blues
  "system-prompt": 220,
  "custom-instructions": 210,
  skill: 200,
  workflow: 240,

  // Resource primitives — greens
  model: 140,
  "tool-set": 150,
  tool: 155,
  rag: 165,
  memory: 175,

  // Boundary primitives — ambers
  permissions: 40,
  trigger: 30,
  "output-sink": 50,

  // Process primitives — violets
  validator: 280,
  "hard-gate": 290,
  "subagent-dispatch": 270,
  "review-gate": 300,

  // Tuning primitives — grays (low saturation handled below)
  effort: 0,
  "cost-ceiling": 0,
}

const FALLBACK_HUE = 220

/** Saturation per category — tuning gets near-zero so it reads "muted." */
function saturationFor(type: string): number {
  if (type === "effort" || type === "cost-ceiling") return 10
  return 55
}

/** Short abbreviation for the corner badge. */
function abbrev(type: string): string {
  const map: Record<string, string> = {
    "system-prompt": "SYS",
    "custom-instructions": "CI",
    skill: "SK",
    workflow: "WF",
    model: "M",
    "tool-set": "TS",
    tool: "T",
    rag: "RAG",
    memory: "MEM",
    permissions: "P",
    trigger: "TRG",
    "output-sink": "OUT",
    validator: "V",
    "hard-gate": "HG",
    "subagent-dispatch": "DISP",
    "review-gate": "RG",
    effort: "EF",
    "cost-ceiling": "$",
  }
  return map[type] ?? type.slice(0, 3).toUpperCase()
}

export function PrimitiveNode({ data }: NodeProps): React.ReactElement {
  const d = (data ?? {}) as Partial<PrimitiveNodeData>
  const type = String(d.type ?? "system-prompt")
  const label = String(d.label ?? type)
  const ref = typeof d.ref === "string" ? d.ref : null
  const highlighted = d.highlighted === true

  const hue = PRIMITIVE_HUE[type] ?? FALLBACK_HUE
  const sat = saturationFor(type)
  const bg = `hsl(${hue}, ${sat}%, 22%)`
  const border = highlighted
    ? `hsl(${hue}, ${Math.min(sat + 30, 90)}%, 70%)`
    : `hsl(${hue}, ${Math.min(sat + 15, 80)}%, 55%)`
  const badgeBg = `hsl(${hue}, ${Math.min(sat + 20, 80)}%, 35%)`

  return (
    <div
      style={{
        background: bg,
        color: "#f5f5f5",
        border: `2px solid ${border}`,
        borderRadius: 10,
        padding: "10px 14px",
        minWidth: 150,
        maxWidth: 220,
        fontSize: 13,
        fontFamily: "system-ui, sans-serif",
        boxShadow: highlighted
          ? `0 0 18px ${border}80`
          : "0 2px 10px rgba(0,0,0,0.35)",
        position: "relative",
        cursor: ref ? "pointer" : "default",
      }}
      title={ref ? `Double-click to drill into ${ref}` : type}
    >
      <Handle type="target" position={Position.Top} style={{ opacity: 0 }} />
      <div
        style={{
          position: "absolute",
          top: -8,
          left: 10,
          background: badgeBg,
          color: "#fff",
          fontSize: 9,
          fontWeight: 700,
          padding: "2px 6px",
          borderRadius: 6,
          letterSpacing: 0.5,
        }}
      >
        {abbrev(type)}
      </div>
      <div style={{ fontWeight: 600, marginBottom: 2 }}>{label}</div>
      <div style={{ fontSize: 10, opacity: 0.6 }}>{type}</div>
      {ref && (
        <div
          style={{
            position: "absolute",
            bottom: 4,
            right: 8,
            fontSize: 14,
            opacity: 0.7,
            lineHeight: 1,
          }}
        >
          ⌄
        </div>
      )}
      <Handle type="source" position={Position.Bottom} style={{ opacity: 0 }} />
    </div>
  )
}
