/**
 * parse.ts — read a .agent.md file text → typed ParsedAgentMd.
 *
 * Splits frontmatter (YAML between two `---` lines) from body. Parses the
 * YAML with the `yaml` package. Validates the frontmatter against the
 * declared JSON Schema (schema.ts). Extracts the trailing mermaid block
 * (if present) from the body so round-trip serialization can preserve it
 * separately from the system-prompt content.
 *
 * Beyond schema validation, this function ALSO performs three integrity
 * checks the schema can't express:
 *   1. Node `id` uniqueness within the graph.
 *   2. Edge `from`/`to` references valid node ids (no dangling).
 *   3. No cycles in the edge graph (DAG enforcement).
 *
 * Anchor existence (anchor: "#foo" matches a {#foo} marker in body) is
 * checked separately via `validateAnchors()` since it requires the body —
 * the schema validates only the frontmatter.
 */

import { parseDocument } from 'yaml';
import type { Document } from 'yaml';
import { AgentMdParseError } from './types';
import type { Frontmatter, ParsedAgentMd } from './types';
import { getValidator } from './schema';

const FRONTMATTER_DELIM = /^---\s*$/;
const MERMAID_BLOCK_RE =
  /\n(?:## Graph[^\n]*\n+)?```mermaid\n([\s\S]*?)\n```\s*$/;

// T05 — hard cap on node count to prevent O(N²) blowup in cycle detection +
// to reject adversarial / malformed templates before they hit any parser
// pathology. 200 is well above any realistic agent graph (formalization §2
// caps practical width at ~50, depth at ~5; total ≤ 250 across all sub-graphs).
const MAX_NODES = 200;

/** Split file text into {frontmatter_text, body_text}. */
function splitFrontmatter(text: string): { yaml: string; body: string } {
  const lines = text.split('\n');
  if (lines.length < 3 || !FRONTMATTER_DELIM.test(lines[0])) {
    throw new AgentMdParseError(
      '<file>',
      1,
      'file does not begin with `---` (frontmatter delimiter missing)',
    );
  }
  let closeIdx = -1;
  for (let i = 1; i < lines.length; i += 1) {
    if (FRONTMATTER_DELIM.test(lines[i])) {
      closeIdx = i;
      break;
    }
  }
  if (closeIdx === -1) {
    throw new AgentMdParseError(
      '<file>',
      null,
      'frontmatter delimiter never closed — expected a second `---` line',
    );
  }
  const yaml = lines.slice(1, closeIdx).join('\n');
  const body = lines.slice(closeIdx + 1).join('\n');
  return { yaml, body };
}

/** Extract the trailing mermaid block from the body, if present. */
function extractMermaid(body: string): { body: string; mermaid: string | null } {
  const m = body.match(MERMAID_BLOCK_RE);
  if (!m) return { body, mermaid: null };
  const mermaid = m[1];
  // Strip the matched region from the body (preserve all leading content)
  const start = body.lastIndexOf(m[0]);
  const cleaned = body.slice(0, start).replace(/\s+$/, '');
  return { body: cleaned, mermaid };
}

/** Verify nodes have unique ids; edges reference valid nodes; graph is a DAG. */
function validateGraphIntegrity(fm: Frontmatter): void {
  const nodes = fm.graph.nodes ?? [];
  const edges = fm.graph.edges ?? [];

  // T05 — node count cap. Reject pathological / adversarial templates before
  // they reach the cycle detector (which used to be O(N²) memory via path-
  // array copy + risked V8 stack overflow on chains > ~8000 nodes).
  if (nodes.length > MAX_NODES) {
    throw new AgentMdParseError(
      `graph.nodes`,
      null,
      `too_many_nodes: ${nodes.length} exceeds MAX_NODES (${MAX_NODES})`,
    );
  }

  // Uniqueness
  const seen = new Set<string>();
  for (const n of nodes) {
    if (seen.has(n.id)) {
      throw new AgentMdParseError(
        `graph.nodes[].id`,
        null,
        `duplicate node id "${n.id}"`,
      );
    }
    seen.add(n.id);
  }

  // Dangling references
  for (const e of edges) {
    if (!seen.has(e.from)) {
      throw new AgentMdParseError(
        `graph.edges[].from`,
        null,
        `edge.from references unknown node id "${e.from}"`,
      );
    }
    if (!seen.has(e.to)) {
      throw new AgentMdParseError(
        `graph.edges[].to`,
        null,
        `edge.to references unknown node id "${e.to}"`,
      );
    }
  }

  // T05 — Cycle detection via iterative Kahn's topo-sort.
  // O(V+E) time, O(V) space, ZERO JS stack frame growth.
  // Replaces the prior recursive DFS that risked RangeError (stack overflow)
  // on V8/Hermes WebView for chains > ~8000 nodes AND was O(N²) memory via
  // `[...path, next]` array copy at each recursion frame. See plan §T05.
  const adj = new Map<string, string[]>();
  const inDegree = new Map<string, number>();
  for (const n of nodes) {
    adj.set(n.id, []);
    inDegree.set(n.id, 0);
  }
  for (const e of edges) {
    adj.get(e.from)!.push(e.to);
    inDegree.set(e.to, (inDegree.get(e.to) ?? 0) + 1);
  }

  // Seed queue with nodes that have no incoming edges (topo-sort start points)
  const queue: string[] = [];
  for (const [id, deg] of inDegree) {
    if (deg === 0) queue.push(id);
  }

  let processed = 0;
  while (queue.length > 0) {
    const id = queue.shift()!;
    processed += 1;
    for (const next of adj.get(id) ?? []) {
      const newDeg = (inDegree.get(next) ?? 0) - 1;
      inDegree.set(next, newDeg);
      if (newDeg === 0) queue.push(next);
    }
  }

  // If any node wasn't processed, it's stuck in a cycle. Walk forward from
  // any unprocessed node via residual adj to produce a representative cycle.
  if (processed < nodes.length) {
    const start = nodes.find((n) => (inDegree.get(n.id) ?? 0) > 0)!.id;
    const path: string[] = [start];
    const onPath = new Set<string>([start]);
    let cur = start;
    // Bounded by node count — guaranteed to terminate (revisit or dead-end)
    while (path.length <= nodes.length) {
      const next = (adj.get(cur) ?? []).find(
        (n) => (inDegree.get(n) ?? 0) > 0,
      );
      if (next === undefined) break;
      path.push(next);
      if (onPath.has(next)) break;
      onPath.add(next);
      cur = next;
    }
    throw new AgentMdParseError(
      `graph.edges`,
      null,
      `cycle detected: ${path.join(' -> ')}`,
    );
  }
}

/** Validate that every `anchor:` in the graph resolves to a `{#id}` in the body. */
export function validateAnchors(fm: Frontmatter, body: string): void {
  const anchors = new Set<string>();
  const re = /\{#([a-zA-Z0-9_\-]+)\}/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(body)) !== null) anchors.add(m[1]);

  for (const n of fm.graph.nodes ?? []) {
    if (n.anchor) {
      const id = n.anchor.slice(1); // drop leading "#"
      if (!anchors.has(id)) {
        throw new AgentMdParseError(
          `graph.nodes[id=${n.id}].anchor`,
          null,
          `anchor "${n.anchor}" not found in markdown body — no \`{#${id}}\` marker`,
        );
      }
    }
  }
}

/**
 * Parse a .agent.md file text into a typed object.
 * Throws AgentMdParseError on any schema, structural, or integrity failure.
 *
 * Uses parseDocument (CST mode) so that unmodified files can be re-emitted
 * byte-perfect via serialize(..., { preserveSource: true }) — comments and
 * key order survive the round trip. The `_document` field on the return
 * carries the Document for serialize to use; consumers can ignore it.
 */
export function parse(text: string): ParsedAgentMd {
  const { yaml, body: rawBody } = splitFrontmatter(text);

  let doc: Document;
  try {
    doc = parseDocument(yaml, { prettyErrors: true });
  } catch (e) {
    throw new AgentMdParseError(
      'frontmatter',
      null,
      `YAML parse failed: ${e instanceof Error ? e.message : String(e)}`,
    );
  }
  if (doc.errors.length > 0) {
    const err = doc.errors[0];
    throw new AgentMdParseError(
      'frontmatter',
      err.linePos?.[0]?.line ?? null,
      `YAML parse: ${err.message}`,
    );
  }
  // .toJS({ maxAliasCount: -1 }) returns the typed plain-object view used
  // for schema validation and editor consumption. The Document itself is
  // preserved on the returned ParsedAgentMd._document field for round-trip.
  const fm = doc.toJS({ maxAliasCount: -1 }) as unknown;

  // Schema validation (Layer 1 + Layer 2 fields)
  const validate = getValidator();
  const ok = validate(fm);
  if (!ok) {
    const errs = validate.errors ?? [];
    const summary = errs
      .map((err) => `${err.instancePath || '<root>'} ${err.message}`)
      .slice(0, 5)
      .join('; ');
    throw new AgentMdParseError('frontmatter', null, `schema: ${summary}`);
  }

  const typed = fm as Frontmatter;

  // Integrity (Layer 2)
  validateGraphIntegrity(typed);

  // Body + mermaid extraction (Layer 3)
  const { body, mermaid } = extractMermaid(rawBody);

  // Anchor validation (Layer 2 ↔ Layer 3)
  validateAnchors(typed, body);

  return {
    frontmatter: typed,
    body,
    mermaid,
    raw: text,
    _document: doc,
  };
}
