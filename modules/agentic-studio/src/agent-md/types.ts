/**
 * Types for the .agent.md / .skill.md / .workflow.md / .tool.md / .rag.md /
 * .permissions.md / .persona.md format.
 *
 * Spec: docs/architecture/agent-md-format.md (kg-factory/1.0)
 * Schema: docs/architecture/agent-md-format.schema.json
 *
 * Three layers:
 *   1. Claude-Code-compatible frontmatter fields (name, description, tools, ...)
 *   2. Graph editor extension (graph_format, kind, graph: {...})
 *   3. Markdown body (system prompt content; ignored by this parser)
 */

/** File-level kind — what this artifact represents. */
export type ArtifactKind =
  | 'agent'
  | 'skill'
  | 'workflow'
  | 'tool'
  | 'rag'
  | 'permissions'
  | 'persona';

/** The 18 primitive node types declared in the format spec. */
export type PrimitiveType =
  | 'system-prompt'
  | 'custom-instructions'
  | 'skill'
  | 'workflow'
  | 'model'
  | 'tool-set'
  | 'tool'
  | 'rag'
  | 'memory'
  | 'permissions'
  | 'trigger'
  | 'output-sink'
  | 'validator'
  | 'hard-gate'
  | 'subagent-dispatch'
  | 'review-gate'
  | 'effort'
  | 'cost-ceiling';

export type EdgeKind =
  | 'equips'
  | 'gates'
  | 'configures'
  | 'pre-condition'
  | 'post-condition'
  | 'dispatches-to'
  | 'produces'
  | 'consumes'
  | 'references';

export type GraphLayout = 'dagre-LR' | 'dagre-TB' | 'force' | 'manual';

export type EffortLevel = 'minimal' | 'low' | 'medium' | 'high';

export type ModelTier =
  | 'haiku'
  | 'sonnet'
  | 'opus'
  | 'gemini-flash'
  | 'gemini-pro'
  | 'webllm'
  | 'gguf';

/** Polymorphic reference: file, directory bundle, or external scheme://. */
export type Ref = string;

/** Position hint for layout: manual. */
export interface Position {
  x: number;
  y: number;
}

/** A graph node. Type-specific fields are unknown to this union (use type
 *  narrowing on `type` field to access them). */
export interface GraphNode {
  id: string;
  type: PrimitiveType;
  label?: string;
  position?: Position;
  anchor?: string;
  ref?: Ref;
  /** Type-specific fields. Loosely typed at this layer; the schema validates them. */
  [key: string]: unknown;
}

export interface GraphEdge {
  from: string;
  to: string;
  kind?: EdgeKind;
  label?: string;
  animated?: boolean;
}

export interface Graph {
  layout?: GraphLayout;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

/** The Claude-Code-compatible frontmatter fields. */
export interface ClaudeCodeFrontmatter {
  name: string;
  description: string;
  tools?: string | string[];
  model?: string;
  color?: string;
  effort?: EffortLevel;
  skills?: string[];
}

/** OKF (Open Knowledge Format v0.1, Google Cloud, 2026-06-12) optional fields.
 *  Layer 1 alignment so files validate as OKF-readable. `type` is shared between
 *  the OKF spec and our format — declared on Frontmatter below since it's required. */
export interface OkfOptionalFields {
  /** OKF human-readable title (often a Title-Cased version of `name`). */
  title?: string;
  /** OKF tags — free-form labels for catalog navigation. */
  tags?: string[];
  /** OKF resource URI — canonical-source pointer. Distinct from graph-node refs. */
  resource?: string;
  /** OKF timestamp — ISO 8601, when this artifact was authored or meaningfully changed. */
  timestamp?: string;
}

/** Full frontmatter — Claude-Code fields + OKF fields + graph extension. */
export interface Frontmatter extends ClaudeCodeFrontmatter, OkfOptionalFields {
  /** OKF-aligned artifact kind. Required.
   *  (Renamed from `kind` in v1.0 for OKF compatibility — the OKF field is `type`.) */
  type: ArtifactKind;
  graph_format: string;
  graph: Graph;
}

/** A parsed .agent.md file split into its three layers. */
export interface ParsedAgentMd {
  /** YAML frontmatter as a typed object. */
  frontmatter: Frontmatter;
  /** The markdown body verbatim (system prompt content + optional mermaid block). */
  body: string;
  /** The detected trailing mermaid block, if present. Stripped from body for round-trip preservation. */
  mermaid: string | null;
  /** Raw file text — preserved so serialize can produce byte-identical output for unchanged files. */
  raw: string;
  /** The CST Document from `yaml`'s parseDocument. Used by serialize when
   *  preserveSource: true to emit byte-perfect output (preserves comments,
   *  key order, scalar styles). Opaque to consumers; do not edit. */
  _document?: unknown;
}

/** A parse error — points at the offending field/line. */
export class AgentMdParseError extends Error {
  readonly path: string;
  readonly line: number | null;
  constructor(path: string, line: number | null, message: string) {
    super(`agent-md parse error at ${path}${line !== null ? `:${line}` : ''}: ${message}`);
    this.name = 'AgentMdParseError';
    this.path = path;
    this.line = line;
  }
}
