"""SAG service — conforms to sag-event-protocol/1.0 (modules/SAG/SAG-EVENT-PROTOCOL.md).

Responsibilities:
  - Catalog of (kind, schema_version) entries (§3.3).
  - Operation calls into studio inputs (§5).
  - Deictic / general event queries (§7).
  - Direct emission of reserved-namespace kinds (meta.*, sag.*) owned by SAG itself.

Persistence: reuses collaboration_events. Extra SAG-canonical columns are added
via ALTER in _extend_sag_columns(). The existing event_type column maps to SAG's
`kind`; existing event_id maps to `id`; SAG-only fields (trace_id, source_node,
target_node, intent_user, intent_ai, caller_id, studio) are new columns.

v1 simplifications:
  - No catalog-time payload schema validation (deferred to v1.1). Kinds are
    validated for namespace + naming rules per §3.1 / §3.2 only.
  - meta.user_message / meta.assistant_message / meta.system_notice are
    bootstrap-registered by SAG itself. Pending promotion to the SAG spec proper.
  - Single-writer SQLite, matches §8.6.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SAG_PROTOCOL_VERSION = "sag-event-protocol/1.0"

# §3.2 — reserved namespaces.
RESERVED_NAMESPACES = ("sag", "meta")

# §3.1 — character rules.
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_KIND_RE = re.compile(r"^([a-z][a-z0-9_]*)\.([a-z][a-z0-9_]*)$")

# Bootstrap catalog: kinds owned by SAG itself that need to be available
# before any studio registers. Each entry: (kind, schema_version, payload_schema, intent_user_schema, intent_ai_schema).
# Schemas are stored as JSON objects but are NOT validated against in v1.
# They are documentation of the contract; v1.1 will enforce them.
_BOOTSTRAP_CATALOG: List[Tuple[str, str, Dict, Optional[Dict], Optional[Dict]]] = [
    # User-facing chat events (Hub-build §2.1; pending promotion to SAG spec).
    (
        "meta.user_message",
        "1.0",
        {"text": {"type": "string", "required": True}},
        None,
        None,
    ),
    (
        "meta.assistant_message",
        "1.0",
        {
            "text": {"type": "string", "required": True},
            "model": {"type": "string", "required": False},
        },
        None,
        None,
    ),
    (
        "meta.system_notice",
        "1.0",
        {
            "text": {"type": "string", "required": True},
            "severity": {"type": "enum", "values": ["info", "warn", "error"], "required": True},
        },
        None,
        None,
    ),
    # Cycle 5.5 — UI directive (control plane). Emitting one of these
    # tells the Hub to perform a UI action (switch tab, load template,
    # drill into a sub-graph, show a banner). The SAG-driven dogfood
    # demo at scripts/sag-dogfood-demo.py uses this to pilot the Hub
    # from the command line — proving the substrate is bidirectional
    # (events both observe and direct).
    (
        "meta.ui_directive",
        "1.0",
        {
            "action": {"type": "string", "required": True},
            "params": {"type": "object", "required": False},
        },
        None,
        None,
    ),
    # SAG lifecycle (§8.5).
    ("sag.studio_registered", "1.0", {"studio_id": {"type": "string", "required": True}}, None, None),
    ("sag.studio_registration_failed", "1.0", {"studio_id": {"type": "string", "required": True}, "reason": {"type": "string", "required": True}}, None, None),
    ("sag.studio_loaded", "1.0", {"studio_id": {"type": "string", "required": True}}, None, None),
    ("sag.studio_unloaded", "1.0", {"studio_id": {"type": "string", "required": True}}, None, None),
    ("sag.session_started", "1.0", {}, None, None),
    ("sag.session_ended", "1.0", {}, None, None),
    # SAG rejection kinds (§5.5).
    ("sag.target_not_found", "1.0", {"target": {"type": "string", "required": True}}, None, None),
    ("sag.input_not_declared", "1.0", {"input": {"type": "string", "required": True}, "declared_inputs": {"type": "list", "required": True}}, None, None),
    ("sag.emit_point_missing", "1.0", {"input": {"type": "string", "required": True}}, None, None),
    ("sag.payload_validation_failed", "1.0", {"violations": {"type": "list", "required": True}}, None, None),
    ("sag.intent_validation_failed", "1.0", {"slot": {"type": "string", "required": True}, "violations": {"type": "list", "required": True}}, None, None),
    ("sag.caller_unauthorized", "1.0", {"caller_id": {"type": "string", "required": True}}, None, None),
    ("sag.signal_routed", "1.0", {"from_studio": {"type": "string", "required": True}, "to_studio": {"type": "string", "required": True}}, None, None),
]

# Modules directory — studio discovery scans this.
REPO_ROOT = Path(__file__).resolve().parent.parent
MODULES_DIR = REPO_ROOT / "modules"


# ---------------------------------------------------------------------------
# UUIDv7 helper (§2.4)
# ---------------------------------------------------------------------------

_uuid7_lock_state = {"last_ms": 0, "counter": 0}


def uuid7() -> str:
    """Generate a UUIDv7 string per RFC 9562.

    48 bits ms timestamp + 4 bit version + 12 bits counter + 2 bit variant + 62 bits random.
    The counter rolls within the same millisecond to preserve monotonic ordering
    when multiple events land in the same ms; matches §2.4's monotonicity rule.
    """
    ms = int(time.time() * 1000)
    if ms == _uuid7_lock_state["last_ms"]:
        _uuid7_lock_state["counter"] += 1
    else:
        _uuid7_lock_state["last_ms"] = ms
        _uuid7_lock_state["counter"] = 0
    counter = _uuid7_lock_state["counter"] & 0x0FFF

    rand = bytearray(os.urandom(10))
    # First 6 bytes = ms timestamp (big-endian).
    ts = ms.to_bytes(6, "big")
    # Bytes 6-7: version (4 bits) + counter (12 bits).
    b6 = 0x70 | ((counter >> 8) & 0x0F)
    b7 = counter & 0xFF
    # Bytes 8-15: variant (2 bits) + 62 bits random.
    rand[2] = (rand[2] & 0x3F) | 0x80
    full = ts + bytes([b6, b7]) + bytes(rand[2:10])
    return str(uuid.UUID(bytes=full))


def _now_utc_iso() -> str:
    """Return microsecond-precision UTC ISO 8601 (§2.4)."""
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


# ---------------------------------------------------------------------------
# Validation helpers (§3.1, §3.2)
# ---------------------------------------------------------------------------


def _split_kind(kind: str) -> Tuple[str, str]:
    """Split a kind into (namespace, event_name). Raises ValueError on invalid."""
    m = _KIND_RE.match(kind)
    if not m:
        raise ValueError(f"invalid kind {kind!r}: must match [a-z][a-z0-9_]*\\.[a-z][a-z0-9_]*")
    return m.group(1), m.group(2)


def _validate_kind_for_emit(kind: str, owner_namespace: Optional[str]) -> None:
    """Validate a kind at emission time.

    If owner_namespace is set, the kind's namespace MUST equal it (§3.2 ownership).
    If owner_namespace is None (SAG-internal emission), reserved namespaces are
    permitted; otherwise reserved namespaces are NOT permitted for studio callers.
    """
    namespace, _ = _split_kind(kind)
    if owner_namespace is not None:
        if namespace != owner_namespace:
            raise ValueError(
                f"kind {kind!r} does not belong to owner namespace {owner_namespace!r}"
            )
        if namespace in RESERVED_NAMESPACES:
            raise ValueError(f"namespace {namespace!r} is reserved (sag.*, meta.*)")


# ─── Cycle 5.5: payload-schema enforcement (opt-in via non-empty schema) ──
# Legacy kinds registered with `{}` schemas skip validation for backwards
# compatibility. New kinds (and legacy kinds whose schema_version is bumped)
# get enforcement. This is the path documented in _BOOTSTRAP_CATALOG's
# "Schemas are stored as JSON objects but are NOT validated against in v1"
# comment — that's lifted now for any kind with a populated schema.


def _fetch_schema_for_kind(
    cursor: sqlite3.Cursor, kind: str
) -> Optional[Dict[str, Any]]:
    """Look up the payload_schema for a kind from sag_catalog.

    Returns None if the kind is not registered (caller treats as no validation).
    Returns the schema dict otherwise — may be empty `{}` for legacy kinds.
    """
    cursor.execute(
        "SELECT payload_schema FROM sag_catalog "
        "WHERE kind = ? AND deprecated_at IS NULL "
        "ORDER BY registered_at DESC LIMIT 1",
        (kind,),
    )
    row = cursor.fetchone()
    if row is None:
        return None
    try:
        return json.loads(row[0])
    except (TypeError, json.JSONDecodeError):
        return {}


def _validate_payload(
    schema: Dict[str, Any], payload: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """Validate payload against a kg-factory/1.0-shape payload_schema.

    Schema shape: {field_name: {type: 'string'|'number'|'boolean'|'list'|'object'|'enum', required: bool, values?: list}}
    Returns a list of violation dicts (empty list means OK).
    """
    violations: List[Dict[str, Any]] = []
    for field_name, field_def in schema.items():
        if not isinstance(field_def, dict):
            continue
        required = bool(field_def.get("required", False))
        expected_type = field_def.get("type")
        if field_name not in payload:
            if required:
                violations.append({"field": field_name, "issue": "missing_required"})
            continue
        value = payload[field_name]
        if expected_type == "string":
            if not isinstance(value, str):
                violations.append({
                    "field": field_name, "issue": "expected_string",
                    "got": type(value).__name__,
                })
        elif expected_type == "number":
            # bool is a subclass of int in Python; exclude it explicitly.
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                violations.append({
                    "field": field_name, "issue": "expected_number",
                    "got": type(value).__name__,
                })
        elif expected_type == "boolean":
            if not isinstance(value, bool):
                violations.append({
                    "field": field_name, "issue": "expected_boolean",
                    "got": type(value).__name__,
                })
        elif expected_type == "list":
            if not isinstance(value, list):
                violations.append({
                    "field": field_name, "issue": "expected_list",
                    "got": type(value).__name__,
                })
        elif expected_type == "object":
            if not isinstance(value, dict):
                violations.append({
                    "field": field_name, "issue": "expected_object",
                    "got": type(value).__name__,
                })
        elif expected_type == "enum":
            valid_values = field_def.get("values", [])
            if value not in valid_values:
                violations.append({
                    "field": field_name, "issue": "not_in_enum",
                    "expected": valid_values, "got": value,
                })
    return violations


def _record_validation_failure(
    cursor: sqlite3.Cursor,
    *,
    failing_kind: str,
    failing_payload: Dict[str, Any],
    violations: List[Dict[str, Any]],
    session_id: str,
    caller_id: str,
    trace_id: Optional[str],
) -> None:
    """Record a sag.payload_validation_failed event via direct INSERT —
    bypasses record_event to prevent recursive validation."""
    event_id = uuid7()
    timestamp = _now_utc_iso()
    if trace_id is None:
        trace_id = event_id
    failure_payload = {
        "failing_kind": failing_kind,
        "violations": violations,
    }
    payload_json = json.dumps(failure_payload)
    canonical = json.dumps(
        {"kind": "sag.payload_validation_failed", "payload": failure_payload},
        sort_keys=True,
        separators=(",", ":"),
    )
    content_checksum = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]
    cursor.execute(
        "SELECT COALESCE(MAX(sequence), 0) + 1 FROM collaboration_events"
    )
    sequence = cursor.fetchone()[0]
    cursor.execute(
        """
        INSERT INTO collaboration_events
        (event_id, event_type, sequence, schema_version, session_id, timestamp,
         active_profile, payload, trace_id, studio, source_node, target_node,
         intent_user, intent_ai, caller_id, source_class, content_checksum)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event_id,
            "sag.payload_validation_failed",
            sequence,
            "1.0",
            session_id,
            timestamp,
            None,
            payload_json,
            trace_id,
            "sag",
            None,
            None,
            None,
            None,
            caller_id,
            "studio_event",
            content_checksum,
        ),
    )


