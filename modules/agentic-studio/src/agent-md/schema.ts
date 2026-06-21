/**
 * Runtime JSON Schema for .agent.md frontmatter validation.
 *
 * Mirrors docs/architecture/agent-md-format.schema.json. Kept inline (not
 * `import`-from-JSON) because:
 *   1. Vite's JSON imports work but coupling the source-of-truth schema to
 *      a TS bundle means the schema can be queried/extended at runtime.
 *   2. We want one schema artifact discoverable at the published doc path
 *      and one queryable from code — they reference the same canonical
 *      shape but live in different consumption surfaces.
 *
 * If the two ever drift, the JSON in docs/architecture is the canonical
 * spec; this TS module is the runtime mirror.
 *
 * Drift gate (T07): `npm run check-schema` (in hub/) deep-equals the two and
 * exits non-zero on mismatch. Wire into pre-commit / build pipeline when the
 * known T07.1 drift (default values + descriptions + $defs/TypeSpecificFields
 * allOf rule) is ported from canonical to this file.
 */

import Ajv2020 from 'ajv/dist/2020.js';
import type { ValidateFunction } from 'ajv';

// Canonical schema JSON — kept in sync with docs/architecture/agent-md-format.schema.json.
// Both files describe kg-factory/1.0.
export const AGENT_MD_SCHEMA = {
  $schema: 'https://json-schema.org/draft/2020-12/schema',
  $id: 'https://kg-factory.local/schemas/agent-md-format-1.0.json',
  title: '.agent.md frontmatter schema',
  type: 'object',
  required: ['name', 'description', 'type', 'graph_format', 'graph'],
  additionalProperties: true,
  properties: {
    name: { type: 'string', minLength: 1 },
    type: {
      enum: ['agent', 'skill', 'workflow', 'tool', 'rag', 'permissions', 'persona'],
    },
    description: { type: 'string', minLength: 1 },
    title: { type: 'string' },
    tags: { type: 'array', items: { type: 'string' } },
    resource: { type: 'string' },
    timestamp: { type: 'string' },
    tools: {
      oneOf: [
        { type: 'string' },
        { type: 'array', items: { type: 'string' } },
      ],
    },
    model: { type: 'string' },
    color: { type: 'string' },
    effort: { enum: ['minimal', 'low', 'medium', 'high'] },
    skills: { type: 'array', items: { type: 'string' } },
    graph_format: {
      type: 'string',
      pattern: '^kg-factory/1\\.[0-9]+$',
    },
    graph: { $ref: '#/$defs/Graph' },
  },
  $defs: {
    Graph: {
      type: 'object',
      required: ['nodes', 'edges'],
      additionalProperties: false,
      properties: {
        layout: { enum: ['dagre-LR', 'dagre-TB', 'force', 'manual'] },
        nodes: { type: 'array', items: { $ref: '#/$defs/Node' } },
        edges: { type: 'array', items: { $ref: '#/$defs/Edge' } },
      },
    },
    Node: {
      type: 'object',
      required: ['id', 'type'],
      additionalProperties: true,
      properties: {
        id: { type: 'string', minLength: 1, pattern: '^[a-zA-Z0-9_\\-]+$' },
        type: { $ref: '#/$defs/PrimitiveType' },
        label: { type: 'string' },
        position: {
          type: 'object',
          required: ['x', 'y'],
          properties: { x: { type: 'number' }, y: { type: 'number' } },
        },
        anchor: { type: 'string', pattern: '^#[a-zA-Z0-9_\\-]+$' },
        ref: { $ref: '#/$defs/Ref' },
      },
    },
    PrimitiveType: {
      enum: [
        'system-prompt',
        'custom-instructions',
        'skill',
        'workflow',
        'model',
        'tool-set',
        'tool',
        'rag',
        'memory',
        'permissions',
        'trigger',
        'output-sink',
        'validator',
        'hard-gate',
        'subagent-dispatch',
        'review-gate',
        'effort',
        'cost-ceiling',
      ],
    },
    Ref: {
      type: 'string',
      anyOf: [
        { pattern: '^(\\.\\./|\\./)[\\w\\-./]+\\.(agent|skill|workflow|tool|rag|permissions|persona)\\.md$' },
        { pattern: '^(\\.\\./|\\./)[\\w\\-./]+/$' },
        { pattern: '^(mcp|https?|gguf|file)://' },
      ],
    },
    Edge: {
      type: 'object',
      required: ['from', 'to'],
      additionalProperties: false,
      properties: {
        from: { type: 'string' },
        to: { type: 'string' },
        kind: {
          enum: [
            'equips', 'gates', 'configures', 'pre-condition', 'post-condition',
            'dispatches-to', 'produces', 'consumes', 'references',
          ],
        },
        label: { type: 'string' },
        animated: { type: 'boolean' },
      },
    },
  },
} as const;

let _validator: ValidateFunction | null = null;

/** Returns a memoized ajv validator for the agent-md frontmatter. */
export function getValidator(): ValidateFunction {
  if (_validator) return _validator;
  const ajv = new Ajv2020({ allErrors: true, strict: false });
  _validator = ajv.compile(AGENT_MD_SCHEMA);
  return _validator;
}
