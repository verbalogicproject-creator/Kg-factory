"""Postgres graph repository — shape-parity with backend/database.py.

Introduced in Commit 4 of the Postgres+pgvector+G6+SAG cycle. Read
primitives that Commit 6's repository_router will multiplex between
SQLite (existing database.py) and Postgres (this module).

Shape contract: every public function in this module returns the SAME
shape as its counterpart in database.py. That contract is what makes
dual-read parity testing (Commit 6) possible. Any divergence here will
surface as a parity-drift event with kind='read_parity_drift' in the
unified events table.

JSONB unpacking: the Postgres schema collapses the 14 JSON columns and
6 scalar columns of the SQLite `nodes` row into two JSONB columns
(`attrs`, `scalars`). The unpacker `_node_row_to_dict` spreads them
back into a flat dict so callers get the legacy shape.

Edges are simpler — fewer JSON columns absorbed into `attrs`.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import text

from db_postgres import get_engine


# Standard scalar fields (match database.py:create_node `fields` list)
_NODE_SCALAR_FIELDS = (
    "complexity",
    "safety",
    "token_cost",
    "use_frequency",
    "syntax",
    "doc_reference",
)

# JSON-encoded blob fields (match database.py:create_node `json_fields`)
_NODE_JSON_FIELDS = (
    "behaviors",
    "examples",
    "patterns",
    "use_cases",
    "best_practices",
    "warnings",
    "alternatives",
    "prerequisites",
    "config",
    "capabilities",
    "advanced_features",
    "integration",
    "limitations",
    "performance",
)

_EDGE_JSON_FIELDS = (
    "synergy",
    "examples",
    "conditions",
    "impact",
    "anti_pattern",
)


def _node_row_to_dict(row: Any) -> Dict[str, Any]:
    """Spread Postgres nodes row (id, type, name, description, attrs JSONB,
    scalars JSONB, created_at, updated_at) into the flat SQLite-shape dict.

    SQLite stores JSON blob columns as TEXT (json-encoded strings).
    We preserve that so call sites that re-parse with json.loads work
    unchanged.
    """
    d = dict(row._mapping)
    scalars = d.pop("scalars", None) or {}
    attrs = d.pop("attrs", None) or {}
    # graph_id stays on the dict — it's load-bearing for multi-graph
    # callers in Commits 5+. Legacy SQLite callers never see it because
    # SQLite has one graph per file.
    for field in _NODE_SCALAR_FIELDS:
        d.setdefault(field, scalars.get(field))
    for field in _NODE_JSON_FIELDS:
        val = attrs.get(field)
        # SQLite stored these as JSON-encoded TEXT. Mirror that so
        # row_to_dict-equivalent callers get a string they can json.loads.
        d.setdefault(field, json.dumps(val) if val is not None else None)
    return d


def _edge_row_to_dict(row: Any) -> Dict[str, Any]:
    """Same trick as _node_row_to_dict, for edges. Edges have one JSONB
    `attrs` column absorbing the 5 JSON fields.
    """
    d = dict(row._mapping)
    attrs = d.pop("attrs", None) or {}
    for field in _EDGE_JSON_FIELDS:
        val = attrs.get(field)
        d.setdefault(field, json.dumps(val) if val is not None else None)
    return d


def _resolve_graph_id(conn, graph: str) -> str:
    """Accept either a UUID string or a slug. Return UUID string.

    This indirection means callers can identify graphs by their stable
    slug ('web-components', 'handbooks') without needing to look up
    UUIDs out-of-band — important for the dual-read router in Commit 6
    where SQLite has no UUIDs at all.
    """
    # Heuristic: if it looks like a UUID, accept as-is.
    if len(graph) == 36 and graph.count("-") == 4:
        return graph
    row = conn.execute(
        text("SELECT id FROM graphs WHERE slug = :slug"),
        {"slug": graph},
    ).fetchone()
    if row is None:
        raise LookupError(f"No graph registered with slug={graph!r}")
    return str(row[0])


# ════════════════════════════════════════════════════════════════════
# NODES
# ════════════════════════════════════════════════════════════════════


def get_nodes(
    graph: str,
    node_type: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Postgres parity for database.get_nodes.

    Returns (rows, total_count). Rows ordered by name to match SQLite.
    """
    engine = get_engine()
    with engine.connect() as conn:
        graph_id = _resolve_graph_id(conn, graph)

        params: Dict[str, Any] = {"graph_id": graph_id}
        where = "graph_id = :graph_id"
        if node_type is not None:
            where += " AND type = :node_type"
            params["node_type"] = node_type

        total = conn.execute(
            text(f"SELECT COUNT(*) FROM nodes WHERE {where}"),
            params,
        ).scalar_one()

        params.update({"limit": limit, "offset": offset})
        rows = conn.execute(
            text(
                f"SELECT * FROM nodes WHERE {where} "
                f"ORDER BY name LIMIT :limit OFFSET :offset"
            ),
            params,
        ).fetchall()

    return [_node_row_to_dict(r) for r in rows], int(total)


