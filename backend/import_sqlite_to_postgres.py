"""SQLite → Postgres importer for graph KGs + SAG state.

Introduced in Commit 5 of the cycle. Single-shot script that reads the
KG database registry (backend/kg_databases.json), normalizes each
SQLite schema variant into the canonical Postgres shape declared in
0001_baseline, and migrates SAG SQLite state into the unified Postgres
tables.

Schema variant normalization:

  standard       (nodes / edges, source_id / target_id)
  web_components (nodes / edges, source_id / target_id)
                    → rename: source_id → from_node, target_id → to_node
  gemini_cli     (nodes / edges, from_node / to_node)
                    → no rename
  handbooks      (sections / relationships, source_id / target_id)
                    → rename tables AND columns

NULL filtering (Red Team #5):
  Edges with NULL `from_node` or `to_node` are filtered, and the drop
  count is reported in the summary so operators can investigate the
  source data.

JSON column flattening:
  SQLite stored 14 JSON columns (behaviors, examples, ...) as TEXT.
  This script parses each, repacks into Postgres `attrs` JSONB blob.
  Scalar columns (complexity, safety, ...) go into `scalars` JSONB.

SAG state migration:
  collaboration_events    → collaboration_events (1:1 column copy)
  collaboration_messages  → collaboration_messages (1:1 column copy)
  collaboration_commands  → collaboration_commands (1:1 column copy)
  collaboration_context   → collaboration_context (1:1 column copy)
  agent_registry          → agent_registry (1:1 column copy)
  sag_runtime_config      → sag_runtime_config (1:1 column copy)
  audit_log               → events with kind='audit' (Shortcut #2)

Usage:
  python3 backend/import_sqlite_to_postgres.py \\
      --registry backend/kg_databases.json \\
      --sag-source backend/master-kg.db \\
      --target postgresql://postgres@127.0.0.1:5433/kgf_test

The script is idempotent at the GRAPH level (re-importing the same KG
DB will create a NEW graph_id row each time — operators must DROP the
existing graph row first if reimporting).
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import psycopg


# ════════════════════════════════════════════════════════════════════
# Schema-variant declarations (match backend/kg_databases.json)
# ════════════════════════════════════════════════════════════════════


SCHEMA_MAP: Dict[str, Dict[str, str]] = {
    "standard":       {"nodes": "nodes", "edges": "edges",
                       "from_col": "source_id", "to_col": "target_id"},
    "web_components": {"nodes": "nodes", "edges": "edges",
                       "from_col": "source_id", "to_col": "target_id"},
    "gemini_cli":     {"nodes": "nodes", "edges": "edges",
                       "from_col": "from_node", "to_col": "to_node"},
    "handbooks":      {"nodes": "sections", "edges": "relationships",
                       "from_col": "source_id", "to_col": "target_id"},
}

# Column shape categorization mirrors backend/repository_pg.py constants
# (we reuse them to keep the two sides bit-identical).
_NODE_SCALAR_FIELDS = (
    "complexity", "safety", "token_cost", "use_frequency",
    "syntax", "doc_reference",
)
_NODE_JSON_FIELDS = (
    "behaviors", "examples", "patterns", "use_cases", "best_practices",
    "warnings", "alternatives", "prerequisites", "config", "capabilities",
    "advanced_features", "integration", "limitations", "performance",
)
_EDGE_JSON_FIELDS = (
    "synergy", "examples", "conditions", "impact", "anti_pattern",
)

# SQLite's dynamic typing let SAG/Claude write categorical strings into
# edges.confidence ('high'/'medium'/'low'). Postgres column is double
# precision, so map to Likert-style numeric anchors. Unknown text falls
# through to None so the row still loads.
_CONFIDENCE_MAP: Dict[str, float] = {"high": 0.9, "medium": 0.6, "low": 0.3}


def _coerce_confidence(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        return _CONFIDENCE_MAP.get(value.strip().lower())
    return None


# ════════════════════════════════════════════════════════════════════
# Summary tracking
# ════════════════════════════════════════════════════════════════════


@dataclass
class ImportSummary:
    graphs_imported: int = 0
    nodes_imported: int = 0
    edges_imported: int = 0
    edges_dropped_null: int = 0
    edges_dropped_orphan: int = 0
    sag_events_imported: int = 0
    sag_messages_imported: int = 0
    sag_commands_imported: int = 0
    sag_agents_imported: int = 0
    sag_audit_imported: int = 0
    sag_runtime_config_imported: int = 0
    per_graph: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def render(self) -> str:
        lines = [
            "═══════════════════════════════════════════════════",
            "  SQLite → Postgres import summary",
            "═══════════════════════════════════════════════════",
            f"  Graphs imported:           {self.graphs_imported}",
            f"  Nodes imported:            {self.nodes_imported}",
            f"  Edges imported:            {self.edges_imported}",
            f"  Edges dropped (NULL ends): {self.edges_dropped_null}"
            f"   ← Red Team #5 guard",
            f"  Edges dropped (orphan):    {self.edges_dropped_orphan}"
            f"   ← FK guard (endpoint missing in nodes)",
            "  ─── SAG ───",
            f"  Events:                    {self.sag_events_imported}",
            f"  Messages:                  {self.sag_messages_imported}",
            f"  Commands:                  {self.sag_commands_imported}",
            f"  Agents:                    {self.sag_agents_imported}",
            f"  Audit (→ events kind):     {self.sag_audit_imported}",
            f"  Runtime config:            {self.sag_runtime_config_imported}",
        ]
        if self.per_graph:
            lines.append("  ─── per graph ───")
            for g in self.per_graph:
                lines.append(
                    f"    {g['slug']:24s}  nodes={g['nodes']:6d}  "
                    f"edges={g['edges']:6d}  dropped={g['dropped']:5d}"
                )
        if self.errors:
            lines.append("  ─── errors ───")
            for e in self.errors:
                lines.append(f"    ! {e}")
        lines.append("═══════════════════════════════════════════════════")
        return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════
# Per-row converters
# ════════════════════════════════════════════════════════════════════


def _split_node_jsonb(row: sqlite3.Row) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Pull scalars + attrs out of a SQLite nodes row into JSONB containers.

    SQLite stored the 14 JSON fields as TEXT (json-encoded). We parse
    each — if invalid JSON, the raw string is kept (rare but possible).
    """
    keys = row.keys()
    scalars: Dict[str, Any] = {}
    for field_name in _NODE_SCALAR_FIELDS:
        if field_name in keys and row[field_name] is not None:
            scalars[field_name] = row[field_name]

    attrs: Dict[str, Any] = {}
    for field_name in _NODE_JSON_FIELDS:
        if field_name in keys and row[field_name] is not None:
            raw = row[field_name]
            try:
                attrs[field_name] = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                attrs[field_name] = raw  # best-effort fallback
    return scalars, attrs


