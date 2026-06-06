"""baseline — graph + SAG + unified events + HNSW

Revision ID: 0001_baseline
Revises:
Create Date: 2026-06-06 19:55:00 UTC

The single Alembic baseline for the Postgres+pgvector+G6+SAG cycle.
Schema contract: docs/plans/sqlite-schema-inventory.md.

This migration materializes EVERYTHING in one shot — no later migration
needed for query_cache, no separate audit_events / audit_log /
read_parity_drift tables. Council plan Shortcut #2 (unified events
table) and Shortcut #1 (HNSW from day one, not ivfflat) are both
baked in here.

Failure mode pre-guards land here:
- edges.from_node / edges.to_node NOT NULL  → closes Red Team #5
- HNSW (m=16, ef_construction=64), not ivfflat  → closes Red Team #8
- ONE events table with kind discriminator  → closes Adversarial
  "audit_log vs audit_events naming bomb"
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from pgvector.sqlalchemy import Vector  # noqa: F401  (used implicitly via op.execute)


# revision identifiers, used by Alembic.
revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


EMBED_DIM = 384  # ONNX MiniLM dimension — hard-coded per cycle decision

# Event kind discriminator domain. Enforced by a CHECK constraint so the
# CHECK becomes a self-documenting allowlist of legal kinds.
EVENT_KINDS = (
    "audit",          # the old SAG audit_log
    "envelope",       # WS broadcast envelopes (with monotonic sequence)
    "rag_query",      # /api/rag/query results (Commit 7)
    "directive",      # tier-4 UI directives dispatched by SAG
    "context_update", # snapshot/context mutations
    "read_parity_drift",  # KG_PERSISTENCE_BACKEND=dual mismatch log
)


def upgrade() -> None:
    bind = op.get_bind()

    # ── pgvector extension ──────────────────────────────────────────
    # Idempotent — the test scaffold already creates it on tmp_postgres,
    # but production cold-starts need it too.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    # ── graphs (registry) ───────────────────────────────────────────
    op.create_table(
        "graphs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("slug", sa.Text(), nullable=False, unique=True),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("source_path", sa.Text()),
        sa.Column("source_schema", sa.Text(), nullable=False),
        sa.Column("business_critical", sa.Boolean(), nullable=False,
                  server_default=sa.text("false")),
        sa.Column("metrics_cache", postgresql.JSONB()),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.CheckConstraint(
            "source_schema IN ('standard','gemini_cli','web_components','handbooks')",
            name="ck_graphs_source_schema",
        ),
    )

    # ── nodes ───────────────────────────────────────────────────────
    op.create_table(
        "nodes",
        sa.Column("graph_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("attrs", postgresql.JSONB()),
        sa.Column("scalars", postgresql.JSONB()),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("graph_id", "id", name="pk_nodes"),
        sa.ForeignKeyConstraint(
            ["graph_id"], ["graphs.id"],
            name="fk_nodes_graph_id", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_nodes_type", "nodes", ["graph_id", "type"])
    op.create_index("ix_nodes_attrs_gin", "nodes", ["attrs"],
                    postgresql_using="gin")

    # ── edges ───────────────────────────────────────────────────────
    # NOT NULL on from_node + to_node closes Red Team #5: the handbooks
    # importer must filter rows with missing source/target rather than
    # silently load them with NULLs.
    op.create_table(
        "edges",
        sa.Column("graph_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("from_node", sa.Text(), nullable=False),
        sa.Column("to_node", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False,
                  server_default=sa.text("0.5")),
        sa.Column("confidence", sa.Float()),
        sa.Column("description", sa.Text()),
        sa.Column("attrs", postgresql.JSONB()),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("graph_id", "id", name="pk_edges"),
        sa.ForeignKeyConstraint(
            ["graph_id", "from_node"], ["nodes.graph_id", "nodes.id"],
            name="fk_edges_from_node", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["graph_id", "to_node"], ["nodes.graph_id", "nodes.id"],
            name="fk_edges_to_node", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_edges_from_node", "edges", ["graph_id", "from_node"])
    op.create_index("ix_edges_to_node", "edges", ["graph_id", "to_node"])
    op.create_index("ix_edges_type", "edges", ["graph_id", "type"])

    # ── embeddings (vector(384) + HNSW) ─────────────────────────────
    # entity_kind ∈ ('node','edge','chunk','architecture_doc',
    #                'session_event'). Single table absorbs all
    #                embedding flavours so the HNSW index is shared.
    op.execute(f"""
        CREATE TABLE embeddings (
            id BIGSERIAL PRIMARY KEY,
            graph_id UUID REFERENCES graphs(id) ON DELETE CASCADE,
            entity_kind TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            vector vector({EMBED_DIM}) NOT NULL,
            content_hash TEXT NOT NULL,
            model_version TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
    """)
    # Deterministic dedup: skip re-embed for (entity_kind, entity_id,
    # content_hash, model_version) we've already done.
    op.create_index(
        "ix_embeddings_dedup", "embeddings",
        ["entity_kind", "entity_id", "content_hash", "model_version"],
        unique=True,
    )
    op.create_index("ix_embeddings_graph_entity", "embeddings",
                    ["graph_id", "entity_kind", "entity_id"])
    # HNSW — Shortcut #1 from the council plan. cosine ops match the
    # MMR-lite / similarity-search code path in kg_intelligence.rag_query.
    op.execute("""
        CREATE INDEX ix_embeddings_vector_hnsw
        ON embeddings
        USING hnsw (vector vector_cosine_ops)
        WITH (m = 16, ef_construction = 64);
    """)

    # ── sources (RAG study sources) ─────────────────────────────────
    op.create_table(
        "sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("graph_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("graphs.id", ondelete="CASCADE")),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("uri", sa.Text(), nullable=False),
        sa.Column("title", sa.Text()),
        sa.Column("metadata", postgresql.JSONB()),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_sources_graph", "sources", ["graph_id"])

    # ── chunks ──────────────────────────────────────────────────────
    op.create_table(
        "chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("metadata", postgresql.JSONB()),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"],
                                ondelete="CASCADE",
                                name="fk_chunks_source_id"),
        sa.UniqueConstraint("source_id", "ordinal",
                            name="uq_chunks_source_ordinal"),
    )

    # ── architecture_docs (Commit 13 ingestion target) ──────────────
    op.create_table(
        "architecture_docs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("path", sa.Text(), nullable=False, unique=True),
        sa.Column("title", sa.Text()),
        sa.Column("ai_card", postgresql.JSONB()),
        sa.Column("audience", postgresql.JSONB()),
        sa.Column("last_verified", sa.Text()),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── proposals (AI proposal queue) ───────────────────────────────
    op.create_table(
        "proposals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("graph_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("graphs.id", ondelete="CASCADE")),
        sa.Column("agent_id", sa.Text()),
        sa.Column("status", sa.Text(), nullable=False,
                  server_default=sa.text("'pending'")),
        sa.Column("summary", sa.Text()),
        sa.Column("rationale", sa.Text()),
        sa.Column("risk", sa.Text()),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("reviewed_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("reviewer", sa.Text()),
        sa.CheckConstraint(
            "status IN ('pending','approved','rejected','withdrawn')",
            name="ck_proposals_status",
        ),
    )
    op.create_index("ix_proposals_status", "proposals", ["status"])

    op.create_table(
        "proposal_patches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("op", sa.Text(), nullable=False),
        sa.Column("target_kind", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"],
                                ondelete="CASCADE",
                                name="fk_proposal_patches_proposal_id"),
    )

    # ── positions / selections / workflows (frontend layout) ────────
    op.create_table(
        "positions",
        sa.Column("graph_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("node_id", sa.Text(), nullable=False),
        sa.Column("x", sa.Float(), nullable=False),
        sa.Column("y", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("graph_id", "node_id", name="pk_positions"),
        sa.ForeignKeyConstraint(["graph_id"], ["graphs.id"],
                                ondelete="CASCADE", name="fk_positions_graph_id"),
    )

    op.create_table(
        "selections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("graph_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("graphs.id", ondelete="CASCADE")),
        sa.Column("session_id", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_selections_session", "selections", ["session_id"])

    op.create_table(
        "workflows",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("graph_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("graphs.id", ondelete="CASCADE")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.UniqueConstraint("graph_id", "name", name="uq_workflows_graph_name"),
    )

    # ── imports ─────────────────────────────────────────────────────
    op.create_table(
        "imports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("graph_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("graphs.id", ondelete="CASCADE")),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False,
                  server_default=sa.text("'pending'")),
        sa.Column("summary", postgresql.JSONB()),
        sa.Column("started_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("finished_at", sa.TIMESTAMP(timezone=True)),
    )

    # ── query_cache (folded in here — no separate 0002 migration) ───
    op.create_table(
        "query_cache",
        sa.Column("cache_key", sa.Text(), primary_key=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("ttl_seconds", sa.Integer(), nullable=False,
                  server_default=sa.text("300")),
    )

    # ════════════════════════════════════════════════════════════════
    # SAG tables (preserved verbatim from SQLite shapes, ported to PG)
    # ════════════════════════════════════════════════════════════════

    op.create_table(
        "collaboration_context",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("active_node", sa.Text()),
        sa.Column("selected_nodes", postgresql.JSONB()),
        sa.Column("view_mode", sa.Text()),
        sa.Column("filters", postgresql.JSONB()),
        sa.Column("user_message", sa.Text()),
        sa.Column("timestamp", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        # 8 SAG fields native (no ALTER needed)
        sa.Column("active_db", sa.Text()),
        sa.Column("schema_type", sa.Text()),
        sa.Column("viewport_bounds", postgresql.JSONB()),
        sa.Column("search_state", postgresql.JSONB()),
        sa.Column("undo_redo_history", postgresql.JSONB()),
        sa.Column("panel_state", postgresql.JSONB()),
        sa.Column("session_id", sa.Text()),
        sa.Column("active_profile", sa.Text()),
    )

    op.create_table(
        "collaboration_messages",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("sender", sa.Text()),
        sa.Column("message", sa.Text()),
        sa.Column("highlight_nodes", postgresql.JSONB()),
        sa.Column("action_required", sa.Boolean(),
                  server_default=sa.text("false")),
        sa.Column("timestamp", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("read", sa.Boolean(), server_default=sa.text("false")),
        sa.Column("agent_id", sa.Text()),
        sa.Column("event_id", sa.Text()),
    )

    op.create_table(
        "collaboration_commands",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("command_type", sa.Text()),
        sa.Column("node_id", sa.Text()),
        sa.Column("edge_id", sa.Text()),
        sa.Column("updates", postgresql.JSONB()),
        sa.Column("reason", sa.Text()),
        sa.Column("status", sa.Text(), nullable=False,
                  server_default=sa.text("'pending'")),
        sa.Column("result", sa.Text()),
        sa.Column("timestamp", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        # Stage 10b + Stage 8 columns — native (no ALTER needed)
        sa.Column("kind", sa.Text(), nullable=False,
                  server_default=sa.text("'command'")),
        sa.Column("agent_id", sa.Text()),
        sa.Column("active_profile", sa.Text()),
        sa.Column("reviewer", sa.Text()),
        sa.Column("reviewed_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("decision_note", sa.Text()),
        sa.Column("proposal_event_id", sa.Text()),
        sa.Column("execution_event_id", sa.Text()),
        sa.CheckConstraint("kind IN ('command','directive')",
                           name="ck_collab_commands_kind"),
    )

    op.create_table(
        "collaboration_events",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("event_id", sa.Text(), nullable=False, unique=True),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("schema_version", sa.Text(), nullable=False),
        sa.Column("session_id", sa.Text(), nullable=False),
        sa.Column("timestamp", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("active_profile", sa.Text()),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("delivered_at", sa.TIMESTAMP(timezone=True)),
    )
    # Sequence UNIQUE → supports /api/events?since_sequence=N catchup.
    op.create_index("ux_collab_events_sequence", "collaboration_events",
                    ["sequence"], unique=True)
    op.create_index("ix_collab_events_session_seq", "collaboration_events",
                    ["session_id", "sequence"])
    op.create_index("ix_collab_events_type", "collaboration_events",
                    ["event_type"])

    op.create_table(
        "agent_registry",
        sa.Column("agent_id", sa.Text(), primary_key=True),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("api_key_hash", sa.Text(), nullable=False),
        sa.Column("permission_tier", sa.Text(), nullable=False),
        sa.Column("allowed_command_types", postgresql.JSONB()),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("last_seen", sa.TIMESTAMP(timezone=True)),
        sa.Column("active", sa.Boolean(), nullable=False,
                  server_default=sa.text("true")),
    )

    op.create_table(
        "sag_runtime_config",
        sa.Column("key", sa.Text(), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_by", sa.Text()),
    )

    # ════════════════════════════════════════════════════════════════
    # Unified events table — Shortcut #2 from the council plan.
    # Absorbs: SAG audit_log + planned audit_events + Phase 6's
    #          separate read_parity_drift event_type.
    # ════════════════════════════════════════════════════════════════
    op.create_table(
        "events",
        sa.Column("id", sa.BigInteger(),
                  sa.Identity(start=1), primary_key=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("session_id", sa.Text()),
        sa.Column("agent_id", sa.Text()),
        sa.Column("active_profile", sa.Text()),
        sa.Column("timestamp", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("delivered_at", sa.TIMESTAMP(timezone=True)),
        sa.CheckConstraint(
            "kind IN (" + ",".join(f"'{k}'" for k in EVENT_KINDS) + ")",
            name="ck_events_kind",
        ),
    )
    op.create_index("ix_events_kind_seq", "events", ["kind", "sequence"])
    op.create_index("ix_events_kind_ts", "events", ["kind", "timestamp"])
    op.create_index("ix_events_session", "events",
                    ["session_id", "timestamp"],
                    postgresql_where=sa.text("session_id IS NOT NULL"))
    op.create_index("ix_events_agent", "events",
                    ["agent_id", "timestamp"],
                    postgresql_where=sa.text("agent_id IS NOT NULL"))


def downgrade() -> None:
    # Inverse order: drop child-most first.
    op.drop_table("events")
    op.drop_table("sag_runtime_config")
    op.drop_table("agent_registry")
    op.drop_table("collaboration_events")
    op.drop_table("collaboration_commands")
    op.drop_table("collaboration_messages")
    op.drop_table("collaboration_context")
    op.drop_table("query_cache")
    op.drop_table("imports")
    op.drop_table("workflows")
    op.drop_table("selections")
    op.drop_table("positions")
    op.drop_table("proposal_patches")
    op.drop_table("proposals")
    op.drop_table("architecture_docs")
    op.drop_table("chunks")
    op.drop_table("sources")
    op.execute("DROP INDEX IF EXISTS ix_embeddings_vector_hnsw;")
    op.execute("DROP TABLE IF EXISTS embeddings;")
    op.drop_table("edges")
    op.drop_table("nodes")
    op.drop_table("graphs")
    # Don't drop the vector extension — other databases on the same
    # cluster may still use it.