def get_node_by_id(graph: str, node_id: str) -> Optional[Dict[str, Any]]:
    """Postgres parity for database.get_node_by_id."""
    engine = get_engine()
    with engine.connect() as conn:
        graph_id = _resolve_graph_id(conn, graph)
        row = conn.execute(
            text(
                "SELECT * FROM nodes "
                "WHERE graph_id = :graph_id AND id = :node_id"
            ),
            {"graph_id": graph_id, "node_id": node_id},
        ).fetchone()
    return _node_row_to_dict(row) if row else None


# ════════════════════════════════════════════════════════════════════
# EDGES
# ════════════════════════════════════════════════════════════════════


def get_edges(
    graph: str,
    edge_type: Optional[str] = None,
    limit: int = 500,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Postgres parity for database.get_edges. Ordered by weight DESC."""
    engine = get_engine()
    with engine.connect() as conn:
        graph_id = _resolve_graph_id(conn, graph)

        params: Dict[str, Any] = {"graph_id": graph_id}
        where = "graph_id = :graph_id"
        if edge_type is not None:
            where += " AND type = :edge_type"
            params["edge_type"] = edge_type

        total = conn.execute(
            text(f"SELECT COUNT(*) FROM edges WHERE {where}"),
            params,
        ).scalar_one()

        params.update({"limit": limit, "offset": offset})
        rows = conn.execute(
            text(
                f"SELECT * FROM edges WHERE {where} "
                f"ORDER BY weight DESC LIMIT :limit OFFSET :offset"
            ),
            params,
        ).fetchall()

    return [_edge_row_to_dict(r) for r in rows], int(total)


def get_edge_by_id(graph: str, edge_id: str) -> Optional[Dict[str, Any]]:
    """Postgres parity for database.get_edge_by_id."""
    engine = get_engine()
    with engine.connect() as conn:
        graph_id = _resolve_graph_id(conn, graph)
        row = conn.execute(
            text(
                "SELECT * FROM edges "
                "WHERE graph_id = :graph_id AND id = :edge_id"
            ),
            {"graph_id": graph_id, "edge_id": edge_id},
        ).fetchone()
    return _edge_row_to_dict(row) if row else None


# ════════════════════════════════════════════════════════════════════
# SEARCH
# ════════════════════════════════════════════════════════════════════


def search_nodes(
    graph: str,
    query: str,
    search_in: Optional[List[str]] = None,
    node_types: Optional[List[str]] = None,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """Postgres parity for database.search_nodes.

    SQLite used `field LIKE '%query%'`. We mirror that with ILIKE
    (case-insensitive) — Postgres LIKE is case-sensitive by default,
    which would cause silent parity drift on mixed-case queries.
    """
    if search_in is None:
        search_in = ["name", "description"]

    # Validate field names to avoid SQL injection via the search_in
    # parameter (callers controlled by the router, but defense-in-depth).
    allowed_fields = {"name", "description", "id", "type"}
    bad = set(search_in) - allowed_fields
    if bad:
        raise ValueError(f"search_in fields not allowed: {bad}")

    engine = get_engine()
    with engine.connect() as conn:
        graph_id = _resolve_graph_id(conn, graph)

        like_clauses = [f"{field} ILIKE :q" for field in search_in]
        where = "graph_id = :graph_id AND (" + " OR ".join(like_clauses) + ")"
        params: Dict[str, Any] = {
            "graph_id": graph_id,
            "q": f"%{query}%",
            "limit": limit,
        }

        if node_types:
            placeholders = ",".join(f":t{i}" for i in range(len(node_types)))
            where += f" AND type IN ({placeholders})"
            for i, t in enumerate(node_types):
                params[f"t{i}"] = t

        rows = conn.execute(
            text(f"SELECT * FROM nodes WHERE {where} LIMIT :limit"),
            params,
        ).fetchall()

    return [_node_row_to_dict(r) for r in rows]


# ════════════════════════════════════════════════════════════════════
# STATS
# ════════════════════════════════════════════════════════════════════


def get_stats(graph: str) -> Dict[str, Any]:
    """Postgres parity for database.get_stats.

    Same nested dict shape: nodes.total, nodes.by_type, nodes.by_complexity,
    edges.total, edges.by_type, edges.avg_weight, edges.max_weight,
    edges.min_weight, most_connected.
    """
    engine = get_engine()
    with engine.connect() as conn:
        graph_id = _resolve_graph_id(conn, graph)
        gp = {"graph_id": graph_id}

        node_total = conn.execute(
            text("SELECT COUNT(*) FROM nodes WHERE graph_id = :graph_id"),
            gp,
        ).scalar_one()

        by_type_rows = conn.execute(
            text(
                "SELECT type, COUNT(*) FROM nodes WHERE graph_id = :graph_id "
                "GROUP BY type ORDER BY COUNT(*) DESC"
            ),
            gp,
        ).fetchall()
        node_by_type = {r[0]: r[1] for r in by_type_rows}

        # complexity lives in scalars JSONB after the migration.
        by_complexity_rows = conn.execute(
            text(
                "SELECT scalars->>'complexity' AS c, COUNT(*) "
                "FROM nodes WHERE graph_id = :graph_id "
                "  AND scalars->>'complexity' IS NOT NULL "
                "GROUP BY c"
            ),
            gp,
        ).fetchall()
        node_by_complexity = {r[0]: r[1] for r in by_complexity_rows}

        edge_total = conn.execute(
            text("SELECT COUNT(*) FROM edges WHERE graph_id = :graph_id"),
            gp,
        ).scalar_one()

        edge_by_type_rows = conn.execute(
            text(
                "SELECT type, COUNT(*) FROM edges WHERE graph_id = :graph_id "
                "GROUP BY type ORDER BY COUNT(*) DESC"
            ),
            gp,
        ).fetchall()
        edge_by_type = {r[0]: r[1] for r in edge_by_type_rows}

        weight_row = conn.execute(
            text(
                "SELECT AVG(weight), MAX(weight), MIN(weight) "
                "FROM edges WHERE graph_id = :graph_id"
            ),
            gp,
        ).fetchone()

        # database.py: round(avg, 2) if avg else 0; mirror that.
        avg_w = round(float(weight_row[0]), 2) if weight_row[0] is not None else 0
        max_w = float(weight_row[1]) if weight_row[1] is not None else 0
        min_w = float(weight_row[2]) if weight_row[2] is not None else 0

        # Most-connected: rank by sum of incoming + outgoing edges.
        most_connected_rows = conn.execute(
            text(
                """
                SELECT n.id, n.name, COUNT(e.id) AS conn
                FROM nodes n
                LEFT JOIN edges e
                  ON n.graph_id = e.graph_id
                 AND (n.id = e.from_node OR n.id = e.to_node)
                WHERE n.graph_id = :graph_id
                GROUP BY n.id, n.name
                ORDER BY conn DESC
                LIMIT 5
                """
            ),
            gp,
        ).fetchall()
        most_connected = [
            {"id": r[0], "name": r[1], "connections": int(r[2])}
            for r in most_connected_rows
        ]

    return {
        "nodes": {
            "total": int(node_total),
            "by_type": node_by_type,
            "by_complexity": node_by_complexity,
        },
        "edges": {
            "total": int(edge_total),
            "by_type": edge_by_type,
            "avg_weight": avg_w,
            "max_weight": max_w,
            "min_weight": min_w,
        },
        "most_connected": most_connected,
    }
