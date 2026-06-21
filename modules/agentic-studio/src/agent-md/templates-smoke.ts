/**
 * templates-smoke.ts — validate every day-one template parses + round-trips.
 *
 * Run via:
 *   cd hub && npx tsx ../modules/agentic-studio/src/agent-md/templates-smoke.ts
 *
 * For each of the 4 day-one templates:
 *   1. Parse it.
 *   2. Serialize it → parse the result → deep-equal frontmatter.
 *   3. Resolve every `ref:` and verify the target file parses too.
 */

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { AgentMdParseError, parse, serialize } from './index';

const __filename = fileURLToPath(import.meta.url);
const HERE = dirname(__filename);
const TEMPLATES_DIR = resolve(HERE, '../../templates');

const TEMPLATES = [
  'sag-event-notifier.agent.md',
  'code-implementer.agent.md',
  'rag-backed-domain-expert.agent.md',
  'multi-agent-coordinator.agent.md',
];

function deepEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (typeof a !== typeof b) return false;
  if (a === null || b === null) return a === b;
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return false;
    return a.every((x, i) => deepEqual(x, b[i]));
  }
  if (typeof a === 'object' && typeof b === 'object') {
    const ak = Object.keys(a as object).sort();
    const bk = Object.keys(b as object).sort();
    if (ak.length !== bk.length) return false;
    if (!ak.every((k, i) => k === bk[i])) return false;
    return ak.every((k) =>
      deepEqual(
        (a as Record<string, unknown>)[k],
        (b as Record<string, unknown>)[k],
      ),
    );
  }
  return false;
}

let failures = 0;
for (const fname of TEMPLATES) {
  const path = resolve(TEMPLATES_DIR, fname);
  try {
    const text = readFileSync(path, 'utf-8');
    const p1 = parse(text);
    const reserialized = serialize(p1, { includeMermaid: false });
    const p2 = parse(reserialized);
    if (!deepEqual(p1.frontmatter, p2.frontmatter)) {
      throw new Error('round-trip frontmatter mismatch');
    }

    // Resolve every ref and verify the target file parses
    const refs = (p1.frontmatter.graph.nodes ?? [])
      .map((n) => n.ref)
      .filter((r): r is string => typeof r === 'string');
    for (const r of refs) {
      // Only file-form refs are resolved day-one
      if (r.startsWith('mcp://') || r.startsWith('http')) continue;
      const refPath = resolve(dirname(path), r);
      try {
        const refText = readFileSync(refPath, 'utf-8');
        parse(refText);
      } catch (e) {
        throw new Error(`ref "${r}" failed to parse: ${e instanceof Error ? e.message : String(e)}`);
      }
    }

    const nodes = p1.frontmatter.graph.nodes.length;
    const edges = p1.frontmatter.graph.edges.length;
    // eslint-disable-next-line no-console
    console.log(`  PASS  ${fname}  (${nodes} nodes, ${edges} edges, ${refs.length} refs)`);
  } catch (e) {
    failures += 1;
    // eslint-disable-next-line no-console
    console.error(`  FAIL  ${fname}`);
    // eslint-disable-next-line no-console
    console.error(`        ${e instanceof Error ? e.message : String(e)}`);
    if (e instanceof AgentMdParseError) {
      // eslint-disable-next-line no-console
      console.error(`        (path: ${e.path}, line: ${e.line})`);
    }
  }
}

if (failures > 0) {
  // eslint-disable-next-line no-console
  console.error(`\n${failures} template(s) failed`);
  process.exit(1);
}
// eslint-disable-next-line no-console
console.log(`\nall ${TEMPLATES.length} day-one templates valid`);
process.exit(0);
