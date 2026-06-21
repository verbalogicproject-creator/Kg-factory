/**
 * serialize.ts — write a typed ParsedAgentMd back to .agent.md file text.
 *
 * Two emission modes:
 *
 * 1. **preserveSource: true** — use the CST Document captured at parse
 *    time. Comments, key order, and scalar styles survive. This is the
 *    correct path for "load → no edits → export" round trips: the output
 *    is byte-perfect modulo trailing whitespace normalization.
 *
 * 2. **preserveSource: false (default)** — rebuild the YAML from the
 *    typed Frontmatter using a declared field order. Comments and
 *    nontrivial scalar styles are lost. This is the right path when the
 *    editor has made structural edits to the graph and we want a clean
 *    representation.
 *
 * Mermaid block: regenerated from `graph:` on demand. NOT live-mirrored —
 * the mermaid in the source file is kept verbatim if regenerateMermaid is
 * false, and replaced if true. Default mirrors whether the file had one.
 */

import { Document, stringify as stringifyYaml } from 'yaml';
import type { Frontmatter, Graph, GraphNode, ParsedAgentMd } from './types';

export interface SerializeOptions {
  /** If true, use the CST Document captured at parse time to emit
   *  byte-perfect YAML (preserves comments, key order, scalar styles).
   *  Default false — uses the field-ordered rebuild path. */
  preserveSource?: boolean;
  /** If true (default), regenerate the mermaid block from the graph definition.
   *  If false, use parsed.mermaid verbatim (preserves user edits). */
  regenerateMermaid?: boolean;
  /** If false (default true), omit the mermaid block entirely from output. */
  includeMermaid?: boolean;
}

/** Render a graph as a mermaid `graph LR` block (string body only, no fences). */
export function renderMermaid(graph: Graph): string {
  const lines: string[] = [];
  const dir =
    graph.layout === 'dagre-TB'
      ? 'TB'
      : graph.layout === 'force'
        ? 'LR'
        : 'LR';
  lines.push(`graph ${dir}`);
  for (const n of graph.nodes) {
    const safeId = n.id.replace(/[^a-zA-Z0-9_]/g, '_');
    const label = (n.label ?? n.type).replace(/[\[\]"]/g, '');
    lines.push(`  ${safeId}["${label}"]`);
  }
  for (const e of graph.edges) {
    const from = e.from.replace(/[^a-zA-Z0-9_]/g, '_');
    const to = e.to.replace(/[^a-zA-Z0-9_]/g, '_');
    const arrow = e.animated ? '-.->|' : '-->|';
    const kindLabel = e.kind ?? '';
    if (kindLabel) {
      lines.push(`  ${from} ${arrow}${kindLabel}| ${to}`);
    } else {
      lines.push(`  ${from} --> ${to}`);
    }
  }
  return lines.join('\n');
}

/** Serialize a frontmatter object to YAML preserving field order. */
function serializeFrontmatter(fm: Frontmatter): string {
  // Field order matters for round-trip stability and readability.
  // We serialize the known fields in a declared order; any extra fields
  // ride at the end alphabetically (rare — schema forbids most unknowns,
  // but Claude-Code may add new tolerated fields over time).
  //
  // Ordering rationale:
  //  - Claude-Code identifier first (name) — easy scan.
  //  - OKF Layer 1 fields next (type, description, title, tags) — gives
  //    OKF-aware tooling the canonical block at the top.
  //  - Claude-Code optional fields (tools/model/color/effort/skills/resource/timestamp).
  //  - Our extension fields (graph_format, graph) at the bottom.
  const ordered: Record<string, unknown> = {};
  const FIELD_ORDER = [
    'name',
    'type',
    'description',
    'title',
    'tags',
    'tools',
    'model',
    'color',
    'effort',
    'skills',
    'resource',
    'timestamp',
    'graph_format',
    'graph',
  ];
  const fmRecord = fm as unknown as Record<string, unknown>;
  const seen = new Set<string>();
  for (const k of FIELD_ORDER) {
    if (k in fmRecord && fmRecord[k] !== undefined) {
      ordered[k] = fmRecord[k];
      seen.add(k);
    }
  }
  for (const k of Object.keys(fmRecord).sort()) {
    if (!seen.has(k)) ordered[k] = fmRecord[k];
  }

  // The `graph:` block is large; emit it with the same field ordering so
  // diffs stay small. Re-pack each node with declared key order.
  if (ordered.graph) {
    const g = ordered.graph as Graph;
    ordered.graph = {
      ...(g.layout !== undefined ? { layout: g.layout } : {}),
      nodes: g.nodes.map(orderNodeFields),
      edges: g.edges.map((e) => ({
        from: e.from,
        to: e.to,
        ...(e.kind !== undefined ? { kind: e.kind } : {}),
        ...(e.label !== undefined ? { label: e.label } : {}),
        ...(e.animated !== undefined ? { animated: e.animated } : {}),
      })),
    } as Graph;
  }

  return stringifyYaml(ordered, {
    indent: 2,
    lineWidth: 0,            // never wrap long strings
    minContentWidth: 0,
    defaultStringType: 'PLAIN',
    defaultKeyType: 'PLAIN',
  });
}

function orderNodeFields(n: GraphNode): GraphNode {
  // Pinned order: id, type, label, anchor, ref, position, then type-specific fields alphabetically.
  const out: Record<string, unknown> = {};
  const HEAD = ['id', 'type', 'label', 'anchor', 'ref', 'position'];
  const nRecord = n as Record<string, unknown>;
  for (const k of HEAD) {
    if (k in nRecord && nRecord[k] !== undefined) {
      out[k] = nRecord[k];
    }
  }
  for (const k of Object.keys(nRecord).sort()) {
    if (!HEAD.includes(k)) out[k] = nRecord[k];
  }
  return out as GraphNode;
}

/**
 * Serialize a parsed object back to .agent.md text.
 *
 * When `preserveSource: true` is passed AND parsed._document is present,
 * uses the CST Document to emit byte-perfect YAML (comments + key order
 * preserved). Otherwise rebuilds the YAML using the declared FIELD_ORDER.
 */
export function serialize(
  parsed: ParsedAgentMd,
  options: SerializeOptions = {},
): string {
  const includeMermaid = options.includeMermaid ?? parsed.mermaid !== null;
  const regenerate = options.regenerateMermaid ?? true;

  let yaml: string;
  if (options.preserveSource && parsed._document) {
    // CST path — emit from the original Document. Strips trailing newline
    // because we add explicit `---` delimiters below.
    const doc = parsed._document as Document;
    yaml = doc.toString({ lineWidth: 0 }).replace(/\n$/, '');
  } else {
    // Rebuild path — declared field order; comments lost.
    yaml = serializeFrontmatter(parsed.frontmatter).replace(/\n$/, '');
  }

  const body = parsed.body.replace(/\s+$/, '');

  const parts: string[] = ['---', yaml, '---', '', body];

  if (includeMermaid) {
    const mermaidContent = regenerate
      ? renderMermaid(parsed.frontmatter.graph)
      : (parsed.mermaid ?? renderMermaid(parsed.frontmatter.graph));
    parts.push('', '## Graph (auto-rendered)', '', '```mermaid', mermaidContent, '```');
  }

  return parts.join('\n') + '\n';
}
