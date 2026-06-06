"""Postgres SAG repository — shape-parity with the SAG SQLite tables.

Introduced in Commit 5 of the cycle. Mirrors the read primitives of
backend/collaboration.py (which is SQLite-backed) so Commit 6's
repository_router can route SAG reads through this module under
KG_PERSISTENCE_BACKEND in {postgres, dual}.

Five read entry-points, modeled after the surfaces SAG itself exposes:

1. get_events(session_id, since_sequence, limit)
     /api/events?since_sequence=N catchup (Commit 12 frontend will
     consume this on WS reconnect). Reads collaboration_events table.

2. get_pending_commands(agent_id)
     /api/commands?status=pending. Reads collaboration_commands.

3. get_audit_via_events_kind(agent_id, action, limit)
     The interesting one. Reads the UNIFIED events table filtered
     WHERE kind='audit' — Shortcut #2 returns SAG audit_log shape from
     a single underlying table.

4. get_runtime_config(key)
     /api/runtime-config. Reads sag_runtime_config.

5. get_agents()
     Reads agent_registry. Used by the admin UI in /api/agents.

Each returns plain dicts matching the SQLite row_to_dict shape so the
dual-read router can compare row-by-row without a translation layer.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy import text

from db_postgres import get_engine


# ════════════════════════════════════════════════════════════════════
# Events (collaboration_events — broadcast envelope log)
# ════════════════════════════════════════════════════════════════════


def get_events(
    session_id: Optional[str] = None,
    since_sequence: Optional[int] = None,
    event_type: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """Read collaboration_events with optional filters.

    Sequence-paginated when `since_sequence` is provided — this is the
    contract Commit 12's /api/events?since_sequence=N catchup endpoint
    relies on to deliver only events the client hasn't seen.
    """
    clauses = []
    params: Dict[str, Any] = {"limit": limit}
    if session_id is not None:
        clauses.append("session_id = :session_id")
        params["session_id"] = session_id
    if since_sequence is not None:
        clauses.append("sequence > :since_sequence")
        params["since_sequence"] = since_sequence
    if event_type is not None:
        clauses.append("event_type = :event_type")
        params["event_type"] = event_type
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""

    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"SELECT * FROM collaboration_events {where} "
                f"ORDER BY sequence ASC LIMIT :limit"
            ),
            params,
        ).fetchall()
    return [dict(r._mapping) for r in rows]


# ════════════════════════════════════════════════════════════════════
# Pending commands (review queue)
# ════════════════════════════════════════════════════════════════════


def get_pending_commands(
    agent_id: Optional[str] = None,
    kind: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """Read collaboration_commands WHERE status='pending', newest first.

    `kind` filter distinguishes /api/command proposals ('command') from
    tier-4 UI directive proposals ('directive'). Stage 10b shipped this
    column in SQLite as a default-'command' ALTER; Commit 3 made it
    native-NOT NULL in the Postgres baseline.
    """
    clauses = ["status = 'pending'"]
    params: Dict[str, Any] = {"limit": limit}
    if agent_id is not None:
        clauses.append("agent_id = :agent_id")
        params["agent_id"] = agent_id
    if kind is not None:
        clauses.append("kind = :kind")
        params["kind"] = kind

    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"SELECT * FROM collaboration_commands "
                f"WHERE {' AND '.join(clauses)} "
                f"ORDER BY timestamp DESC LIMIT :limit"
            ),
            params,
        ).fetchall()
    return [dict(r._mapping) for r in rows]


# ════════════════════════════════════════════════════════════════════
# Audit (via unified events table)
# ════════════════════════════════════════════════════════════════════


def get_audit_via_events_kind(
    agent_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """Audit log shape, served from the unified `events` table.

    Reconstructs the legacy SAG audit_log row shape from
    events.kind='audit' rows. The mapping:

        events.payload->>'action'         → action
        events.payload->>'target'         → target
        events.payload->>'request_payload'→ request_payload
        events.payload->>'result'         → result
        events.payload->>'result_detail'  → result_detail

    Per-event audit metadata is canonicalized inside the JSONB payload
    rather than denormalized as separate columns. This means the schema
    can absorb new audit fields without ALTER TABLE.
    """
    clauses = ["kind = 'audit'"]
    params: Dict[str, Any] = {"limit": limit}
    if agent_id is not None:
        clauses.append("agent_id = :agent_id")
        params["agent_id"] = agent_id
    if action is not None:
        clauses.append("payload->>'action' = :action")
        params["action"] = action

    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"""
                SELECT
                  id,
                  timestamp,
                  agent_id,
                  payload->>'action'          AS action,
                  payload->>'target'          AS target,
                  payload->>'request_payload' AS request_payload,
                  payload->>'result'          AS result,
                  payload->>'result_detail'   AS result_detail
                FROM events
                WHERE {' AND '.join(clauses)}
                ORDER BY timestamp DESC
                LIMIT :limit
                """
            ),
            params,
        ).fetchall()
    return [dict(r._mapping) for r in rows]


# ════════════════════════════════════════════════════════════════════
# Runtime config (Stage 10b k/v overrides)
# ════════════════════════════════════════════════════════════════════


def get_runtime_config(key: Optional[str] = None) -> Dict[str, Any]:
    """Return runtime config as {key: value, ...}.

    When `key` is given, returns a single-entry dict (or empty if no
    such key) so callers can do `cfg.get(key)` uniformly. Without `key`
    returns ALL runtime config rows — used by /api/snapshot.
    """
    engine = get_engine()
    with engine.connect() as conn:
        if key is not None:
            row = conn.execute(
                text(
                    "SELECT value FROM sag_runtime_config WHERE key = :key"
                ),
                {"key": key},
            ).fetchone()
            return {key: row[0]} if row else {}
        rows = conn.execute(
            text("SELECT key, value FROM sag_runtime_config")
        ).fetchall()
    return {r[0]: r[1] for r in rows}


# ════════════════════════════════════════════════════════════════════
# Agents (registry)
# ════════════════════════════════════════════════════════════════════


def get_agents(active_only: bool = True) -> List[Dict[str, Any]]:
    """Read agent_registry. api_key_hash is NEVER returned by reads —
    only the hash exists at the DB layer, but even the hash should not
    cross the API boundary. /api/admin/agents masks this column upstream.
    """
    where = "WHERE active = true" if active_only else ""
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"""
                SELECT agent_id, display_name, permission_tier,
                       allowed_command_types, created_at, last_seen, active
                FROM agent_registry
                {where}
                ORDER BY created_at ASC
                """
            )
        ).fetchall()
    return [dict(r._mapping) for r in rows]
