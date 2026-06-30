"""coding_expert_bridge — read-only SQLite access to gemini-KG-RAG-coding-expert.

UPGRADE 2 of lazy-coalescing-abelson Cycle 1 amendment (case study §5.2).

Why this lives in kg-factory backend (not as a stdio MCP child):
- canvas-os runs in a browser (Vite). It cannot spawn stdio MCP children.
- The composition pattern is HTTP-backend-as-proxy (Day 5 extended-tools precedent).
- This module opens coding-expert's kg_rag.db read-only and exposes 3 query
  functions: search by query, get deprecation impact for an API symbol,
  find exemplar code blocks from a shipped MVP.

The coding-expert KG schema (verified 2026-06-30 via substrate probe):
  nodes(id, name, type, content, valid_until, source_file, metadata_json)
    types: Document, Section, CodeBlock, APISymbol, Model, Feature, Pattern,
           Skill, Exemplar, MetaContext
  edges(id, from_node, to_node, type, weight, metadata_json)
    types: CONTAINS, MENTIONS_API, DEPRECATES, REPLACED_BY, SUPPORTS_FEATURE,
           EXAMPLE_OF, IMPLEMENTED_BY, USES_PATTERN, BRIDGES, INTEGRATES_WITH,
           ALWAYS_LOAD
  valid_until is the deprecation timestamp; if < now(), the node is deprecated.

Substrate truth confirmed via mcp__gemini-kg-rag__kg_stats 2026-06-30:
  1220 nodes / 1130 edges / 371 deprecated / 30 future-valid /
  schema_hash 3a8dcd2a7b2e7559
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Optional

CODING_EXPERT_DB_PATH = os.environ.get(
    "CODING_EXPERT_DB_PATH",
    str(Path.home() / "gemini-KG-RAG-coding-expert" / "kg_rag.db"),
)


def _connect() -> sqlite3.Connection:
    """Open coding-expert DB read-only. Raises if the path doesn't exist."""
    path = Path(CODING_EXPERT_DB_PATH)
    if not path.exists():
        raise FileNotFoundError(
            f"coding-expert DB not found at {path}. "
            f"Set CODING_EXPERT_DB_PATH env var or install gemini-KG-RAG-coding-expert."
        )
    # uri=True + mode=ro = read-only; no schema mutations possible
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def search(query: str, *, filter_deprecated: bool = True, limit: int = 10) -> list[dict]:
    """LIKE-based name + content search across nodes. Deprecation-filtered by default.

    The coding-expert MCP server uses hybrid retrieval (cosine + BM25 + graph_boost).
    For UPGRADE 2 (the deprecation guard surface), simple LIKE is sufficient — the
    persona-tool fires when Aria is about to scaffold something, and the substrate
    needs to surface "is the API I'm about to recommend deprecated?" not a full
    semantic search. The MCP server remains available for richer query needs.
    """
    pattern = f"%{query}%"
    sql = """
        SELECT id, name, type, source_file, valid_until,
               substr(content, 1, 240) AS content_excerpt
        FROM nodes
        WHERE (name LIKE ? OR content LIKE ?)
    """
    params: list = [pattern, pattern]
    if filter_deprecated:
        sql += " AND (valid_until IS NULL OR valid_until > date('now'))"
    sql += " LIMIT ?"
    params.append(limit)
    with _connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def get_impact(api_name: str) -> dict:
    """For a given API symbol name, return its deprecation status + replacement.

    Returns shape:
      {
        "found": bool,
        "api_name": str,
        "type": str | None,
        "valid_until": str | None,
        "deprecated": bool,
        "replacement": {"id": ..., "name": ...} | None,
        "source_file": str | None
      }
    """
    pattern = f"%{api_name}%"
    with _connect() as conn:
        # Prefer exact-name matches, then APISymbol/Model/Feature, then Documents.
        # The coding-expert corpus stores deprecation timestamps on Document nodes
        # too (e.g. gemini-3.1-flash-live.md is the canonical record for that model
        # being deprecated), so type filtering must include Document.
        row = conn.execute(
            """
            SELECT id, name, type, valid_until, source_file
            FROM nodes
            WHERE (name LIKE ? OR id LIKE ?)
              AND type IN ('APISymbol', 'Model', 'Feature', 'Document', 'Section')
            ORDER BY
              (CASE WHEN name = ? THEN 0 ELSE 1 END),
              (CASE WHEN type = 'APISymbol' THEN 0
                    WHEN type = 'Model' THEN 1
                    WHEN type = 'Feature' THEN 2
                    WHEN type = 'Document' THEN 3
                    ELSE 4 END),
              name
            LIMIT 1
            """,
            (pattern, pattern, api_name),
        ).fetchone()
        if row is None:
            return {"found": False, "api_name": api_name}
        node = dict(row)
        deprecated = node["valid_until"] is not None and node["valid_until"] < _today()
        # Find REPLACED_BY edge
        replacement = None
        if deprecated:
            rep_row = conn.execute(
                """
                SELECT n.id, n.name, n.type
                FROM edges e JOIN nodes n ON e.to_node = n.id
                WHERE e.from_node = ? AND e.type = 'REPLACED_BY'
                LIMIT 1
                """,
                (node["id"],),
            ).fetchone()
            if rep_row:
                replacement = dict(rep_row)
        return {
            "found": True,
            "api_name": node["name"],
            "type": node["type"],
            "valid_until": node["valid_until"],
            "deprecated": deprecated,
            "replacement": replacement,
            "source_file": node["source_file"],
        }


def find_exemplar(mvp_name: str, *, limit: int = 5) -> list[dict]:
    """Find Exemplar nodes (code blocks from shipped MVPs) by MVP name match.

    Known MVPs as of 2026-06-30: phaser_rpg_mvp, gemini-live-chat.
    """
    pattern = f"%{mvp_name}%"
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, name, source_file,
                   substr(content, 1, 240) AS content_excerpt
            FROM nodes
            WHERE type = 'Exemplar' AND (id LIKE ? OR source_file LIKE ? OR name LIKE ?)
            LIMIT ?
            """,
            (pattern, pattern, pattern, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def stats() -> dict:
    """Diagnostic — total nodes/edges/deprecated counts. Matches mcp__gemini-kg-rag__kg_stats shape."""
    with _connect() as conn:
        total_nodes = conn.execute("SELECT count(*) FROM nodes").fetchone()[0]
        total_edges = conn.execute("SELECT count(*) FROM edges").fetchone()[0]
        deprecated = conn.execute(
            "SELECT count(*) FROM nodes WHERE valid_until IS NOT NULL AND valid_until < date('now')"
        ).fetchone()[0]
        future_valid = conn.execute(
            "SELECT count(*) FROM nodes WHERE valid_until IS NOT NULL AND valid_until > date('now')"
        ).fetchone()[0]
    return {
        "total_nodes": total_nodes,
        "total_edges": total_edges,
        "deprecated_nodes": deprecated,
        "valid_until_future": future_valid,
        "db_path": CODING_EXPERT_DB_PATH,
    }


def _today() -> str:
    """Inline date('now') equivalent to keep get_impact's deprecated check honest."""
    from datetime import date
    return date.today().isoformat()
