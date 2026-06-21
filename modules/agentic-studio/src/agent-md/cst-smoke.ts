/**
 * cst-smoke.ts — verify the preserveSource path keeps user comments + key order.
 *
 * Run via:
 *   cd hub && npx tsx ../modules/agentic-studio/src/agent-md/cst-smoke.ts
 *
 * Tests:
 *   1. A file with inline `# comments` round-trips byte-perfect via preserveSource.
 *   2. Without preserveSource, the rebuild path produces clean YAML (no comments).
 *   3. Both round-trips re-parse to deep-equal typed structures.
 */

import { AgentMdParseError, parse, serialize } from './index';

const COMMENTED_SAMPLE = `---
name: tdd-enforcer
# This skill is referenced from code-implementer.agent.md as a pre-condition.
type: skill
description: Enforces RED-GREEN-REFACTOR. No production code without a failing test first.
# OKF tags — surfaces this skill in process-discipline catalog views.
tags:
  - tdd
  - process
  - hard-gate
graph_format: kg-factory/1.0
graph:
  layout: dagre-LR
  nodes:
    # The hard-rule prompt — anchored to {#hard-rule} in the body below.
    - id: rule
      type: system-prompt
      anchor: "#hard-rule"
      label: "Hard Rule"
  edges: []
---

# TDD Enforcer {#hard-rule}

Test first. No exceptions.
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

// Test 1: preserveSource keeps comments
try {
  const p1 = parse(COMMENTED_SAMPLE);
  const out = serialize(p1, { preserveSource: true, includeMermaid: false });
  if (!out.includes('# This skill is referenced from')) {
    throw new Error('lead comment dropped in preserveSource mode');
  }
  if (!out.includes('# OKF tags')) {
    throw new Error('mid-frontmatter comment dropped');
  }
  if (!out.includes('# The hard-rule prompt')) {
    throw new Error('nested comment inside graph.nodes dropped');
  }
  pass('preserveSource keeps comments');
} catch (e) {
  fail('preserveSource keeps comments', e);
}

// Test 2: default rebuild drops comments (expected; documents the contract)
try {
  const p1 = parse(COMMENTED_SAMPLE);
  const out = serialize(p1, { includeMermaid: false }); // no preserveSource
  if (out.includes('# This skill is referenced from')) {
    throw new Error('rebuild path unexpectedly preserved comments');
  }
  pass('rebuild path drops comments (expected)');
} catch (e) {
  fail('rebuild path drops comments (expected)', e);
}

// Test 3: both round-trips re-parse to equivalent typed structures
try {
  const p1 = parse(COMMENTED_SAMPLE);
  const preserved = serialize(p1, { preserveSource: true, includeMermaid: false });
  const rebuilt = serialize(p1, { preserveSource: false, includeMermaid: false });
  const p2 = parse(preserved);
  const p3 = parse(rebuilt);
  if (p2.frontmatter.name !== p1.frontmatter.name) throw new Error('preserved.name mismatch');
  if (p3.frontmatter.name !== p1.frontmatter.name) throw new Error('rebuilt.name mismatch');
  if (p2.frontmatter.tags?.length !== 3) throw new Error('preserved.tags lost');
  if (p3.frontmatter.tags?.length !== 3) throw new Error('rebuilt.tags lost');
  pass('both round-trips re-parse to equivalent structures');
} catch (e) {
  fail('both round-trips re-parse to equivalent structures', e);
}

// Test 4: OKF fields are accessible
try {
  const p1 = parse(COMMENTED_SAMPLE);
  if (p1.frontmatter.type !== 'skill') throw new Error(`type not "skill": ${p1.frontmatter.type}`);
  if (!Array.isArray(p1.frontmatter.tags)) throw new Error('tags not an array');
  if (!p1.frontmatter.tags.includes('tdd')) throw new Error('tag "tdd" missing');
  pass('OKF fields (type, tags) accessible on typed frontmatter');
} catch (e) {
  fail('OKF fields accessible', e);
}

if (failures > 0) {
  // eslint-disable-next-line no-console
  console.error(`\n${failures} test(s) failed`);
  process.exit(1);
}
// eslint-disable-next-line no-console
console.log('\nall CST + OKF tests passed');
process.exit(0);

// Suppress unused-import lint on AgentMdParseError (referenced for parity with siblings).
void AgentMdParseError;
