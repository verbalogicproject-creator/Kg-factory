/**
 * smoke-test.ts — round-trip + invariants check for the agent-md parser.
 *
 * Run via:
 *   cd hub && npx tsx ../modules/agentic-studio/src/agent-md/smoke-test.ts
 * (or via the Node loader of your choice — this is a standalone script).
 *
 * Tests:
 *   1. parse(SAMPLE) returns a well-typed structure.
 *   2. serialize(parse(SAMPLE)) → parse-again returns deep-equal frontmatter.
 *   3. Missing required field → AgentMdParseError with a useful message.
 *   4. Cycle in edges → AgentMdParseError.
 *   5. Anchor mismatch → AgentMdParseError.
 *   6. Duplicate node id → AgentMdParseError.
 *
 * Day-one we don't yet have vitest in hub. This script exits with code 0
 * on success, 1 on any failure, and prints what passed/failed.
 */

import { AgentMdParseError, parse, serialize } from './index';

const SAMPLE = `---
name: code-implementer
description: Writes production-quality code from an approved spec.
tools:
  - Read
  - Write
  - Edit
  - Bash
model: sonnet
color: orange
effort: medium
graph_format: kg-factory/1.0
type: agent
graph:
  layout: dagre-LR
  nodes:
    - id: persona
      type: system-prompt
      anchor: "#role"
      label: Implementer Persona
    - id: tooling
      type: tool-set
      tools:
        - Read
        - Write
        - Edit
        - Bash
    - id: perms
      type: permissions
      allow_paths:
        - "src/**"
        - "tests/**"
      deny_paths:
        - ".env"
        - "secrets/**"
    - id: model
      type: model
      tier: sonnet
      effort: medium
    - id: gate
      type: validator
      command: "pytest -q"
      runs: post-action
      blocking: true
  edges:
    - from: tooling
      to: persona
      kind: equips
    - from: perms
      to: tooling
      kind: gates
    - from: persona
      to: model
      kind: configures
    - from: gate
      to: persona
      kind: post-condition
      animated: true
---

# Code Implementer {#role}

You are a code implementer in the NLKE-cascade system. Your job is to take an
approved plan and produce production-quality code.
`;

let failures = 0;

function pass(name: string): void {
  // eslint-disable-next-line no-console
  console.log(`  PASS  ${name}`);
}
function fail(name: string, err: unknown): void {
  failures += 1;
  // eslint-disable-next-line no-console
  console.error(`  FAIL  ${name}`);
  // eslint-disable-next-line no-console
  console.error(`        ${err instanceof Error ? err.message : String(err)}`);
}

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

// ── Test 1: parse a well-formed sample
try {
  const parsed = parse(SAMPLE);
  if (parsed.frontmatter.name !== 'code-implementer') {
    throw new Error(`name mismatch: ${parsed.frontmatter.name}`);
  }
  if (parsed.frontmatter.graph.nodes.length !== 5) {
    throw new Error(`expected 5 nodes, got ${parsed.frontmatter.graph.nodes.length}`);
  }
  if (parsed.frontmatter.graph.edges.length !== 4) {
    throw new Error(`expected 4 edges, got ${parsed.frontmatter.graph.edges.length}`);
  }
  pass('parse well-formed sample');
} catch (e) {
  fail('parse well-formed sample', e);
}

// ── Test 2: round-trip identity (parse → serialize → parse → deep-equal frontmatter)
try {
  const p1 = parse(SAMPLE);
  const text = serialize(p1, { includeMermaid: false });
  const p2 = parse(text);
  if (!deepEqual(p1.frontmatter, p2.frontmatter)) {
    // eslint-disable-next-line no-console
    console.error('frontmatter diff:');
    // eslint-disable-next-line no-console
    console.error('p1:', JSON.stringify(p1.frontmatter, null, 2).slice(0, 400));
    // eslint-disable-next-line no-console
    console.error('p2:', JSON.stringify(p2.frontmatter, null, 2).slice(0, 400));
    throw new Error('frontmatter not deep-equal after round trip');
  }
  pass('round-trip identity (frontmatter)');
} catch (e) {
  fail('round-trip identity (frontmatter)', e);
}

// ── Test 3: missing required field rejected
try {
  const BAD = SAMPLE.replace('name: code-implementer\n', '');
  try {
    parse(BAD);
    throw new Error('expected parse to throw, but it succeeded');
  } catch (e) {
    if (!(e instanceof AgentMdParseError)) throw e;
    if (!e.message.includes('schema')) throw new Error(`expected schema error, got: ${e.message}`);
  }
  pass('reject missing name');
} catch (e) {
  fail('reject missing name', e);
}

// ── Test 4: cycle in edges rejected
try {
  const CYCLE = SAMPLE.replace(
    '    - from: tooling\n      to: persona\n      kind: equips',
    '    - from: tooling\n      to: persona\n      kind: equips\n    - from: persona\n      to: tooling\n      kind: produces',
  );
  try {
    parse(CYCLE);
    throw new Error('expected cycle detection to throw');
  } catch (e) {
    if (!(e instanceof AgentMdParseError)) throw e;
    if (!e.message.includes('cycle')) throw new Error(`expected cycle error, got: ${e.message}`);
  }
  pass('reject cycle');
} catch (e) {
  fail('reject cycle', e);
}

// ── Test 5: anchor mismatch rejected
try {
  const BAD_ANCHOR = SAMPLE.replace('anchor: "#role"', 'anchor: "#missing-anchor"');
  try {
    parse(BAD_ANCHOR);
    throw new Error('expected anchor mismatch to throw');
  } catch (e) {
    if (!(e instanceof AgentMdParseError)) throw e;
    if (!e.message.includes('anchor')) throw new Error(`expected anchor error, got: ${e.message}`);
  }
  pass('reject anchor mismatch');
} catch (e) {
  fail('reject anchor mismatch', e);
}

// ── Test 6: duplicate node id rejected
try {
  const DUP = SAMPLE.replace(
    '    - id: tooling\n      type: tool-set',
    '    - id: persona\n      type: tool-set',
  );
  try {
    parse(DUP);
    throw new Error('expected duplicate id to throw');
  } catch (e) {
    if (!(e instanceof AgentMdParseError)) throw e;
    if (!e.message.includes('duplicate')) throw new Error(`expected duplicate id error, got: ${e.message}`);
  }
  pass('reject duplicate node id');
} catch (e) {
  fail('reject duplicate node id', e);
}

// ── Summary
if (failures > 0) {
  // eslint-disable-next-line no-console
  console.error(`\n${failures} test(s) failed`);
  process.exit(1);
}
// eslint-disable-next-line no-console
console.log('\nall agent-md smoke tests passed');
process.exit(0);
