/**
 * library-smoke.ts — validate every library entry parses against the schema.
 *
 * Run via:
 *   cd hub && npx tsx ../modules/agentic-studio/src/agent-md/library-smoke.ts
 *
 * Reads modules/agentic-studio/library/manifest.json, opens each entry's
 * ref file, parses it. Exits 0 on success, 1 on any parse failure.
 */

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parse, AgentMdParseError } from './index';

const __filename = fileURLToPath(import.meta.url);
const HERE = dirname(__filename);
// from modules/agentic-studio/src/agent-md/ → modules/agentic-studio/library/
const LIBRARY_DIR = resolve(HERE, '../../library');

interface ManifestEntry {
  id: string;
  kind: string;
  ref: string;
  label: string;
  description: string;
}
interface Manifest {
  manifest_version: string;
  entries: ManifestEntry[];
}

const manifestPath = resolve(LIBRARY_DIR, 'manifest.json');
const manifest = JSON.parse(readFileSync(manifestPath, 'utf-8')) as Manifest;

let failures = 0;
for (const entry of manifest.entries) {
  // ref is "./skills/foo.skill.md" — resolve relative to library/
  const fileRel = entry.ref.replace(/^\.\//, '');
  const filePath = resolve(LIBRARY_DIR, fileRel);
  try {
    const text = readFileSync(filePath, 'utf-8');
    const p = parse(text);
    if (p.frontmatter.type !== entry.kind) {
      throw new Error(`type mismatch: manifest says "${entry.kind}", file says "${p.frontmatter.type}"`);
    }
    if (p.frontmatter.name !== entry.id) {
      throw new Error(`name mismatch: manifest says "${entry.id}", file says "${p.frontmatter.name}"`);
    }
    // eslint-disable-next-line no-console
    console.log(`  PASS  ${entry.id} (${entry.kind})`);
  } catch (e) {
    failures += 1;
    // eslint-disable-next-line no-console
    console.error(`  FAIL  ${entry.id}`);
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
  console.error(`\n${failures} library entry/entries failed validation`);
  process.exit(1);
}
// eslint-disable-next-line no-console
console.log(`\nall ${manifest.entries.length} library entries valid`);
process.exit(0);
