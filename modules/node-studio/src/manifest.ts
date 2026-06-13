/**
 * node-studio manifest — declares the studio's identity and event catalog.
 *
 * The shape matches what /api/sag/catalog/register expects (Pydantic
 * SAGCatalogRegisterRequest in backend/main.py) and what seam-d's
 * bootstrap.py registered for gemini_suggester / skill_catalog. v1 of SAG
 * doesn't validate payload_schema at runtime; the shape is documentation
 * of the contract until v1.1 catalog validation lands.
 *
 * Owned namespace: 'node_studio'. Every kind below MUST live in that
 * namespace (sag.py:_validate_kind_for_emit enforces this).
 */

export interface NodeStudioKind {
  kind: string;
  schema_version: string;
  payload_schema: Record<string, { type: string; required: boolean }>;
}

export const STUDIO_ID = 'node_studio';
export const STUDIO_NAMESPACE = 'node_studio';
export const STUDIO_DISPLAY_NAME = 'Node Studio';

export const NODE_STUDIO_KINDS: NodeStudioKind[] = [
  {
    kind: 'node_studio.studio_ready',
    schema_version: '1.0',
    payload_schema: {
      canvas_id: { type: 'string', required: true },
    },
  },
  {
    kind: 'node_studio.node_added',
    schema_version: '1.0',
    payload_schema: {
      node_id: { type: 'string', required: true },
      node_type: { type: 'string', required: true },
      position: { type: 'object', required: true },
    },
  },
  {
    kind: 'node_studio.node_removed',
    schema_version: '1.0',
    payload_schema: {
      node_id: { type: 'string', required: true },
    },
  },
  {
    kind: 'node_studio.node_edited',
    schema_version: '1.0',
    payload_schema: {
      node_id: { type: 'string', required: true },
      field: { type: 'string', required: true },
      old_value: { type: 'any', required: false },
      new_value: { type: 'any', required: false },
    },
  },
  {
    kind: 'node_studio.node_focused',
    schema_version: '1.0',
    payload_schema: {
      node_id: { type: 'string', required: true },
    },
  },
  {
    kind: 'node_studio.node_selected',
    schema_version: '1.0',
    payload_schema: {
      node_ids: { type: 'array', required: true },
    },
  },
  {
    kind: 'node_studio.edge_added',
    schema_version: '1.0',
    payload_schema: {
      edge_id: { type: 'string', required: true },
      source: { type: 'string', required: true },
      target: { type: 'string', required: true },
    },
  },
  {
    kind: 'node_studio.edge_removed',
    schema_version: '1.0',
    payload_schema: {
      edge_id: { type: 'string', required: true },
    },
  },
  {
    kind: 'node_studio.viewport_changed',
    schema_version: '1.0',
    payload_schema: {
      zoom: { type: 'number', required: true },
      x: { type: 'number', required: true },
      y: { type: 'number', required: true },
    },
  },
];

export const manifest = {
  studio_id: STUDIO_ID,
  namespace: STUDIO_NAMESPACE,
  display_name: STUDIO_DISPLAY_NAME,
  kinds: NODE_STUDIO_KINDS,
} as const;
