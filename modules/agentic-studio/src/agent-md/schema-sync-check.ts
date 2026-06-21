/**
 * Schema-sync CI gate (T07 — recursive-graph v0.1.1).
 *
 * Asserts that the TS mirror `AGENT_MD_SCHEMA` (schema.ts) deep-equals the
 * canonical JSON spec (docs/architecture/agent-md-format.schema.json).
 *
 * Background: schema.ts used to carry a comment claiming "parse.ts loads
 * the canonical JSON at build time via Vite's ?raw import to assert they
 * match" — false; no such code existed. Red Team flagged: any future field
 * addition to one side that misses the other silently splits the validators.
 *
 * Run:
 *   cd ~/kg-factory/hub && npm run check-schema
 *   OR
 *   cd ~/kg-factory && npx tsx modules/agentic-studio/src/agent-md/schema-sync-check.ts
 *
 * Exits non-zero on drift with a structured diff. Exits 0 silently when in sync.
 */
import { readFileSync } from 'node:fs';
import { strict as assert } from 'node:assert';
import { AGENT_MD_SCHEMA } from './schema';

const canonicalPath = new URL(
  '../../../../docs/architecture/agent-md-format.schema.json',
  import.meta.url,
).pathname;

const canonical = JSON.parse(readFileSync(canonicalPath, 'utf-8'));

try {
  assert.deepStrictEqual(canonical, AGENT_MD_SCHEMA);
  console.log(`schema sync OK — canonical (${canonicalPath}) matches AGENT_MD_SCHEMA`);
  process.exit(0);
} catch (err) {
  console.error('SCHEMA DRIFT DETECTED');
  console.error(`canonical: ${canonicalPath}`);
  console.error('mirror:    modules/agentic-studio/src/agent-md/schema.ts AGENT_MD_SCHEMA');
  console.error('');
  if (err instanceof Error) {
    console.error(err.message);
  }
  console.error('');
  console.error('Fix: make both equal, OR bump format_version on both and update both.');
  console.error('The canonical JSON is the spec; schema.ts is the runtime mirror.');
  process.exit(1);
}