# ---------------------------------------------------------------------------
# Schema migration + catalog table
# ---------------------------------------------------------------------------


def _column_exists(cursor: sqlite3.Cursor, table: str, column: str) -> bool:
    cursor.execute(f"PRAGMA table_info({table})")
    return any(row[1] == column for row in cursor.fetchall())


def ensure_sag_schema(db_path: str) -> None:
    """Idempotent migration: extend collaboration_events with SAG canonical
    columns and create sag_catalog. Safe to run on every backend startup.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        # Existing collaboration_events table is created by collaboration._ensure_sag_tables().
        # Add SAG canonical fields if missing.
        new_columns = [
            ("trace_id", "TEXT"),
            ("studio", "TEXT"),
            ("source_node", "TEXT"),
            ("target_node", "TEXT"),
            ("intent_user", "TEXT"),
            ("intent_ai", "TEXT"),
            ("caller_id", "TEXT"),
            # Atlas v2 / v3-horizon §7.1 fold-in: source class tags the origin
            # of an event so future episode-layer derivations can partition by
            # how the event entered the system; content_checksum lets v3 dedup
            # detect identical (kind, payload) pairs without re-reading the row.
            ("source_class", "TEXT NOT NULL DEFAULT 'studio_event'"),
            ("content_checksum", "TEXT NOT NULL DEFAULT ''"),
        ]
        for name, sqltype in new_columns:
            if not _column_exists(cursor, "collaboration_events", name):
                cursor.execute(
                    f"ALTER TABLE collaboration_events ADD COLUMN {name} {sqltype}"
                )

        # Comprehensive-error-logging cycle 2026-06-16: extend sag_errors_dedup
        # with severity (warn/error/fatal) + recent_event_sequences (JSON
        # array of the most recent SAG sequences before the error fired —
        # a breadcrumb trail that turns each row into a replayable context).
        # `sag_errors_dedup` may not exist yet on a fresh DB; the CREATE
        # TABLE further down handles that case. We still need to run the
        # ADD COLUMNs here for already-populated DBs.
        cursor.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name='sag_errors_dedup'"
        )
        if cursor.fetchone() is not None:
            error_new_columns = [
                ("severity", "TEXT NOT NULL DEFAULT 'error'"),
                ("recent_event_sequences", "TEXT NOT NULL DEFAULT '[]'"),
            ]
            for name, sqltype in error_new_columns:
                if not _column_exists(cursor, "sag_errors_dedup", name):
                    cursor.execute(
                        f"ALTER TABLE sag_errors_dedup ADD COLUMN {name} {sqltype}"
                    )

        # Indexes for SAG query patterns.
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_sag_events_kind ON collaboration_events(event_type)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_sag_events_trace ON collaboration_events(trace_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_sag_events_target_node ON collaboration_events(target_node)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_sag_events_studio ON collaboration_events(studio)"
        )

        # Catalog table.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sag_catalog (
                kind TEXT NOT NULL,
                schema_version TEXT NOT NULL,
                payload_schema TEXT NOT NULL,
                intent_user_schema TEXT,
                intent_ai_schema TEXT,
                owner_studio TEXT NOT NULL,
                registered_at TEXT NOT NULL,
                deprecated_at TEXT,
                PRIMARY KEY (kind, schema_version)
            )
            """
        )

        # Studio registration table (§8.4).
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sag_studios (
                studio_id TEXT PRIMARY KEY,
                namespace TEXT NOT NULL UNIQUE,
                display_name TEXT,
                manifest_path TEXT,
                registered_at TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1
            )
            """
        )

        # Atlas v3-horizon §7.1 fold-in: schema-version registry per component
        # so future migrations can detect whether their migration has run.
        # `component` is a free-form key (e.g. 'sag_atlas_v0', 'atlas_memory_v1');
        # `version` increments per migration in that component's lineage.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sag_schema_versions (
                component TEXT PRIMARY KEY,
                version INTEGER NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO sag_schema_versions (component, version, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(component) DO UPDATE SET
                version = excluded.version,
                updated_at = excluded.updated_at
            """,
            ("sag_atlas_v0", 1, time.time()),
        )

        # Atlas v2 awareness tables (triple-module-plan-completion §2.1.A) —
        # studio-state snapshots and deduped error log. Mirrors the patterns
        # in /storage/emulated/0/Download/claude-projects/AI-LAB/ailab/core/awareness.py.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sag_studio_states (
                studio_id    TEXT    NOT NULL,
                session_id   TEXT    NOT NULL,
                state_data   TEXT    NOT NULL DEFAULT '{}',
                updated_at   REAL    NOT NULL,
                PRIMARY KEY (studio_id, session_id)
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_studio_states_updated "
            "ON sag_studio_states(updated_at DESC)"
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sag_errors_dedup (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                error_type    TEXT    NOT NULL,
                message       TEXT    NOT NULL,
                studio_id     TEXT    NOT NULL DEFAULT '',
                session_id    TEXT    NOT NULL DEFAULT '',
                stack_trace   TEXT    NOT NULL DEFAULT '',
                occurrences   INTEGER NOT NULL DEFAULT 1,
                first_seen    REAL    NOT NULL,
                last_seen     REAL    NOT NULL,
                resolved      INTEGER NOT NULL DEFAULT 0,
                -- 2026-06-16 comprehensive-error-logging cycle.
                -- severity: 'warn' | 'error' | 'fatal' so React deprecation
                -- warnings don't crowd actual bugs in the AtlasConsole UI.
                -- recent_event_sequences: JSON array of the N most recent
                -- SAG event sequences from this session before the error
                -- fired — a breadcrumb trail that turns each error row into
                -- a replayable context.
                severity                TEXT NOT NULL DEFAULT 'error',
                recent_event_sequences  TEXT NOT NULL DEFAULT '[]'
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_errors_dedup_unresolved "
            "ON sag_errors_dedup(resolved, last_seen DESC)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_errors_dedup_match "
            "ON sag_errors_dedup(error_type, message, studio_id)"
        )

        # Atlas v2 context-tracks (triple-module-plan-completion §2.1.B) —
        # named conversation tracks for the Hub's FL-Studio-mixer chat model.
        # Each track is one context; each model is a mixer channel. Tracks
        # store their messages durably (the chat-as-event-log surface
        # continues to work in parallel via meta.* SAG events).
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sag_contexts (
                id           TEXT    PRIMARY KEY,
                name         TEXT    NOT NULL,
                session_id   TEXT    NOT NULL,
                metadata     TEXT    NOT NULL DEFAULT '{}',
                created_at   REAL    NOT NULL,
                updated_at   REAL    NOT NULL
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_contexts_session "
            "ON sag_contexts(session_id, updated_at DESC)"
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sag_context_messages (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                context_id    TEXT    NOT NULL REFERENCES sag_contexts(id) ON DELETE CASCADE,
                role          TEXT    NOT NULL,
                content       TEXT    NOT NULL,
                model_id      TEXT    NOT NULL DEFAULT '',
                timestamp     REAL    NOT NULL,
                metadata      TEXT    NOT NULL DEFAULT '{}'
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_context_messages_context "
            "ON sag_context_messages(context_id, timestamp)"
        )
        # Atlas tables migration version. Future schema bumps (e.g. adding
        # the v3 episodes/entities/facts tables) increment this.
        cursor.execute(
            """
            INSERT INTO sag_schema_versions (component, version, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(component) DO UPDATE SET
                version = excluded.version,
                updated_at = excluded.updated_at
            """,
            ("atlas_v2_stage0", 1, time.time()),
        )

        conn.commit()

        # Bootstrap the meta.* and sag.* catalog entries owned by SAG itself.
        _bootstrap_catalog(cursor)
        conn.commit()
    finally:
        conn.close()


def _bootstrap_catalog(cursor: sqlite3.Cursor) -> None:
    """Insert SAG-owned catalog entries if not already present."""
    now = _now_utc_iso()
    for kind, version, payload_schema, intent_user_schema, intent_ai_schema in _BOOTSTRAP_CATALOG:
        cursor.execute(
            "SELECT 1 FROM sag_catalog WHERE kind = ? AND schema_version = ?",
            (kind, version),
        )
        if cursor.fetchone():
            continue
        cursor.execute(
            """
            INSERT INTO sag_catalog
            (kind, schema_version, payload_schema, intent_user_schema, intent_ai_schema, owner_studio, registered_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                kind,
                version,
                json.dumps(payload_schema),
                json.dumps(intent_user_schema) if intent_user_schema else None,
                json.dumps(intent_ai_schema) if intent_ai_schema else None,
                "_sag",
                now,
            ),
        )


# ---------------------------------------------------------------------------
# Event recording
# ---------------------------------------------------------------------------


def record_event(
    db_path: str,
    *,
    kind: str,
    session_id: str,
    caller_id: str,
    payload: Optional[Dict[str, Any]] = None,
    intent_user: Optional[Dict[str, Any]] = None,
    intent_ai: Optional[Dict[str, Any]] = None,
    source_node: Optional[str] = None,
    target_node: Optional[str] = None,
    trace_id: Optional[str] = None,
    schema_version: str = "1.0",
    owner_namespace: Optional[str] = None,
    source_class: str = "studio_event",
) -> Dict[str, Any]:
    """Record a SAG event per §2.

    Synchronous, durable, returns the full event dict including SAG-set fields
    (id, timestamp, studio, sequence). Per §8.1, the event MUST be queryable
    after this returns.

    If owner_namespace is supplied, the kind's namespace must equal it
    (studios cannot emit under other studios' namespaces, §3.2). If None,
    SAG itself is emitting (used for meta.*, sag.*, and the Hub-level paths).

    source_class is the v3-horizon §7.1 fold-in: tags the origin class so
    later episode-layer derivations can partition by how the event entered
    the system (default 'studio_event' covers all current emit paths).
    """
    _validate_kind_for_emit(kind, owner_namespace)
    namespace, _ = _split_kind(kind)
    event_id = uuid7()
    timestamp = _now_utc_iso()
    if trace_id is None:
        trace_id = event_id
    payload_json = json.dumps(payload or {})
    intent_user_json = json.dumps(intent_user) if intent_user else None
    intent_ai_json = json.dumps(intent_ai) if intent_ai else None
    # Canonical JSON of (kind, payload) — sort_keys + no whitespace makes the
    # checksum reproducible across processes regardless of dict insertion order.
    canonical = json.dumps(
        {"kind": kind, "payload": payload or {}},
        sort_keys=True,
        separators=(",", ":"),
    )
    content_checksum = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        # Cycle 5.5: opt-in payload validation. Fetch the registered schema
        # for this kind. Empty schema (legacy) → skip. Non-empty → enforce.
        registered_schema = _fetch_schema_for_kind(cursor, kind)
        if registered_schema:  # truthy means non-empty dict
            violations = _validate_payload(registered_schema, payload or {})
            if violations:
                _record_validation_failure(
                    cursor,
                    failing_kind=kind,
                    failing_payload=payload or {},
                    violations=violations,
                    session_id=session_id,
                    caller_id=caller_id,
                    trace_id=trace_id,
                )
                conn.commit()
                raise ValueError(
                    f"payload validation failed for {kind}: "
                    + "; ".join(
                        f"{v['field']}({v['issue']})" for v in violations
                    )
                )

        cursor.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM collaboration_events"
        )
        sequence = cursor.fetchone()[0]
        cursor.execute(
            """
            INSERT INTO collaboration_events
            (event_id, event_type, sequence, schema_version, session_id, timestamp,
             active_profile, payload, trace_id, studio, source_node, target_node,
             intent_user, intent_ai, caller_id, source_class, content_checksum)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                kind,
                sequence,
                schema_version,
                session_id,
                timestamp,
                None,  # active_profile (legacy; not used by SAG v1 path)
                payload_json,
                trace_id,
                namespace,
                source_node,
                target_node,
                intent_user_json,
                intent_ai_json,
                caller_id,
                source_class,
                content_checksum,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "id": event_id,
        "timestamp": timestamp,
        "session_id": session_id,
        "trace_id": trace_id,
        "kind": kind,
        "schema_version": schema_version,
        "studio": namespace,
        "source_node": source_node,
        "target_node": target_node,
        "payload": payload or {},
        "intent_user": intent_user,
        "intent_ai": intent_ai,
        "caller_id": caller_id,
        "sequence": sequence,
        "source_class": source_class,
        "content_checksum": content_checksum,
    }


# ---------------------------------------------------------------------------
# Operation calls (§5)
# ---------------------------------------------------------------------------


def operation_call(
    db_path: str,
    *,
    target: Dict[str, Any],
    input_name: str,
    payload: Dict[str, Any],
    session_id: str,
    caller_id: str,
    intent_user: Optional[Dict[str, Any]] = None,
    intent_ai: Optional[Dict[str, Any]] = None,
    trace_id: Optional[str] = None,
    from_studio: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute an operation call per §5.4.

    target shapes (§5.3 + v1 extension):
      - {"node_id": "<id>"} — direct node reference (defers to studio dispatch)
      - {"deictic": {<query>}} — deictic expression resolved via query_events
      - {"system": "sag", "kind": "<reserved>"} — v1 path for meta.*/sag.*
        emissions that have no studio target. The Hub uses this to record
        meta.user_message, meta.system_notice etc.
      - {"studio": "<id>"} together with a node_id / deictic / on its own —
        studio dispatch. v1.1 emits a sag.signal_routed fact before the
        studio's input kind event so the routing itself is auditable.

    from_studio: optional caller-side studio_id used in sag.signal_routed.
    When omitted on the studio-dispatch path, caller_id is used.

    Returns the recorded event dict on success. Raises ValueError-derived
    exceptions on rejection; the caller (FastAPI handler) is responsible for
    converting these to HTTP 400/404 AND emitting the corresponding sag.*
    rejection event (this function emits the rejection event itself before
    raising, so the rejection is recorded as a fact per §5.5).
    """
    # v1 SAG-owned reserved-namespace path: no studio dispatch, direct emit.
    if target.get("system") == "sag":
        kind = target.get("kind")
        if not kind:
            raise ValueError("system='sag' target requires 'kind'")
        # The 'input_name' for SAG-owned kinds is purely informational at v1;
        # we accept any string but require the kind to be in the catalog.
        if not _catalog_has(db_path, kind):
            _record_rejection(
                db_path,
                rejection_kind="sag.input_not_declared",
                trace_id=trace_id,
                session_id=session_id,
                caller_id=caller_id,
                payload={"input": kind, "declared_inputs": _catalog_kinds(db_path)},
            )
            raise CallRejected(f"kind {kind!r} is not in the SAG catalog")
        return record_event(
            db_path,
            kind=kind,
            session_id=session_id,
            caller_id=caller_id,
            payload=payload,
            intent_user=intent_user,
            intent_ai=intent_ai,
            trace_id=trace_id,
            owner_namespace=None,  # SAG-internal emission
        )

    # Studio operation call path: deictic resolution + dispatch.
    # v1.1: dispatch records the call as a fact + emits sag.signal_routed.
    # Handler dispatch is deferred to v1.2.
    if "deictic" in target:
        resolved = resolve_deictic(db_path, target["deictic"], session_id=session_id)
        if not resolved:
            _record_rejection(
                db_path,
                rejection_kind="sag.target_not_found",
                trace_id=trace_id,
                session_id=session_id,
                caller_id=caller_id,
                payload={"target": json.dumps(target)},
            )
            raise CallRejected("deictic target resolved to no event")
        target_node = resolved[0].get("target_node")
    elif "node_id" in target:
        target_node = target["node_id"]
    elif "studio" in target:
        # Studio-only dispatch — no node-level addressing. Used for pure
        # cross-studio messaging where the receiving studio doesn't address
        # graph nodes (e.g. a skill catalog reacting to a select_skills input).
        target_node = None
    else:
        raise ValueError("target must specify one of: system, deictic, node_id, studio")

    # In v1.1, the operation call's kind is derived from the input_name with
    # a "<studio>.<input_name>" shape. The studio_id MUST be supplied as
    # target.studio for this path. Before recording the studio's input kind,
    # emit a sag.signal_routed event so the cross-studio routing itself
    # becomes a queryable fact (closes the v1 "routing is invisible" gap).
    studio_id = target.get("studio")
    if not studio_id:
        raise ValueError("studio operation call requires target.studio")

    # v1.2 gap close (poc-seam-d/REVIEW.md §1.5): validate that the target
    # studio_id is actually registered in sag_studios. Without this, a typo
    # in target.studio silently creates a new namespace's events; voice
    # transcripts in Stage 1 would otherwise spawn ghost studios on misheard
    # words. Rejection emits sag.target_not_found and raises CallRejected so
    # the FastAPI layer returns HTTP 400 with a clear message.
    _check_conn = sqlite3.connect(db_path)
    try:
        _studio_row = _check_conn.execute(
            "SELECT namespace FROM sag_studios WHERE studio_id = ? AND active = 1",
            (studio_id,),
        ).fetchone()
    finally:
        _check_conn.close()
    if _studio_row is None:
        _record_rejection(
            db_path,
            rejection_kind="sag.target_not_found",
            trace_id=trace_id,
            session_id=session_id,
            caller_id=caller_id,
            payload={
                "target": json.dumps(target),
                "reason": "studio_id not registered in sag_studios",
            },
        )
        raise CallRejected(
            f"studio_id {studio_id!r} not registered in sag_studios; "
            "call register_studio first"
        )

    kind = f"{studio_id}.{input_name}"

    # If the caller didn't generate a trace_id, generate one here so the
    # signal_routed + input-kind events share it.
    if trace_id is None:
        trace_id = uuid7()

    # Routing fact first (same trace_id propagates to the input event).
    record_event(
        db_path,
        kind="sag.signal_routed",
        session_id=session_id,
        caller_id=caller_id,
        payload={
            "from_studio": from_studio or caller_id,
            "to_studio": studio_id,
            "input": input_name,
        },
        target_node=target_node,
        trace_id=trace_id,
        owner_namespace=None,  # SAG-internal emission
    )

    return record_event(
        db_path,
        kind=kind,
        session_id=session_id,
        caller_id=caller_id,
        payload=payload,
        intent_user=intent_user,
        intent_ai=intent_ai,
        target_node=target_node,
        trace_id=trace_id,
        owner_namespace=studio_id,
    )


class CallRejected(Exception):
    """Raised when an operation call is rejected. The rejection event has already
    been recorded; the caller should return 4xx with this exception's message."""


def _record_rejection(
    db_path: str,
    *,
    rejection_kind: str,
    trace_id: Optional[str],
    session_id: str,
    caller_id: str,
    payload: Dict[str, Any],
) -> None:
    """Record a sag.* rejection event per §5.5."""
    record_event(
        db_path,
        kind=rejection_kind,
        session_id=session_id,
        caller_id=caller_id,
        payload=payload,
        trace_id=trace_id,
        owner_namespace=None,
    )


# ---------------------------------------------------------------------------
# Catalog queries
# ---------------------------------------------------------------------------


def _catalog_has(db_path: str, kind: str) -> bool:
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM sag_catalog WHERE kind = ?", (kind,))
        return cursor.fetchone() is not None
    finally:
        conn.close()


def _catalog_kinds(db_path: str) -> List[str]:
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT kind FROM sag_catalog ORDER BY kind")
        return [row[0] for row in cursor.fetchall()]
    finally:
        conn.close()


def list_catalog(db_path: str) -> List[Dict[str, Any]]:
    """Return all catalog entries. Used by the Hub's browser pane."""
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT kind, schema_version, payload_schema, intent_user_schema,
                   intent_ai_schema, owner_studio, registered_at, deprecated_at
            FROM sag_catalog
            ORDER BY kind, schema_version
            """
        )
        return [
            {
                "kind": r[0],
                "schema_version": r[1],
                "payload_schema": json.loads(r[2]),
                "intent_user_schema": json.loads(r[3]) if r[3] else None,
                "intent_ai_schema": json.loads(r[4]) if r[4] else None,
                "owner_studio": r[5],
                "registered_at": r[6],
                "deprecated_at": r[7],
            }
            for r in cursor.fetchall()
        ]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Query API (§7)
# ---------------------------------------------------------------------------


def query_events(
    db_path: str,
    *,
    scope: Dict[str, Any],
    filter: Optional[Dict[str, Any]] = None,
    ordering: str = "desc",
    limit: int = 1,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """Execute a structured §7 query and return the matching events.

    scope: one of {"session": "<id>" | "current"} or {"trace": "<id>"}.
    filter: optional dict per §7.4 (kind, target_node, source_node, caller_id,
            time_window, intent_user, intent_ai, payload).
    ordering: 'asc' or 'desc' (default desc per §7.6).
    limit: positive int. 0 means unlimited.
    offset: non-negative int.

    Returns a list (possibly empty) of complete event records per §2.
    """
    if ordering not in ("asc", "desc"):
        raise ValueError(f"ordering must be 'asc' or 'desc', got {ordering!r}")

    where: List[str] = []
    params: List[Any] = []

    # Scope.
    if "session" in scope:
        session = scope["session"]
        if session == "current":
            # "current" has no meaning at the storage layer — caller MUST
            # supply a concrete session_id when constructing the query.
            raise ValueError("scope.session must be a concrete session_id, not 'current'")
        where.append("session_id = ?")
        params.append(session)
    elif "trace" in scope:
        where.append("trace_id = ?")
        params.append(scope["trace"])
    else:
        raise ValueError("scope must specify either 'session' or 'trace'")

    # Filters.
    if filter:
        kind = filter.get("kind")
        if kind:
            if "*" in kind:
                like = kind.replace("*", "%")
                where.append("event_type LIKE ?")
                params.append(like)
            else:
                where.append("event_type = ?")
                params.append(kind)
        for col_alias, sql_col in (
            ("target_node", "target_node"),
            ("source_node", "source_node"),
            ("caller_id", "caller_id"),
        ):
            val = filter.get(col_alias)
            if val is not None:
                where.append(f"{sql_col} = ?")
                params.append(val)
        tw = filter.get("time_window")
        if tw:
            start = tw.get("start")
            end = tw.get("end")
            if start:
                where.append("timestamp >= ?")
                params.append(start)
            if end:
                where.append("timestamp <= ?")
                params.append(end)
        # JSON-field predicates (intent_user/intent_ai/payload).
        # SQLite json_extract is used for equality matching only in v1.
        for json_col in ("intent_user", "intent_ai", "payload"):
            predicate = filter.get(json_col)
            if not predicate:
                continue
            for field, expected in predicate.items():
                if isinstance(expected, dict):
                    # Comparison operators (lt/le/gt/ge/eq/ne) for numeric.
                    for op, value in expected.items():
                        sql_op = {"eq": "=", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}[op]
                        where.append(f"json_extract({json_col}, '$.{field}') {sql_op} ?")
                        params.append(value)
                else:
                    where.append(f"json_extract({json_col}, '$.{field}') = ?")
                    params.append(expected)

    sql = (
        "SELECT event_id, timestamp, session_id, trace_id, event_type, "
        "schema_version, studio, source_node, target_node, payload, "
        "intent_user, intent_ai, caller_id, sequence "
        "FROM collaboration_events"
    )
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += f" ORDER BY sequence {'DESC' if ordering == 'desc' else 'ASC'}"
    if limit > 0:
        sql += " LIMIT ?"
        params.append(limit)
        if offset > 0:
            sql += " OFFSET ?"
            params.append(offset)

    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        rows = cursor.fetchall()
    finally:
        conn.close()

    return [_row_to_event(r) for r in rows]


def _row_to_event(row: tuple) -> Dict[str, Any]:
    return {
        "id": row[0],
        "timestamp": row[1],
        "session_id": row[2],
        "trace_id": row[3],
        "kind": row[4],
        "schema_version": row[5],
        "studio": row[6],
        "source_node": row[7],
        "target_node": row[8],
        "payload": json.loads(row[9]) if row[9] else {},
        "intent_user": json.loads(row[10]) if row[10] else None,
        "intent_ai": json.loads(row[11]) if row[11] else None,
        "caller_id": row[12],
        "sequence": row[13],
    }


# ---------------------------------------------------------------------------
# Deictic resolution (§7)
# ---------------------------------------------------------------------------


_NAMED_SHORTCUTS = {
    "last_touch",
    "last_n_touches",
    "nth_last_touch",
    "last_touch_of_kind",
    "last_touch_on_node",
    "events_in_trace",
    "events_in_session",
    "last_touch_with_intent",
}


def resolve_deictic(
    db_path: str,
    query: Dict[str, Any],
    *,
    session_id: str,
) -> List[Dict[str, Any]]:
    """Resolve a deictic query and return matching events (§7).

    Accepts either a structured query (with scope/filter/ordering/limit/offset)
    or a named shortcut dict like {"shortcut": "last_touch"} per §7.6.
    `session_id` provides the value for the "current" scope sentinel.
    """
    if "shortcut" in query:
        return _resolve_shortcut(db_path, query, session_id=session_id)

    # Structured query: substitute session=current if used.
    scope = dict(query.get("scope", {}))
    if scope.get("session") == "current":
        scope["session"] = session_id
    return query_events(
        db_path,
        scope=scope,
        filter=query.get("filter"),
        ordering=query.get("ordering", "desc"),
        limit=query.get("limit", 1),
        offset=query.get("offset", 0),
    )


def _resolve_shortcut(
    db_path: str,
    query: Dict[str, Any],
    *,
    session_id: str,
) -> List[Dict[str, Any]]:
    """Desugar a named shortcut per §7.6 and execute."""
    name = query["shortcut"]
    args = query.get("args", {})
    if name not in _NAMED_SHORTCUTS:
        raise ValueError(f"unknown deictic shortcut {name!r}")

    if name == "last_touch":
        return query_events(db_path, scope={"session": session_id}, ordering="desc", limit=1)
    if name == "last_n_touches":
        n = int(args.get("n", 1))
        return query_events(db_path, scope={"session": session_id}, ordering="desc", limit=n)
    if name == "nth_last_touch":
        n = int(args.get("n", 1))
        return query_events(db_path, scope={"session": session_id}, ordering="desc", limit=1, offset=max(0, n - 1))
    if name == "last_touch_of_kind":
        kind = args.get("kind")
        if not kind:
            raise ValueError("last_touch_of_kind requires args.kind")
        return query_events(db_path, scope={"session": session_id}, filter={"kind": kind}, ordering="desc", limit=1)
    if name == "last_touch_on_node":
        node_id = args.get("node_id")
        if not node_id:
            raise ValueError("last_touch_on_node requires args.node_id")
        return query_events(db_path, scope={"session": session_id}, filter={"target_node": node_id}, ordering="desc", limit=1)
    if name == "events_in_trace":
        trace_id = args.get("trace_id")
        if not trace_id:
            raise ValueError("events_in_trace requires args.trace_id")
        return query_events(db_path, scope={"trace": trace_id}, ordering="asc", limit=int(args.get("limit", 1000)))
    if name == "events_in_session":
        target_session = args.get("session_id", session_id)
        return query_events(db_path, scope={"session": target_session}, ordering="asc", limit=int(args.get("limit", 1000)))
    if name == "last_touch_with_intent":
        slot = args.get("slot")
        predicate = args.get("predicate", {})
        if slot not in ("intent_user", "intent_ai"):
            raise ValueError("last_touch_with_intent requires slot in {intent_user, intent_ai}")
        return query_events(
            db_path,
            scope={"session": session_id},
            filter={slot: predicate},
            ordering="desc",
            limit=1,
        )
    # Unreachable; the membership check above covers all cases.
    raise AssertionError(f"shortcut {name!r} not handled")


# ---------------------------------------------------------------------------
# Studio discovery
# ---------------------------------------------------------------------------


def list_studios(db_path: str) -> List[Dict[str, Any]]:
    """Discover studios under modules/*/.

    Returns one entry per directory under modules/. For each, attempts to read
    a manifest (manifest.nof.md, concept.md, or main-concept.md) and exposes
    whatever metadata is parseable. Stubs are honest: studios without a manifest
    return manifest_status="missing".
    """
    if not MODULES_DIR.exists():
        return []

    # Pull registered-studio rows so we can join.
    registered = _get_registered_studios(db_path)
    registered_by_id = {s["studio_id"]: s for s in registered}

    studios: List[Dict[str, Any]] = []
    for child in sorted(MODULES_DIR.iterdir()):
        if not child.is_dir():
            continue
        studio_id = child.name
        manifest_info = _find_manifest(child)
        entry = {
            "studio_id": studio_id,
            "directory": str(child.relative_to(REPO_ROOT)),
            "manifest_status": manifest_info["status"],
            "manifest_path": manifest_info["path"],
            "display_name": manifest_info.get("display_name") or studio_id,
            "description": manifest_info.get("description"),
            "registered": studio_id in registered_by_id,
        }
        if studio_id in registered_by_id:
            entry["registered_at"] = registered_by_id[studio_id]["registered_at"]
            entry["namespace"] = registered_by_id[studio_id]["namespace"]
        studios.append(entry)
    return studios


def get_manifest(studio_id: str) -> Optional[Dict[str, Any]]:
    """Return the parsed manifest of one studio, or None if missing.

    v1 manifest parsing: extracts YAML frontmatter and the philosophy/description.
    Full NOF §4 catalog parsing is deferred until a real NOF file appears.
    """
    if not _NAME_RE.match(studio_id) and studio_id not in {s.name for s in MODULES_DIR.iterdir() if s.is_dir()}:
        # Allow dashes in directory names (e.g. agentic-studio, rag-graph-pipeline).
        # The studio_id directly matches a directory name.
        pass
    studio_dir = MODULES_DIR / studio_id
    if not studio_dir.is_dir():
        return None
    manifest_info = _find_manifest(studio_dir)
    if manifest_info["status"] == "missing":
        return {
            "studio_id": studio_id,
            "manifest_status": "missing",
            "directory": str(studio_dir.relative_to(REPO_ROOT)),
            "raw_content": None,
            "frontmatter": None,
            "sag_catalog": [],
        }
    path = REPO_ROOT / manifest_info["path"]
    raw = path.read_text(encoding="utf-8")
    return {
        "studio_id": studio_id,
        "manifest_status": manifest_info["status"],
        "directory": str(studio_dir.relative_to(REPO_ROOT)),
        "manifest_path": manifest_info["path"],
        "raw_content": raw,
        "frontmatter": _parse_frontmatter(raw),
        "sag_catalog": _parse_sag_catalog_section(raw),
    }


def _find_manifest(studio_dir: Path) -> Dict[str, Any]:
    """Locate a manifest file in a studio directory. Preference order:
    *.nof.md, manifest.nof.md, concept.md, main-concept.md.

    Returns dict with keys: status, path, display_name (optional), description (optional).
    """
    candidates = sorted(studio_dir.glob("*.nof.md")) + [
        studio_dir / "manifest.nof.md",
        studio_dir / "concept.md",
        studio_dir / "main-concept.md",
    ]
    for p in candidates:
        if p.exists() and p.is_file():
            text = p.read_text(encoding="utf-8")
            fm = _parse_frontmatter(text)
            return {
                "status": "found" if p.suffix == ".md" and "nof" in p.name else "informal",
                "path": str(p.relative_to(REPO_ROOT)),
                "display_name": fm.get("name") if fm else None,
                "description": fm.get("description") if fm else _first_paragraph(text),
            }
    return {"status": "missing", "path": None}


def _parse_frontmatter(text: str) -> Optional[Dict[str, Any]]:
    """Extract YAML frontmatter as a dict. Returns None if absent.

    Uses a minimal parser to avoid a YAML dependency. Only handles top-level
    key: value pairs (strings, ints, booleans). Lists/maps are kept as raw strings.
    """
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    block = text[3:end].strip()
    result: Dict[str, Any] = {}
    current_key: Optional[str] = None
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith(" ") and current_key:
            # continuation of a list/map; store raw.
            result.setdefault(current_key + "_raw", "")
            result[current_key + "_raw"] += line + "\n"
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        elif value.lower() in ("true", "false"):
            value = value.lower() == "true"
        elif value.isdigit():
            value = int(value)
        elif not value:
            value = None
        result[key] = value
        current_key = key
    return result if result else None


def _parse_sag_catalog_section(text: str) -> List[Dict[str, Any]]:
    """Extract entries under a '## SAG Catalog' section.

    v1: returns the raw block text per-entry; structured parsing is deferred
    to when at least one studio actually declares a catalog.
    """
    lines = text.splitlines()
    in_section = False
    entries: List[Dict[str, Any]] = []
    buffer: List[str] = []
    for line in lines:
        if line.strip().startswith("## SAG Catalog"):
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if in_section:
            if line.startswith("- "):
                if buffer:
                    entries.append({"raw": "\n".join(buffer)})
                buffer = [line]
            elif buffer:
                buffer.append(line)
    if buffer:
        entries.append({"raw": "\n".join(buffer)})
    return entries


def _first_paragraph(text: str) -> Optional[str]:
    """Return the first non-empty, non-frontmatter, non-heading paragraph."""
    in_fm = text.startswith("---")
    fm_closed = not in_fm
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if in_fm and not fm_closed:
            if line == "---":
                fm_closed = True
            continue
        if not line:
            continue
        if line.startswith("#"):
            continue
        return line[:280]
    return None


# ---------------------------------------------------------------------------
# Studio registration (§8.4)
# ---------------------------------------------------------------------------


def _get_registered_studios(db_path: str) -> List[Dict[str, Any]]:
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT studio_id, namespace, display_name, manifest_path, registered_at, active "
            "FROM sag_studios WHERE active = 1"
        )
        return [
            {
                "studio_id": r[0],
                "namespace": r[1],
                "display_name": r[2],
                "manifest_path": r[3],
                "registered_at": r[4],
                "active": bool(r[5]),
            }
            for r in cursor.fetchall()
        ]
    finally:
        conn.close()


def register_studio(
    db_path: str,
    *,
    studio_id: str,
    namespace: str,
    display_name: Optional[str] = None,
    manifest_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Register a studio per §8.4. v1 simplification: no Phase 1 NOF parse
    (the caller must have parsed and validated upstream). This function
    handles Phases 2-4 (Submit, Validate, Commit).

    Returns dict with studio_id, namespace, registered_at, and the recorded
    sag.studio_registered event.
    """
    if not _NAME_RE.match(namespace):
        raise ValueError(f"namespace {namespace!r} does not match [a-z][a-z0-9_]*")
    if namespace in RESERVED_NAMESPACES:
        raise ValueError(f"namespace {namespace!r} is reserved")

    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        # Check namespace uniqueness.
        cursor.execute(
            "SELECT studio_id FROM sag_studios WHERE namespace = ? AND active = 1",
            (namespace,),
        )
        existing = cursor.fetchone()
        if existing and existing[0] != studio_id:
            raise ValueError(
                f"namespace {namespace!r} already owned by studio {existing[0]!r}"
            )
        now = _now_utc_iso()
        cursor.execute(
            """
            INSERT OR REPLACE INTO sag_studios
            (studio_id, namespace, display_name, manifest_path, registered_at, active)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (studio_id, namespace, display_name, manifest_path, now),
        )
        conn.commit()
    finally:
        conn.close()

    event = record_event(
        db_path,
        kind="sag.studio_registered",
        session_id="_sag_system",
        caller_id="_sag",
        payload={"studio_id": studio_id, "namespace": namespace},
        owner_namespace=None,
    )
    return {
        "studio_id": studio_id,
        "namespace": namespace,
        "registered_at": now,
        "event": event,
    }


# ---------------------------------------------------------------------------
# Atlas helpers — awareness backend (§2.1.A of triple-module-plan-completion).
# ---------------------------------------------------------------------------


# Per-process snapshot cache. 1-second TTL keyed by (db, session, limits)
# mitigates R12 (snapshot endpoint becoming a hot path under Aria + Hub +
# Claude all polling). Replaced by a proper cache once dogfood shows pressure.
_atlas_snapshot_cache: Dict[Tuple[Any, ...], Tuple[float, Dict[str, Any]]] = {}


def get_atlas_snapshot(
    db_path: str,
    *,
    session_id: str,
    limit_events: int = 30,
    limit_errors: int = 10,
) -> Dict[str, Any]:
    """Return the Atlas awareness snapshot for one session.

    Mirrors awareness.py:get_full_snapshot() shape: studios dict, recent
    events, unresolved errors, stats. The 1-second cache means N pollers
    on the same session share one DB read per second. See completion doc
    §2.1.A.
    """
    cache_key = (db_path, session_id, limit_events, limit_errors)
    now_s = int(time.monotonic())
    cached = _atlas_snapshot_cache.get(cache_key)
    if cached and cached[0] == now_s:
        return cached[1]

    conn = sqlite3.connect(db_path)
    try:
        studios: Dict[str, Dict[str, Any]] = {}
        for sid, state_json, updated_at in conn.execute(
            "SELECT studio_id, state_data, updated_at FROM sag_studio_states "
            "WHERE session_id = ?",
            (session_id,),
        ).fetchall():
            try:
                state_data = json.loads(state_json) if state_json else {}
            except json.JSONDecodeError:
                state_data = {"_raw": state_json}
            studios[sid] = {"state_data": state_data, "updated_at": updated_at}

        unresolved_errors = [
            {
                "id": r[0],
                "error_type": r[1],
                "message": r[2],
                "studio_id": r[3],
                "session_id": r[4],
                "stack_trace": r[5],
                "occurrences": r[6],
                "first_seen": r[7],
                "last_seen": r[8],
            }
            for r in conn.execute(
                "SELECT id, error_type, message, studio_id, session_id, "
                "stack_trace, occurrences, first_seen, last_seen "
                "FROM sag_errors_dedup "
                "WHERE resolved = 0 ORDER BY last_seen DESC LIMIT ?",
                (limit_errors,),
            ).fetchall()
        ]

        n_studios_in_session = conn.execute(
            "SELECT COUNT(*) FROM sag_studio_states WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
        n_events_in_session = conn.execute(
            "SELECT COUNT(*) FROM collaboration_events WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
        n_unresolved = conn.execute(
            "SELECT COUNT(*) FROM sag_errors_dedup WHERE resolved = 0"
        ).fetchone()[0]
    finally:
        conn.close()

    try:
        recent_events = query_events(
            db_path, scope={"session": session_id}, limit=limit_events
        )
    except ValueError:
        recent_events = []

    snapshot = {
        "timestamp": time.time(),
        "session_id": session_id,
        "studios": studios,
        "recent_events": recent_events,
        "unresolved_errors": unresolved_errors,
        "stats": {
            "studios_in_session": n_studios_in_session,
            "events_in_session": n_events_in_session,
            "unresolved_errors": n_unresolved,
        },
    }
    _atlas_snapshot_cache[cache_key] = (now_s, snapshot)
    return snapshot


# ---------------------------------------------------------------------------
# Atlas context-tracks (§2.1.B of triple-module-plan-completion).
# Each context is a named conversation track in the Hub's FL-Studio-mixer
# chat model. Tracks store their messages durably; the chat-as-event-log
# surface continues to work in parallel via meta.* SAG events.
# ---------------------------------------------------------------------------


def create_context(
    db_path: str,
    *,
    name: str,
    session_id: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create a new context-track. Returns the new id + metadata."""
    context_id = str(uuid.uuid4())
    now = time.time()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "INSERT INTO sag_contexts (id, name, session_id, metadata, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (context_id, name, session_id, json.dumps(metadata or {}), now, now),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": context_id,
        "name": name,
        "session_id": session_id,
        "metadata": metadata or {},
        "created_at": now,
        "updated_at": now,
    }


def list_contexts(db_path: str, *, session_id: str) -> List[Dict[str, Any]]:
    """List context-tracks for a session, most-recently-updated first."""
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT id, name, session_id, metadata, created_at, updated_at "
            "FROM sag_contexts WHERE session_id = ? ORDER BY updated_at DESC",
            (session_id,),
        ).fetchall()
    finally:
        conn.close()
    return [
        {
            "id": r[0],
            "name": r[1],
            "session_id": r[2],
            "metadata": json.loads(r[3]) if r[3] else {},
            "created_at": r[4],
            "updated_at": r[5],
        }
        for r in rows
    ]


def append_message(
    db_path: str,
    *,
    context_id: str,
    role: str,
    content: str,
    model_id: str = "",
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Append one message to a context-track. Bumps the context's updated_at.

    Validates context_id exists (404-style — ValueError surfaced as HTTP 404
    by the caller). Returns the inserted message row.
    """
    now = time.time()
    conn = sqlite3.connect(db_path)
    try:
        if conn.execute(
            "SELECT 1 FROM sag_contexts WHERE id = ?", (context_id,)
        ).fetchone() is None:
            raise ValueError(f"context {context_id!r} not found")
        cur = conn.execute(
            "INSERT INTO sag_context_messages "
            "(context_id, role, content, model_id, timestamp, metadata) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (context_id, role, content, model_id, now, json.dumps(metadata or {})),
        )
        msg_id = cur.lastrowid
        conn.execute(
            "UPDATE sag_contexts SET updated_at = ? WHERE id = ?", (now, context_id)
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": msg_id,
        "context_id": context_id,
        "role": role,
        "content": content,
        "model_id": model_id,
        "timestamp": now,
        "metadata": metadata or {},
    }


def read_messages(
    db_path: str,
    *,
    context_id: str,
    limit: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Read messages from a context-track in timestamp ASC order.

    No 404 on unknown context_id — an empty list is a valid answer (the
    caller decided to read whatever is there). Callers needing existence
    semantics should hit list_contexts first.
    """
    sql = (
        "SELECT id, context_id, role, content, model_id, timestamp, metadata "
        "FROM sag_context_messages WHERE context_id = ? ORDER BY timestamp ASC"
    )
    params: List[Any] = [context_id]
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    return [
        {
            "id": r[0],
            "context_id": r[1],
            "role": r[2],
            "content": r[3],
            "model_id": r[4],
            "timestamp": r[5],
            "metadata": json.loads(r[6]) if r[6] else {},
        }
        for r in rows
    ]


def export_context_as_claude_jsonl(
    db_path: str,
    *,
    context_id: str,
) -> str:
    """Render a context-track as a Claude-shaped .jsonl string.

    Shape (one JSON object per line, no trailing newline):
      {"type": "message", "role": "<role>", "content": "<content>",
       "model": "<model_id>", "timestamp": <float>, "metadata": {...}}

    Note: this is the *minimal canonical* shape — inspectable in a terminal
    and parseable by any line-oriented tool. It is NOT byte-identical to
    Claude Code's internal transcript format (which carries parentUuid
    chains + a sessionId envelope per line). Stage 5 (claude-bridge studio)
    is the slot for full bidirectional resume. For Stage 0 / AC-S0-18 the
    user-visible promise is "you can pipe this into a Claude session as
    context" — verified by piping into `claude --print` with the .jsonl
    text as a leading user message block.
    """
    msgs = read_messages(db_path, context_id=context_id)
    if not msgs:
        # Distinguish empty-context from unknown-context. read_messages is
        # permissive; we need the strict check here so callers see 404.
        conn = sqlite3.connect(db_path)
        try:
            exists = conn.execute(
                "SELECT 1 FROM sag_contexts WHERE id = ?", (context_id,)
            ).fetchone()
        finally:
            conn.close()
        if exists is None:
            raise ValueError(f"context {context_id!r} not found")
    lines = []
    for m in msgs:
        lines.append(
            json.dumps(
                {
                    "type": "message",
                    "role": m["role"],
                    "content": m["content"],
                    "model": m["model_id"],
                    "timestamp": m["timestamp"],
                    "metadata": m.get("metadata", {}),
                },
                ensure_ascii=False,
            )
        )
    return "\n".join(lines)


def delete_context(db_path: str, *, context_id: str) -> Dict[str, Any]:
    """Delete a context-track and all its messages.

    Enables PRAGMA foreign_keys=ON on this connection so the schema's
    ON DELETE CASCADE on sag_context_messages.context_id fires. Returns
    a small dict naming how many messages were dropped (audit-friendly).
    """
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        if conn.execute(
            "SELECT 1 FROM sag_contexts WHERE id = ?", (context_id,)
        ).fetchone() is None:
            raise ValueError(f"context {context_id!r} not found")
        n_messages = conn.execute(
            "SELECT COUNT(*) FROM sag_context_messages WHERE context_id = ?",
            (context_id,),
        ).fetchone()[0]
        conn.execute("DELETE FROM sag_contexts WHERE id = ?", (context_id,))
        conn.commit()
    finally:
        conn.close()
    return {"deleted": context_id, "messages_dropped": n_messages}


_VALID_SEVERITIES = {"warn", "error", "fatal"}


def record_error(
    db_path: str,
    *,
    error_type: str,
    message: str,
    studio_id: str = "",
    session_id: str = "",
    stack_trace: str = "",
    severity: str = "error",
    recent_event_sequences: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """Record an error with deduplication on (error_type, message, studio_id).

    SQLite has no portable INSERT ... ON CONFLICT for partial uniqueness
    without a UNIQUE constraint we deliberately omitted (the (error_type,
    message, studio_id, resolved=0) natural key is index-supported but not
    unique-enforced — duplicate rows would be a bug we want to *see* if it
    happens, not silently merge). Hence select-then-update-or-insert.

    Repeat errors increment `occurrences` + bump `last_seen`. The first
    row's `stack_trace`, `session_id`, `severity`, `recent_event_sequences`,
    and `first_seen` are preserved — the diagnostic record is the *first*
    occurrence's context, not the latest.

    2026-06-16 comprehensive-error-logging cycle:
      - severity: 'warn' | 'error' | 'fatal' (default 'error'). Bad values
        normalised to 'error'.
      - recent_event_sequences: optional list of SAG sequences the Hub saw
        just before the error fired. Stored as JSON. Bounded at 10 entries
        server-side regardless of what the caller sends.
      - On dedup=False (newly-seen error), also writes a
        `meta.error_captured` event to collaboration_events so session
        replays surface the error in the chronological timeline rather
        than only via the side-table query. Skipped on dedup=True so
        repeat errors don't flood the events log.
    """
    if severity not in _VALID_SEVERITIES:
        severity = "error"
    seqs = list(recent_event_sequences or [])[-10:]  # cap at 10
    seqs_json = json.dumps([int(s) for s in seqs if isinstance(s, (int, float))])
    now = time.time()

    # Phase 1: write the dedup row inside its own connection scope. This
    # transaction MUST close before we attempt to emit the
    # meta.error_captured SAG event — SQLite serializes writes per file,
    # and opening a second connection while this one still has an open
    # transaction triggers "database is locked" (observed 2026-06-16
    # diagnosis cycle). The emit happens in phase 2 below, after the
    # connection here closes.
    should_emit_meta = False
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, occurrences FROM sag_errors_dedup "
            "WHERE error_type=? AND message=? AND studio_id=? AND resolved=0",
            (error_type, message, studio_id),
        )
        row = cur.fetchone()
        if row:
            err_id, occ = row
            cur.execute(
                "UPDATE sag_errors_dedup SET occurrences=?, last_seen=? WHERE id=?",
                (occ + 1, now, err_id),
            )
            result = {
                "id": err_id,
                "deduped": True,
                "occurrences": occ + 1,
                "last_seen": now,
                "severity": severity,
            }
        else:
            cur.execute(
                "INSERT INTO sag_errors_dedup "
                "(error_type, message, studio_id, session_id, stack_trace, "
                " occurrences, first_seen, last_seen, resolved, severity, "
                " recent_event_sequences) "
                "VALUES (?, ?, ?, ?, ?, 1, ?, ?, 0, ?, ?)",
                (
                    error_type,
                    message,
                    studio_id,
                    session_id,
                    stack_trace,
                    now,
                    now,
                    severity,
                    seqs_json,
                ),
            )
            err_id = cur.lastrowid
            result = {
                "id": err_id,
                "deduped": False,
                "occurrences": 1,
                "first_seen": now,
                "last_seen": now,
                "severity": severity,
            }
            should_emit_meta = True
        conn.commit()
    finally:
        conn.close()

    # Phase 2: emit meta.error_captured to the events log so session
    # replays surface errors in chronological order alongside the actions
    # that led to them. First-occurrence-only — on dedup-bump we
    # deliberately do NOT emit to avoid flooding the events table during
    # render loops. The event payload carries error_id + message excerpt
    # so readers can join to sag_errors_dedup for full context. Failures
    # log to stderr but never propagate — error capture must never be
    # brittle on its own bookkeeping path.
    if should_emit_meta:
        try:
            record_event(
                db_path,
                kind="meta.error_captured",
                session_id=session_id or "",
                caller_id="atlas-error-capture",
                payload={
                    "error_id": result["id"],
                    "error_type": error_type,
                    "studio_id": studio_id,
                    "severity": severity,
                    "message_excerpt": message[:240],
                    "recent_event_sequences": seqs,
                },
                owner_namespace=None,
                source_class="atlas_error",
            )
        except Exception as exc:
            import sys
            print(
                f"[sag.record_error] meta.error_captured emit failed: "
                f"{type(exc).__name__}: {exc}",
                file=sys.stderr,
                flush=True,
            )

    return result


def resolve_error(db_path: str, *, error_id: int) -> Dict[str, Any]:
    """Mark an error row as resolved (resolved=1).

    Idempotent: resolving an already-resolved row returns ok=False with a
    reason rather than raising, so the UI can safely retry.
    """
    now = time.time()
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE sag_errors_dedup SET resolved=1, last_seen=? WHERE id=? AND resolved=0",
            (now, error_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            return {"ok": False, "id": error_id, "reason": "not found or already resolved"}
        return {"ok": True, "id": error_id, "resolved_at": now}
    finally:
        conn.close()


def upsert_studio_state(
    db_path: str,
    *,
    studio_id: str,
    session_id: str,
    state_data: Dict[str, Any],
) -> Dict[str, Any]:
    """Upsert one studio's state snapshot for a session.

    Validates that studio_id is registered in sag_studios (same gate as
    operation_call's dispatch path) — keeps state-push from spawning ghost
    studio entries. Returns the new updated_at so callers can ack.
    """
    conn = sqlite3.connect(db_path)
    try:
        if conn.execute(
            "SELECT 1 FROM sag_studios WHERE studio_id = ? AND active = 1",
            (studio_id,),
        ).fetchone() is None:
            raise ValueError(
                f"studio_id {studio_id!r} not registered in sag_studios; "
                "call register_studio first"
            )
        updated_at = time.time()
        conn.execute(
            "INSERT OR REPLACE INTO sag_studio_states "
            "(studio_id, session_id, state_data, updated_at) VALUES (?, ?, ?, ?)",
            (studio_id, session_id, json.dumps(state_data or {}), updated_at),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "studio_id": studio_id,
        "session_id": session_id,
        "updated_at": updated_at,
    }


def register_kind(
    db_path: str,
    *,
    kind: str,
    schema_version: str,
    payload_schema: Dict[str, Any],
    owner_studio: str,
    intent_user_schema: Optional[Dict[str, Any]] = None,
    intent_ai_schema: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Register a single (kind, schema_version) into sag_catalog (§3.3).

    Idempotent — returns created=False when (kind, schema_version) is already
    present, leaving the existing row untouched.

    Validates:
      - kind matches [a-z][a-z0-9_]*\\.[a-z][a-z0-9_]*
      - namespace is not reserved (sag.*, meta.* are SAG-internal only)
      - kind's namespace equals owner_studio (kind belongs to its declared owner)
    """
    namespace, _ = _split_kind(kind)
    if namespace in RESERVED_NAMESPACES:
        raise ValueError(
            f"namespace {namespace!r} is reserved (sag.*, meta.* are SAG-internal)"
        )
    if namespace != owner_studio:
        raise ValueError(
            f"kind {kind!r} namespace {namespace!r} does not match owner_studio {owner_studio!r}"
        )
    if not isinstance(schema_version, str) or not schema_version:
        raise ValueError("schema_version must be a non-empty string")
    if not isinstance(payload_schema, dict):
        raise ValueError("payload_schema must be a JSON object")

    now = _now_utc_iso()
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT registered_at FROM sag_catalog WHERE kind = ? AND schema_version = ?",
            (kind, schema_version),
        )
        existing = cursor.fetchone()
        if existing:
            return {
                "kind": kind,
                "schema_version": schema_version,
                "owner_studio": owner_studio,
                "registered_at": existing[0],
                "created": False,
            }
        cursor.execute(
            """
            INSERT INTO sag_catalog
            (kind, schema_version, payload_schema, intent_user_schema, intent_ai_schema, owner_studio, registered_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                kind,
                schema_version,
                json.dumps(payload_schema),
                json.dumps(intent_user_schema) if intent_user_schema else None,
                json.dumps(intent_ai_schema) if intent_ai_schema else None,
                owner_studio,
                now,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "kind": kind,
        "schema_version": schema_version,
        "owner_studio": owner_studio,
        "registered_at": now,
        "created": True,
    }