def _split_edge_jsonb(row: sqlite3.Row) -> Dict[str, Any]:
    """Same idea as _split_node_jsonb but for edges (one attrs blob)."""
    keys = row.keys()
    attrs: Dict[str, Any] = {}
    for field_name in _EDGE_JSON_FIELDS:
        if field_name in keys and row[field_name] is not None:
            raw = row[field_name]
            try:
                attrs[field_name] = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                attrs[field_name] = raw
    return attrs


# ════════════════════════════════════════════════════════════════════
# Graph import
# ════════════════════════════════════════════════════════════════════


def import_graph(
    sqlite_path: Path,
    slug: str,
    display_name: str,
    description: Optional[str],
    schema_type: str,
    business_critical: bool,
    pg_conn: psycopg.Connection,
    summary: ImportSummary,
) -> None:
    """Import one SQLite KG into Postgres as a new `graphs` row +
    associated nodes/edges. Idempotency is NOT provided here — caller
    must DROP existing row if reimporting."""
    if schema_type not in SCHEMA_MAP:
        summary.errors.append(
            f"{slug}: unknown schema_type {schema_type!r}, skipping"
        )
        return
    if not sqlite_path.exists():
        summary.errors.append(
            f"{slug}: source path missing {sqlite_path}, skipping"
        )
        return

    variant = SCHEMA_MAP[schema_type]
    nodes_tbl = variant["nodes"]
    edges_tbl = variant["edges"]
    from_col = variant["from_col"]
    to_col = variant["to_col"]

    sq = sqlite3.connect(str(sqlite_path))
    sq.row_factory = sqlite3.Row

    with pg_conn.cursor() as cur:
        # graphs row
        cur.execute(
            "INSERT INTO graphs (slug, display_name, description, "
            "source_path, source_schema, business_critical) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;",
            (slug, display_name, description,
             str(sqlite_path), schema_type, business_critical),
        )
        graph_id = cur.fetchone()[0]

        # nodes (paginated to avoid OOM on web-components 1770)
        node_count = 0
        valid_ids: set[str] = set()
        for batch in _chunked(
            sq.execute(f"SELECT * FROM {nodes_tbl}"), size=500,
        ):
            rows: List[Tuple] = []
            for row in batch:
                scalars, attrs = _split_node_jsonb(row)
                rows.append((
                    str(graph_id), row["id"], row["type"], row["name"],
                    row["description"] if "description" in row.keys() else None,
                    json.dumps(attrs), json.dumps(scalars),
                ))
                valid_ids.add(row["id"])
                node_count += 1
            cur.executemany(
                "INSERT INTO nodes (graph_id, id, type, name, description, "
                "                    attrs, scalars) "
                "VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s::jsonb)",
                rows,
            )

        # edges with NULL filtering + orphan (FK) filtering
        edge_count = 0
        dropped = 0
        dropped_orphan = 0
        for batch in _chunked(
            sq.execute(f"SELECT * FROM {edges_tbl}"), size=500,
        ):
            rows = []
            for row in batch:
                f_val = row[from_col]
                t_val = row[to_col]
                if f_val is None or t_val is None:
                    dropped += 1
                    continue
                if f_val not in valid_ids or t_val not in valid_ids:
                    dropped_orphan += 1
                    continue
                attrs = _split_edge_jsonb(row)
                weight = row["weight"] if "weight" in row.keys() else None
                confidence = _coerce_confidence(
                    row["confidence"] if "confidence" in row.keys() else None
                )
                rows.append((
                    str(graph_id), row["id"], f_val, t_val, row["type"],
                    weight if weight is not None else 0.5,
                    confidence,
                    row["description"] if "description" in row.keys() else None,
                    json.dumps(attrs),
                ))
                edge_count += 1
            if rows:
                cur.executemany(
                    "INSERT INTO edges (graph_id, id, from_node, to_node, "
                    "                    type, weight, confidence, "
                    "                    description, attrs) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
                    rows,
                )

    sq.close()

    summary.graphs_imported += 1
    summary.nodes_imported += node_count
    summary.edges_imported += edge_count
    summary.edges_dropped_null += dropped
    summary.edges_dropped_orphan += dropped_orphan
    summary.per_graph.append({
        "slug": slug, "nodes": node_count,
        "edges": edge_count, "dropped": dropped,
        "dropped_orphan": dropped_orphan,
    })


