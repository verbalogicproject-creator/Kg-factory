"""devhub_bridge — read-only queries over `collaboration_events` for the Atlas DevHub.

Cycle 3 Phase 3.2 (2026-06-30) of the lazy-coalescing-abelson cycles.

Backs the 6 `/api/devhub/*` endpoints exposed by main.py. Each endpoint
narrows `collaboration_events` to one panel's content:

  logs       — canvas_os.log_recorded
  commands   — canvas_os.aria_command_dispatched|completed (Cycle 1 Day 2)
  mutations  — canvas_os.{node_added,edge_added,node_removed,edge_removed,
               preset_loaded,directive_applied,lens_switched}
  journeys   — canvas_os.journey_classified (Cycle 3 Phase 3.1)
  outcomes   — canvas_os.outcome_derived (Cycle 3 Phase 3.1)
  health     — aggregate query: per-source event counts + last-seen + error count

Declarum-correct design (per Phase 3.2 plan §2.3):
- Each emission of a devhub query carries request_id + optional trace_id +
  optional parent_event_id (the coherent ID scheme declared at Phase 3.2 start)
- These IDs let DevHub panels JOIN events across the surface (click a journey →
  expand the underlying log entries via shared trace_id; chain outcome →
  trigger event via parent_event_id)
- No new tables; queries over existing collaboration_events

No mutations. No /api/atlas/* duplication (errors stay there). DevHub composes.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Optional

# Reuse the kg-factory default DB. backend/.env can override DATABASE_PATH.
DEFAULT_DB_PATH = str(
    Path(__file__).parent / os.environ.get("DATABASE_PATH_BASENAME", "integrated-kg.db")
)


def _db_path() -> str:
    # Honor DATABASE_PATH if set globally (main.py also does this), else default
    return os.environ.get("DATABASE_PATH", DEFAULT_DB_PATH)


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{_db_path()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _rows_to_dicts(rows) -> list[dict]:
    return [dict(r) for r in rows]


# ─── 6 panel queries ─────────────────────────────────────────────────────────


def query_logs(*, since_id: int = 0, limit: int = 50, level: Optional[str] = None) -> dict:
    """Logs panel. Returns recent `canvas_os.log_recorded` events.

    Optional `level` filter (debug/info/warn/error/system). Most recent first.
    """
    sql = """
        SELECT id, event_type, session_id, timestamp,
               json_extract(payload, '$.level') AS level,
               json_extract(payload, '$.source') AS source,
               json_extract(payload, '$.component') AS component,
               json_extract(payload, '$.message') AS message
        FROM collaboration_events
        WHERE event_type = 'canvas_os.log_recorded'
          AND id > ?
    """
    params: list = [since_id]
    if level:
        sql += " AND json_extract(payload, '$.level') = ?"
        params.append(level)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with _connect() as conn:
        rows = _rows_to_dicts(conn.execute(sql, params).fetchall())
    return {"rows": rows, "count": len(rows), "panel": "logs"}


def query_commands(*, since_id: int = 0, limit: int = 50, command_name: Optional[str] = None) -> dict:
    """Commands panel. Returns recent aria_command_dispatched+completed pairs.

    Pairs are joinable by request_id at the panel layer; this returns both
    halves so the UI can render lifecycle (dispatched → completed/error).
    """
    sql = """
        SELECT id, event_type, session_id, timestamp,
               json_extract(payload, '$.request_id') AS request_id,
               json_extract(payload, '$.command_name') AS command_name,
               json_extract(payload, '$.context_id') AS context_id,
               json_extract(payload, '$.outcome') AS outcome,
               json_extract(payload, '$.duration_ms') AS duration_ms,
               json_extract(payload, '$.args_summary') AS args_summary
        FROM collaboration_events
        WHERE event_type IN ('canvas_os.aria_command_dispatched', 'canvas_os.aria_command_completed')
          AND id > ?
    """
    params: list = [since_id]
    if command_name:
        sql += " AND json_extract(payload, '$.command_name') = ?"
        params.append(command_name)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with _connect() as conn:
        rows = _rows_to_dicts(conn.execute(sql, params).fetchall())
    return {"rows": rows, "count": len(rows), "panel": "commands"}


def query_mutations(*, since_id: int = 0, limit: int = 50) -> dict:
    """Mutations panel. Canvas state changes — what changed, when, by whom."""
    sql = """
        SELECT id, event_type, session_id, timestamp,
               json_extract(payload, '$.node_id') AS node_id,
               json_extract(payload, '$.node_type') AS node_type,
               json_extract(payload, '$.edge_id') AS edge_id,
               json_extract(payload, '$.source') AS source,
               json_extract(payload, '$.lens') AS lens,
               json_extract(payload, '$.preset_id') AS preset_id
        FROM collaboration_events
        WHERE event_type IN (
            'canvas_os.node_added', 'canvas_os.node_removed',
            'canvas_os.edge_added', 'canvas_os.edge_removed',
            'canvas_os.preset_loaded', 'canvas_os.directive_applied',
            'canvas_os.lens_switched'
          )
          AND id > ?
        ORDER BY id DESC
        LIMIT ?
    """
    with _connect() as conn:
        rows = _rows_to_dicts(conn.execute(sql, [since_id, limit]).fetchall())
    return {"rows": rows, "count": len(rows), "panel": "mutations"}


def query_journeys(*, since_id: int = 0, limit: int = 30) -> dict:
    """Journeys panel. Derived `canvas_os.journey_classified` events."""
    sql = """
        SELECT id, event_type, session_id, timestamp,
               json_extract(payload, '$.journey_name') AS journey_name,
               json_extract(payload, '$.event_count') AS event_count,
               json_extract(payload, '$.classification') AS classification,
               json_extract(payload, '$.summary') AS summary
        FROM collaboration_events
        WHERE event_type = 'canvas_os.journey_classified'
          AND id > ?
        ORDER BY id DESC
        LIMIT ?
    """
    with _connect() as conn:
        rows = _rows_to_dicts(conn.execute(sql, [since_id, limit]).fetchall())
    return {"rows": rows, "count": len(rows), "panel": "journeys"}


def query_outcomes(*, since_id: int = 0, limit: int = 30) -> dict:
    """Outcomes panel. Derived `canvas_os.outcome_derived` events."""
    sql = """
        SELECT id, event_type, session_id, timestamp,
               json_extract(payload, '$.outcome_name') AS outcome_name,
               json_extract(payload, '$.derived_fact') AS derived_fact,
               json_extract(payload, '$.trigger_event_count') AS trigger_event_count
        FROM collaboration_events
        WHERE event_type = 'canvas_os.outcome_derived'
          AND id > ?
        ORDER BY id DESC
        LIMIT ?
    """
    with _connect() as conn:
        rows = _rows_to_dicts(conn.execute(sql, [since_id, limit]).fetchall())
    return {"rows": rows, "count": len(rows), "panel": "outcomes"}


def query_health() -> dict:
    """Health panel. Per-source aggregate: event count, last-seen, error indicator."""
    # Group events by their canvas_os.* prefix (e.g. canvas_os.aria_command_dispatched
    # → "aria_command"); count + min/max timestamp.
    with _connect() as conn:
        rows = _rows_to_dicts(
            conn.execute(
                """
                SELECT
                  CASE
                    WHEN event_type LIKE 'canvas_os.aria_command_%' THEN 'aria_commands'
                    WHEN event_type LIKE 'canvas_os.su_%' THEN 'su_bridge'
                    WHEN event_type LIKE 'canvas_os.code_%' THEN 'coding_expert_bridge'
                    WHEN event_type LIKE 'canvas_os.architect_%' THEN 'portfolio_recall'
                    WHEN event_type LIKE 'canvas_os.atlas_self_%' THEN 'self_architecture'
                    WHEN event_type LIKE 'canvas_os.devhub_%' THEN 'devhub_bridge'
                    WHEN event_type LIKE 'canvas_os.log_%' THEN 'logger'
                    WHEN event_type LIKE 'canvas_os.journey_%' THEN 'journey_classifier'
                    WHEN event_type LIKE 'canvas_os.outcome_%' THEN 'outcome_detector'
                    WHEN event_type LIKE 'canvas_os.lens_%' OR event_type LIKE 'canvas_os.node_%'
                      OR event_type LIKE 'canvas_os.edge_%' OR event_type LIKE 'canvas_os.preset_%' THEN 'canvas_mutations'
                    WHEN event_type LIKE 'meta.error%' THEN 'errors'
                    WHEN event_type LIKE 'sag.%' THEN 'sag_internal'
                    ELSE 'other'
                  END AS source,
                  COUNT(*) AS event_count,
                  MAX(timestamp) AS last_seen,
                  MIN(timestamp) AS first_seen
                FROM collaboration_events
                WHERE event_type LIKE 'canvas_os.%' OR event_type LIKE 'meta.error%'
                  OR event_type LIKE 'sag.%'
                GROUP BY source
                ORDER BY event_count DESC
                """
            ).fetchall()
        )
        # Unresolved errors signal
        error_count = conn.execute(
            "SELECT COUNT(*) FROM collaboration_events WHERE event_type = 'meta.error_captured'"
        ).fetchone()[0]
    return {
        "sources": rows,
        "source_count": len(rows),
        "total_error_events": error_count,
        "panel": "health",
    }


def stats() -> dict:
    """Diagnostic — module health probe."""
    try:
        with _connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM collaboration_events").fetchone()[0]
            canvas_total = conn.execute(
                "SELECT COUNT(*) FROM collaboration_events WHERE event_type LIKE 'canvas_os.%'"
            ).fetchone()[0]
        return {
            "ok": True,
            "db_path": _db_path(),
            "total_events": total,
            "canvas_os_events": canvas_total,
        }
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "db_path": _db_path(), "error": str(e)}
