# KG Studio V1 Implementation Slice

## What This Slice Implements

- Adds graph-intelligence backend surfaces alongside the existing API:
  - `GET /api/v1/capabilities`
  - `GET /api/gaps/analyze`
  - `POST /api/rag/query`
  - `GET|POST /api/ai/proposals`
  - `POST /api/ai/proposals/{proposal_id}/approve`
  - `POST /api/ai/proposals/{proposal_id}/reject`
- Adds approval-gated mutation tables for AI proposals and audit events.
- Adds local deterministic gap analysis for orphan nodes, thin-context nodes, sparse type coverage, and relationship opportunities.
- Adds a RAG response contract using current graph keyword search as a SQLite bridge.
- Replaces the old half-graph/half-chat layout with a mobile-first KG Studio shell:
  - 2D graph editor
  - read-only 3D exploration preview
  - gaps panel
  - RAG panel
  - workflow/template panel
  - AI proposal review panel
- Changes chat edge creation from direct mutation to proposal creation.

## Target Architecture Boundary

Production persistence should move to Postgres + pgvector. The current SQLite database remains useful as:

- legacy graph import source,
- local compatibility bridge while the new UI/API surfaces are built,
- export/snapshot format for small offline graphs.

The frontend should keep calling the new stable contracts. The backend can later swap the implementations from SQLite helpers to Postgres repositories without changing the UI contract.

## Next Backend Slices

- Add Alembic migrations for Postgres tables: graphs, nodes, edges, graph schemas, embeddings, chunks, proposals, audit events, sessions, templates, workflows, todos, imports, and provenance.
- Replace the SQLite keyword RAG scaffold with pgvector semantic search plus graph-neighborhood expansion.
- Add provider-router services for OpenAI, Claude, Gemini, and local providers that all return typed proposal payloads.
- Add schema validation before proposal approval.
- Add proposal diff rendering data: before state, after state, risk level, and rollback patch.

## Next Frontend Slices

- Replace the 3D preview with a Three.js read-only force graph.
- Add the KG creation wizard for domain seed, schema draft, source import, and approval diff.
- Add graph health score and provenance overlays.
- Add proposal diff UI instead of raw patch counts.
- Add mobile command palette and keyboard-accessible canvas actions.

## Safety Defaults

- AI suggestions must create proposals, not directly mutate graph data.
- Proposal approval writes audit events.
- Raw SQL and legacy direct command surfaces should be removed or locked behind development-only configuration in the Postgres build.