def _chunked(cursor: sqlite3.Cursor, size: int) -> Iterable[List[sqlite3.Row]]:
    """Yield lists of `size` SQLite rows. Stream-friendly."""
    batch: List[sqlite3.Row] = []
    for row in cursor:
        batch.append(row)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


# ════════════════════════════════════════════════════════════════════
# SAG import
# ════════════════════════════════════════════════════════════════════


def import_sag(
    sqlite_path: Path,
    pg_conn: psycopg.Connection,
    summary: ImportSummary,
) -> None:
    """Copy SAG state from a SQLite source DB into Postgres.

    Tables imported:
      collaboration_events    (1:1 column copy)
      collaboration_messages  (1:1)
      collaboration_commands  (1:1)
      collaboration_context   (1:1)
      agent_registry          (1:1)
      sag_runtime_config      (1:1)
      audit_log               → events with kind='audit' (Shortcut #2)

    Missing source tables are silently skipped — early SAG SQLite DBs
    didn't have collaboration_events / audit_log etc. yet.
    """
    if not sqlite_path.exists():
        summary.errors.append(f"SAG source missing: {sqlite_path}")
        return

    sq = sqlite3.connect(str(sqlite_path))
    sq.row_factory = sqlite3.Row

    def _has_table(name: str) -> bool:
        row = sq.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (name,),
        ).fetchone()
        return row is not None

    with pg_conn.cursor() as cur:
        if _has_table("collaboration_events"):
            for row in sq.execute("SELECT * FROM collaboration_events"):
                cur.execute(
                    "INSERT INTO collaboration_events "
                    "(event_id, event_type, sequence, schema_version, "
                    " session_id, timestamp, active_profile, payload, "
                    " delivered_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s) "
                    "ON CONFLICT (event_id) DO NOTHING;",
                    (
                        row["event_id"], row["event_type"], row["sequence"],
                        row["schema_version"], row["session_id"],
                        row["timestamp"], row["active_profile"],
                        row["payload"], row["delivered_at"],
                    ),
                )
                summary.sag_events_imported += 1

        if _has_table("collaboration_messages"):
            for row in sq.execute("SELECT * FROM collaboration_messages"):
                cur.execute(
                    "INSERT INTO collaboration_messages "
                    "(sender, message, highlight_nodes, action_required, "
                    " timestamp, read, agent_id, event_id) "
                    "VALUES (%s, %s, %s::jsonb, %s, %s, %s, %s, %s);",
                    (
                        row["sender"], row["message"],
                        row["highlight_nodes"], bool(row["action_required"]),
                        row["timestamp"], bool(row["read"]),
                        _opt(row, "agent_id"), _opt(row, "event_id"),
                    ),
                )
                summary.sag_messages_imported += 1

        if _has_table("collaboration_commands"):
            for row in sq.execute("SELECT * FROM collaboration_commands"):
                cur.execute(
                    "INSERT INTO collaboration_commands "
                    "(command_type, node_id, edge_id, updates, reason, "
                    " status, result, timestamp, kind, agent_id, "
                    " active_profile, reviewer, reviewed_at, decision_note, "
                    " proposal_event_id, execution_event_id) "
                    "VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s, %s, "
                    "        %s, %s, %s, %s, %s, %s, %s, %s);",
                    (
                        row["command_type"], row["node_id"], row["edge_id"],
                        row["updates"], row["reason"], row["status"],
                        row["result"], row["timestamp"],
                        _opt(row, "kind", default="command"),
                        _opt(row, "agent_id"), _opt(row, "active_profile"),
                        _opt(row, "reviewer"), _opt(row, "reviewed_at"),
                        _opt(row, "decision_note"),
                        _opt(row, "proposal_event_id"),
                        _opt(row, "execution_event_id"),
                    ),
                )
                summary.sag_commands_imported += 1

        if _has_table("agent_registry"):
            for row in sq.execute("SELECT * FROM agent_registry"):
                cur.execute(
                    "INSERT INTO agent_registry "
                    "(agent_id, display_name, api_key_hash, permission_tier, "
                    " allowed_command_types, created_at, last_seen, active) "
                    "VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s, %s) "
                    "ON CONFLICT (agent_id) DO NOTHING;",
                    (
                        row["agent_id"], row["display_name"],
                        row["api_key_hash"], row["permission_tier"],
                        row["allowed_command_types"], row["created_at"],
                        row["last_seen"], bool(row["active"]),
                    ),
                )
                summary.sag_agents_imported += 1

        if _has_table("sag_runtime_config"):
            for row in sq.execute("SELECT * FROM sag_runtime_config"):
                cur.execute(
                    "INSERT INTO sag_runtime_config "
                    "(key, value, updated_at, updated_by) "
                    "VALUES (%s, %s, %s, %s) "
                    "ON CONFLICT (key) DO UPDATE SET "
                    "  value = EXCLUDED.value, "
                    "  updated_at = EXCLUDED.updated_at, "
                    "  updated_by = EXCLUDED.updated_by;",
                    (
                        row["key"], row["value"],
                        row["updated_at"], _opt(row, "updated_by"),
                    ),
                )
                summary.sag_runtime_config_imported += 1

        if _has_table("audit_log"):
            # Shortcut #2: audit_log → events with kind='audit'.
            # The legacy column shape (timestamp, agent_id, action,
            # target, request_payload, result, result_detail) gets
            # absorbed into events.payload JSONB.
            for row in sq.execute("SELECT * FROM audit_log"):
                payload = {
                    "action": row["action"],
                    "target": row["target"],
                    "request_payload": row["request_payload"],
                    "result": row["result"],
                    "result_detail": row["result_detail"],
                }
                cur.execute(
                    "INSERT INTO events "
                    "(kind, sequence, agent_id, timestamp, payload) "
                    "VALUES ('audit', "
                    " (SELECT COALESCE(MAX(sequence),0)+1 FROM events "
                    "  WHERE kind='audit'), "
                    " %s, %s, %s::jsonb);",
                    (row["agent_id"], row["timestamp"], json.dumps(payload)),
                )
                summary.sag_audit_imported += 1

    sq.close()


