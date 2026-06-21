/**
 * agent-md — parser + serializer for the .agent.md / .skill.md / etc. format.
 *
 * Public surface:
 *   parse(text)                → ParsedAgentMd
 *   serialize(parsed, options) → string
 *   renderMermaid(graph)       → string
 *   AGENT_MD_SCHEMA            → the JSON Schema (also at docs/architecture/agent-md-format.schema.json)
 *   AgentMdParseError          → typed error class
 *
 * Spec: docs/architecture/agent-md-format.md
 */

export { parse, validateAnchors } from './parse';
export { serialize, renderMermaid } from './serialize';
export { AGENT_MD_SCHEMA, getValidator } from './schema';
export { AgentMdParseError } from './types';
export type {
  ArtifactKind,
  ClaudeCodeFrontmatter,
  EdgeKind,
  EffortLevel,
  Frontmatter,
  Graph,
  GraphEdge,
  GraphLayout,
  GraphNode,
  ModelTier,
  ParsedAgentMd,
  Position,
  PrimitiveType,
  Ref,
} from './types';