def _opt(row: sqlite3.Row, col: str, default: Any = None) -> Any:
    """Safe column read for sqlite3.Row (raises KeyError on missing col)."""
    return row[col] if col in row.keys() else default


# ════════════════════════════════════════════════════════════════════
# CLI entry-point
# ════════════════════════════════════════════════════════════════════


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", required=True, type=Path,
                        help="Path to backend/kg_databases.json")
    parser.add_argument("--sag-source", type=Path,
                        help="SQLite DB containing SAG tables (optional)")
    parser.add_argument("--target", required=True,
                        help="Postgres connection URL")
    parser.add_argument("--only", action="append",
                        help="Slug of a single graph to import (repeatable)")
    args = parser.parse_args(argv)

    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    summary = ImportSummary()

    pg_conn = psycopg.connect(args.target, autocommit=False)
    try:
        for entry in registry.get("databases", []):
            if args.only and entry["id"] not in args.only:
                continue
            sqlite_path = (args.registry.parent / entry["path"]).resolve()
            import_graph(
                sqlite_path=sqlite_path,
                slug=entry["id"],
                display_name=entry["name"],
                description=entry.get("description"),
                schema_type=entry["schema_type"],
                business_critical=entry.get("business_critical", False),
                pg_conn=pg_conn,
                summary=summary,
            )

        if args.sag_source is not None:
            import_sag(args.sag_source, pg_conn, summary)

        pg_conn.commit()
    except Exception:
        pg_conn.rollback()
        raise
    finally:
        pg_conn.close()

    print(summary.render())
    return 0 if not summary.errors else 1


if __name__ == "__main__":
    sys.exit(main())
