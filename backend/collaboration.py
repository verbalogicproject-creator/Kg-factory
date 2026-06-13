"""
Collaboration module for Knowledge Graph Factory

Handles:
- Context tracking (what user is viewing)
- Message routing (user <-> Claude)
- Command queue management
- WebSocket connection management
- SAG schema (events, agent registry, audit log) and bootstrap agent
"""

import base64
import hashlib
import json
import secrets
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# --- SAG constants: all sentinel values + paths live here so they are easy
# to grep, override, or change without hunting through the module. ---

BACKEND_DIR = Path(__file__).resolve().parent

# Schema version stamped into every event envelope.
SAG_SCHEMA_VERSION = "v1"

# Session id minted at module import (i.e. once per backend process).
# Persisted onto every collaboration_events row so a future replay UI
# can group events by session without schema changes.
SAG_SESSION_ID = str(uuid.uuid4())

# Permission tiers an agent may hold.
SAG_PERMISSION_TIERS = ("read_only", "suggest_only", "propose_only")

# Bootstrap agent — created at first startup so the existing
# claude_integration CLI scripts continue to work once auth lands in Stage 3.
BOOTSTRAP_AGENT_ID = "claude-legacy"
BOOTSTRAP_AGENT_DISPLAY_NAME = "Claude (legacy CLI bootstrap)"
BOOTSTRAP_AGENT_TIER = "propose_only"
# Command types listed here mirror the subcommands implemented in
# claude_integration/kg_execute.py. Keep in sync if new CLI verbs are added.
BOOTSTRAP_ALLOWED_COMMAND_TYPES = (
    "update_node",
    "update_edge",
    "create_node",
    "create_edge",
    "delete_node",
    "delete_edge",
)

# Plaintext bootstrap key is written here on first launch (gitignored).
# The hash is stored in agent_registry; this file is the only place the
# plaintext ever exists. Resolved relative to the backend directory.
BOOTSTRAP_KEY_FILENAME = ".sag-bootstrap-key"

# scrypt parameters — tuned for fast verification on low-end devices.
_SCRYPT_N = 2 ** 14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SCRYPT_SALT_LEN = 16


def _generate_api_key() -> str:
    """Return a fresh URL-safe API key (256 bits of entropy)."""
    return secrets.token_urlsafe(32)


def _hash_api_key(plaintext: str) -> str:
    """Hash an API key with scrypt. Returns 'scrypt$N$r$p$salt$key' (b64)."""
    salt = secrets.token_bytes(_SCRYPT_SALT_LEN)
    derived = hashlib.scrypt(
        plaintext.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return "scrypt${n}${r}${p}${salt}${key}".format(
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        salt=base64.urlsafe_b64encode(salt).decode("ascii").rstrip("="),
        key=base64.urlsafe_b64encode(derived).decode("ascii").rstrip("="),
    )


def _b64_urldecode(s: str) -> bytes:
    """Decode a urlsafe base64 string that has been stored without padding."""
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def _verify_scrypt_hash(plaintext: str, encoded_hash: str) -> bool:
    """Constant-time verify that `plaintext` was the input to `encoded_hash`.

    `encoded_hash` is the 'scrypt$N$r$p$salt$key' shape produced by
    `_hash_api_key`. Wrong format, decode errors, or scrypt-failure all
    return False without raising — auth code must not leak parsing detail
    via timing or exceptions.
    """
    try:
        parts = encoded_hash.split("$")
        if len(parts) != 6 or parts[0] != "scrypt":
            return False
        n = int(parts[1])
        r = int(parts[2])
        p = int(parts[3])
        salt = _b64_urldecode(parts[4])
        expected = _b64_urldecode(parts[5])
        derived = hashlib.scrypt(
            plaintext.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
        )
        return secrets.compare_digest(derived, expected)
    except (ValueError, TypeError, OverflowError):
        return False


class CollaborationManager:
    """Manages collaboration state and messages between GUI and Claude"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.active_connections: List[Any] = []  # WebSocket connections
        # Stage 10a: directive subsystem state. In-memory because pauses
        # and rate buckets are session-scoped — restart returns to the
        # safer default (enabled, full bucket). Multi-process backends
        # would need to externalize these to Redis or similar.
        self._directives_paused: bool = False
        self._directive_bucket_size: float = 20.0          # max burst capacity
        self._directive_bucket_tokens: float = 20.0        # current tokens
        self._directive_refill_per_sec: float = 5.0 / 60.0 # 5 per minute
        self._directive_last_refill: float = 0.0
        self._ensure_tables()

    def _ensure_tables(self):
        """Create collaboration tables if they don't exist"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Context tracking table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS collaboration_context (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                active_node TEXT,
                selected_nodes TEXT,  -- JSON array
                view_mode TEXT,
                filters TEXT,  -- JSON object
                user_message TEXT,
                timestamp TEXT
            )
        """)

        # Messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS collaboration_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender TEXT,  -- 'user' or 'claude'
                message TEXT,
                highlight_nodes TEXT,  -- JSON array
                action_required BOOLEAN DEFAULT 0,
                timestamp TEXT,
                read BOOLEAN DEFAULT 0
            )
        """)

        # Commands table (for Claude's operations)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS collaboration_commands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                command_type TEXT,
                node_id TEXT,
                edge_id TEXT,
                updates TEXT,  -- JSON object
                reason TEXT,
                status TEXT DEFAULT 'pending',  -- pending, executed, failed
                result TEXT,
                timestamp TEXT
            )
        """)

        conn.commit()
        conn.close()

    # ==================== SAG SCHEMA MIGRATIONS ====================

    @staticmethod
    def _column_exists(cursor: sqlite3.Cursor, table: str, column: str) -> bool:
        """Return True if `column` is present on `table`. Uses PRAGMA so
        repeated migration runs are safe (ALTER TABLE has no IF NOT EXISTS)."""
        cursor.execute(f"PRAGMA table_info({table})")
        return any(row[1] == column for row in cursor.fetchall())

    def _ensure_sag_tables(self):
        """Idempotent migration: create SAG tables, add columns to legacy
        tables, bootstrap the legacy agent if registry is empty.

        Safe to run on every startup. All work happens inside one connection.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # --- collaboration_events (immutable event log) ---
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS collaboration_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT UNIQUE NOT NULL,
                event_type TEXT NOT NULL,
                sequence INTEGER NOT NULL,
                schema_version TEXT NOT NULL,
                session_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                active_profile TEXT,
                payload TEXT NOT NULL,
                delivered_at TEXT
            )
        """)
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_events_sequence
            ON collaboration_events(sequence)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_events_session_seq
            ON collaboration_events(session_id, sequence)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_events_type
            ON collaboration_events(event_type)
        """)

        # --- agent_registry (multi-agent identity + auth) ---
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS agent_registry (
                agent_id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                api_key_hash TEXT NOT NULL,
                permission_tier TEXT NOT NULL,
                allowed_command_types TEXT,
                created_at TEXT NOT NULL,
                last_seen TEXT,
                active INTEGER NOT NULL DEFAULT 1
            )
        """)

        # --- audit_log (immutable forensic trail) ---
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                agent_id TEXT,
                action TEXT NOT NULL,
                target TEXT,
                request_payload TEXT,
                result TEXT,
                result_detail TEXT
            )
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_audit_agent
            ON audit_log(agent_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_audit_timestamp
            ON audit_log(timestamp)
        """)

        # --- sag_runtime_config (Stage 10b — persistent k/v overrides) ---
        # Keys we use today:
        #   tier_policy:<tier>    → "auto"|"approve"|"block"
        #   directive_bucket_size → float string
        #   directive_refill_per_sec → float string
        # Future Stage 10c will add:
        #   command_policy:<command_type> → "allow"|"deny"
        #   directive_override:<directive_type> → "auto"|"approve"|"block"
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sag_runtime_config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                updated_by TEXT
            )
        """)

        # --- ALTER collaboration_messages (add agent_id, event_id) ---
        for col in ("agent_id", "event_id"):
            if not self._column_exists(cursor, "collaboration_messages", col):
                cursor.execute(
                    f"ALTER TABLE collaboration_messages ADD COLUMN {col} TEXT"
                )

        # --- ALTER collaboration_commands (Stage 8 + 10b extensions) ---
        # Stage 10b adds `kind` so the same table holds both /api/command
        # proposals AND tier-4 UI directive proposals awaiting approval.
        if not self._column_exists(cursor, "collaboration_commands", "kind"):
            cursor.execute(
                "ALTER TABLE collaboration_commands ADD COLUMN kind TEXT NOT NULL DEFAULT 'command'"
            )
        # --- (Stage 8 review-flow columns) ---
        # agent_id      — who proposed it (filled via verified X-Agent-Key)
        # active_profile — profile in force when the proposal arrived
        # reviewer       — who approved/rejected ('user' for now, 'admin' or
        #                  agent_id later if cross-agent review is added)
        # reviewed_at    — ISO timestamp of approve/reject
        # decision_note  — optional free-text comment from the reviewer
        # proposal_event_id — event_id of the command_proposed envelope
        # execution_event_id — event_id of the command_executed envelope
        for col in (
            "agent_id",
            "active_profile",
            "reviewer",
            "reviewed_at",
            "decision_note",
            "proposal_event_id",
            "execution_event_id",
        ):
            if not self._column_exists(cursor, "collaboration_commands", col):
                cursor.execute(
                    f"ALTER TABLE collaboration_commands ADD COLUMN {col} TEXT"
                )

        # --- ALTER collaboration_context (add 8 SAG fields) ---
        context_new_columns = (
            "active_db",
            "schema_type",
            "viewport_bounds",
            "search_state",
            "undo_redo_history",
            "panel_state",
            "session_id",
            "active_profile",
        )
        for col in context_new_columns:
            if not self._column_exists(cursor, "collaboration_context", col):
                cursor.execute(
                    f"ALTER TABLE collaboration_context ADD COLUMN {col} TEXT"
                )

        conn.commit()
        conn.close()

        # --- Bootstrap claude-legacy agent (idempotent) ---
        self._bootstrap_legacy_agent_if_missing()

    def _bootstrap_legacy_agent_if_missing(self) -> Optional[str]:
        """If agent_registry has no rows, create the legacy bootstrap agent
        and write its plaintext key to BOOTSTRAP_KEY_FILENAME (relative to
        the backend dir). Returns the key path if a new agent was created,
        else None.

        This exists so claude_integration/kg_execute.py keeps working once
        Stage 3 lands auth on /api/command and /api/chat/agent.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM agent_registry")
        agent_count = cursor.fetchone()[0]
        if agent_count > 0:
            conn.close()
            return None

        plaintext_key = _generate_api_key()
        cursor.execute(
            """
            INSERT INTO agent_registry
            (agent_id, display_name, api_key_hash, permission_tier,
             allowed_command_types, created_at, active)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            (
                BOOTSTRAP_AGENT_ID,
                BOOTSTRAP_AGENT_DISPLAY_NAME,
                _hash_api_key(plaintext_key),
                BOOTSTRAP_AGENT_TIER,
                json.dumps(list(BOOTSTRAP_ALLOWED_COMMAND_TYPES)),
                datetime.now().isoformat(),
            ),
        )
        conn.commit()
        conn.close()

        key_path = BACKEND_DIR / BOOTSTRAP_KEY_FILENAME
        key_path.write_text(plaintext_key + "\n", encoding="utf-8")
        try:
            key_path.chmod(0o600)
        except OSError:
            # Filesystem may not support chmod (e.g. some Android mounts);
            # the file is already user-private on Termux by default.
            pass

        print(
            f"[SAG bootstrap] Created agent '{BOOTSTRAP_AGENT_ID}' "
            f"(tier={BOOTSTRAP_AGENT_TIER}). Plaintext key written to "
            f"{key_path} — set SAG_AGENT_KEY from this file for kg_execute.py."
        )
        return str(key_path)

    # ==================== AGENT REGISTRY ====================

    def register_agent(
        self,
        agent_id: str,
        display_name: str,
        permission_tier: str,
        allowed_command_types: List[str],
    ) -> str:
        """Insert a new agent into the registry and return its plaintext
        API key. The plaintext key is shown ONCE — only the hash is stored.

        Raises ValueError on duplicate agent_id or invalid tier.
        """
        if permission_tier not in SAG_PERMISSION_TIERS:
            raise ValueError(
                f"invalid tier: {permission_tier!r}; "
                f"expected one of {SAG_PERMISSION_TIERS}"
            )

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM agent_registry WHERE agent_id = ?", (agent_id,)
        )
        if cursor.fetchone() is not None:
            conn.close()
            raise ValueError(f"agent_id already registered: {agent_id!r}")

        plaintext_key = _generate_api_key()
        cursor.execute(
            """
            INSERT INTO agent_registry
            (agent_id, display_name, api_key_hash, permission_tier,
             allowed_command_types, created_at, active)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            (
                agent_id,
                display_name,
                _hash_api_key(plaintext_key),
                permission_tier,
                json.dumps(list(allowed_command_types)),
                datetime.now().isoformat(),
            ),
        )
        conn.commit()
        conn.close()
        return plaintext_key

    def list_agents(self) -> List[Dict[str, Any]]:
        """Return the agent roster (no key hashes). Stage 10b uses this
        for the snapshot endpoint + the agent-management surface."""
        conn = sqlite3.connect(self.db_path)
        rows = conn.execute(
            """
            SELECT agent_id, display_name, permission_tier,
                   allowed_command_types, created_at, last_seen, active
            FROM agent_registry
            ORDER BY agent_id
            """
        ).fetchall()
        conn.close()
        return [
            {
                "agent_id": r[0],
                "display_name": r[1],
                "permission_tier": r[2],
                "allowed_command_types": json.loads(r[3]) if r[3] else [],
                "created_at": r[4],
                "last_seen": r[5],
                "active": bool(r[6]),
            }
            for r in rows
        ]

    def get_agent(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Fetch an agent row by id. Returns None if absent."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT agent_id, display_name, permission_tier,
                   allowed_command_types, created_at, last_seen, active
            FROM agent_registry
            WHERE agent_id = ?
            """,
            (agent_id,),
        )
        row = cursor.fetchone()
        conn.close()
        if row is None:
            return None
        return {
            "agent_id": row[0],
            "display_name": row[1],
            "permission_tier": row[2],
            "allowed_command_types": json.loads(row[3]) if row[3] else [],
            "created_at": row[4],
            "last_seen": row[5],
            "active": bool(row[6]),
        }

    def find_agent_by_api_key(self, plaintext_key: str) -> Optional[Dict[str, Any]]:
        """Iterate active agents and return the one whose stored hash
        verifies against `plaintext_key`. Iteration cost is O(N agents *
        scrypt-N); acceptable for small N. Returns None on no match.

        Constant-time comparison happens inside _verify_scrypt_hash; the
        outer loop does NOT short-circuit on parse errors so timing does
        not leak which entry was malformed.
        """
        if not plaintext_key:
            return None
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT agent_id, display_name, api_key_hash, permission_tier,
                   allowed_command_types, created_at, last_seen
            FROM agent_registry
            WHERE active = 1
            """
        )
        rows = cursor.fetchall()
        conn.close()

        matched = None
        for row in rows:
            if _verify_scrypt_hash(plaintext_key, row[2]) and matched is None:
                matched = {
                    "agent_id": row[0],
                    "display_name": row[1],
                    "permission_tier": row[3],
                    "allowed_command_types": json.loads(row[4]) if row[4] else [],
                    "created_at": row[5],
                    "last_seen": row[6],
                }
            # Loop continues even after match, to keep timing roughly
            # uniform across the table. With only a handful of agents
            # this overhead is negligible.
        return matched

    def update_agent_last_seen(self, agent_id: str) -> None:
        """Touch the last_seen timestamp for `agent_id`. No-op if absent."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE agent_registry SET last_seen = ? WHERE agent_id = ?",
            (datetime.now().isoformat(), agent_id),
        )
        conn.commit()
        conn.close()

    # ==================== EVENT ENVELOPE ====================

    def _emit_event(
        self,
        event_type: str,
        payload: Dict[str, Any],
        active_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Append a versioned envelope event to collaboration_events and
        return the envelope dict. Sequence allocation is `MAX(sequence)+1`
        in the same connection — single-writer safe; SQLite serializes
        writes so concurrent FastAPI requests will not collide.

        The returned dict IS the envelope frame that should be broadcast
        and returned from /api/events catch-up calls.

        Stage 6: if a Context Visibility Profile is active, the payload
        is filtered BEFORE storage and broadcast. The stored row is the
        filtered (agent-visible) view — this matches replay semantics
        ("what the agent saw at moment T"). For forensic completeness
        of mutations and chat, Stage 8's audit_log captures full
        pre-filter requests separately.
        """
        # Resolve active_profile + apply visibility filter (Stage 6).
        try:
            import sag_profiles
            if active_profile is None:
                active_profile = sag_profiles.get_active_profile()
            payload = sag_profiles.filter_payload(active_profile, event_type, payload)
        except Exception:
            # Profiles not yet loaded (early startup, tests without
            # profile init) — emit unfiltered with active_profile=None.
            active_profile = active_profile

        event_id = str(uuid.uuid4())
        timestamp = datetime.now().isoformat()

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM collaboration_events"
        )
        sequence = cursor.fetchone()[0]

        cursor.execute(
            """
            INSERT INTO collaboration_events
            (event_id, event_type, sequence, schema_version, session_id,
             timestamp, active_profile, payload)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                event_type,
                sequence,
                SAG_SCHEMA_VERSION,
                SAG_SESSION_ID,
                timestamp,
                active_profile,
                json.dumps(payload),
            ),
        )
        conn.commit()
        conn.close()

        return {
            "event_id": event_id,
            "event_type": event_type,
            "sequence": sequence,
            "schema_version": SAG_SCHEMA_VERSION,
            "session_id": SAG_SESSION_ID,
            "timestamp": timestamp,
            "active_profile": active_profile,
            "payload": payload,
        }

    def get_events_since(
        self,
        since_sequence: int = 0,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Return envelope events with sequence > since_sequence, ordered
        oldest-first. Used by agents for catch-up after a disconnect.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT event_id, event_type, sequence, schema_version, session_id,
                   timestamp, active_profile, payload,
                   trace_id, studio, intent_user, intent_ai, caller_id
            FROM collaboration_events
            WHERE sequence > ?
            ORDER BY sequence ASC
            LIMIT ?
            """,
            (since_sequence, limit),
        )
        rows = cursor.fetchall()
        conn.close()
        return [
            {
                "id": r[0],        # SAG schema alias (event_id → id)
                "kind": r[1],      # SAG schema alias (event_type → kind)
                "sequence": r[2],
                "schema_version": r[3],
                "session_id": r[4],
                "timestamp": r[5],
                "active_profile": r[6],
                "payload": json.loads(r[7]) if r[7] else {},
                "trace_id": r[8],
                "studio": r[9],
                "intent_user": json.loads(r[10]) if r[10] else None,
                "intent_ai": json.loads(r[11]) if r[11] else None,
                "caller_id": r[12],
            }
            for r in rows
        ]

    # ==================== CONTEXT TRACKING ====================

    def update_context(
        self,
        active_node: Optional[str] = None,
        selected_nodes: Optional[List[str]] = None,
        view_mode: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
        user_message: Optional[str] = None,
        active_db: Optional[str] = None,
        schema_type: Optional[str] = None,
        viewport_bounds: Optional[Dict[str, Any]] = None,
        search_state: Optional[Dict[str, Any]] = None,
        undo_redo_history: Optional[List[Any]] = None,
        panel_state: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        active_profile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update the current collaboration context.

        Overwrite semantics: every update writes a full row. Unspecified
        SAG-era fields land as NULL — callers that want to preserve them
        must read get_current_context() and re-supply the values.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        timestamp = datetime.now().isoformat()

        cursor.execute("""
            INSERT INTO collaboration_context
            (active_node, selected_nodes, view_mode, filters, user_message,
             timestamp, active_db, schema_type, viewport_bounds, search_state,
             undo_redo_history, panel_state, session_id, active_profile)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            active_node,
            json.dumps(selected_nodes) if selected_nodes else None,
            view_mode,
            json.dumps(filters) if filters else None,
            user_message,
            timestamp,
            active_db,
            schema_type,
            json.dumps(viewport_bounds) if viewport_bounds else None,
            json.dumps(search_state) if search_state else None,
            json.dumps(undo_redo_history) if undo_redo_history else None,
            json.dumps(panel_state) if panel_state else None,
            session_id,
            active_profile,
        ))

        conn.commit()
        conn.close()

        return {
            "active_node": active_node,
            "selected_nodes": selected_nodes or [],
            "view_mode": view_mode,
            "filters": filters or {},
            "user_message": user_message,
            "timestamp": timestamp,
            "active_db": active_db,
            "schema_type": schema_type,
            "viewport_bounds": viewport_bounds,
            "search_state": search_state,
            "undo_redo_history": undo_redo_history,
            "panel_state": panel_state,
            "session_id": session_id,
            "active_profile": active_profile,
        }

    def get_current_context(self) -> Dict[str, Any]:
        """Get the most recent collaboration context, including SAG fields."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT active_node, selected_nodes, view_mode, filters, user_message,
                   timestamp, active_db, schema_type, viewport_bounds, search_state,
                   undo_redo_history, panel_state, session_id, active_profile
            FROM collaboration_context
            ORDER BY id DESC
            LIMIT 1
        """)

        row = cursor.fetchone()
        conn.close()

        if not row:
            return {
                "active_node": None,
                "selected_nodes": [],
                "view_mode": "graph",
                "filters": {},
                "user_message": None,
                "timestamp": None,
                "active_db": None,
                "schema_type": None,
                "viewport_bounds": None,
                "search_state": None,
                "undo_redo_history": None,
                "panel_state": None,
                "session_id": None,
                "active_profile": None,
            }

        return {
            "active_node": row[0],
            "selected_nodes": json.loads(row[1]) if row[1] else [],
            "view_mode": row[2] or "graph",
            "filters": json.loads(row[3]) if row[3] else {},
            "user_message": row[4],
            "timestamp": row[5],
            "active_db": row[6],
            "schema_type": row[7],
            "viewport_bounds": json.loads(row[8]) if row[8] else None,
            "search_state": json.loads(row[9]) if row[9] else None,
            "undo_redo_history": json.loads(row[10]) if row[10] else None,
            "panel_state": json.loads(row[11]) if row[11] else None,
            "session_id": row[12],
            "active_profile": row[13],
        }

    # ==================== MESSAGE ROUTING ====================

    def add_message(
        self,
        sender: str,
        message: str,
        highlight_nodes: Optional[List[str]] = None,
        action_required: bool = False,
        agent_id: Optional[str] = None,
        event_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Add a message to the collaboration chat.

        Stage 7: `agent_id` lets callers attach the agent identity that produced
        the message (e.g. "claude-legacy" for /api/chat/claude, the verified
        caller for /api/chat/agent). `event_id` is the envelope event_id when
        the message is broadcast in the same operation — useful for replay
        cross-reference. Both default to NULL for compatibility.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        timestamp = datetime.now().isoformat()

        cursor.execute("""
            INSERT INTO collaboration_messages
            (sender, message, highlight_nodes, action_required, timestamp,
             read, agent_id, event_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            sender,
            message,
            json.dumps(highlight_nodes) if highlight_nodes else None,
            action_required,
            timestamp,
            False,
            agent_id,
            event_id,
        ))

        message_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return {
            "message_id": message_id,
            "sender": sender,
            "message": message,
            "highlight_nodes": highlight_nodes or [],
            "action_required": action_required,
            "timestamp": timestamp,
            "agent_id": agent_id,
        }

    def get_unread_messages(self, for_sender: str = "claude") -> List[Dict[str, Any]]:
        """Get unread messages for a specific recipient (user or claude)"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # If getting messages for claude, get user messages
        # If getting messages for user, get claude messages
        sender_filter = "user" if for_sender == "claude" else "claude"

        cursor.execute("""
            SELECT id, sender, message, highlight_nodes, action_required, timestamp
            FROM collaboration_messages
            WHERE sender = ? AND read = 0
            ORDER BY id ASC
        """, (sender_filter,))

        messages = []
        for row in cursor.fetchall():
            messages.append({
                "message_id": row[0],
                "sender": row[1],
                "message": row[2],
                "highlight_nodes": json.loads(row[3]) if row[3] else [],
                "action_required": bool(row[4]),
                "timestamp": row[5]
            })

        conn.close()
        return messages

    def mark_messages_read(self, message_ids: List[int]):
        """Mark messages as read"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        placeholders = ','.join('?' * len(message_ids))
        cursor.execute(f"""
            UPDATE collaboration_messages
            SET read = 1
            WHERE id IN ({placeholders})
        """, message_ids)

        conn.commit()
        conn.close()

    def get_recent_messages(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent messages from both user and claude"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, sender, message, highlight_nodes, action_required, timestamp
            FROM collaboration_messages
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))

        messages = []
        for row in cursor.fetchall():
            messages.append({
                "message_id": row[0],
                "sender": row[1],
                "message": row[2],
                "highlight_nodes": json.loads(row[3]) if row[3] else [],
                "action_required": bool(row[4]),
                "timestamp": row[5]
            })

        conn.close()
        return list(reversed(messages))  # Return in chronological order

    # ==================== COMMAND MANAGEMENT ====================

    def add_command(
        self,
        command_type: str,
        node_id: Optional[str] = None,
        edge_id: Optional[str] = None,
        updates: Optional[Dict[str, Any]] = None,
        reason: Optional[str] = None,
        agent_id: Optional[str] = None,
        active_profile: Optional[str] = None,
        proposal_event_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Insert a command proposal in `pending` state (Stage 8 contract).

        Stage 8: the agent is *requesting* an action — execution is gated
        on user approval. `agent_id` is the verified caller; `active_profile`
        is the policy in force when the request arrived, captured here so
        replay shows the policy context. `proposal_event_id` cross-references
        the `command_proposed` envelope emitted in the same operation.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        timestamp = datetime.now().isoformat()

        cursor.execute("""
            INSERT INTO collaboration_commands
            (command_type, node_id, edge_id, updates, reason, status, timestamp,
             agent_id, active_profile, proposal_event_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            command_type,
            node_id,
            edge_id,
            json.dumps(updates) if updates else None,
            reason,
            'pending',
            timestamp,
            agent_id,
            active_profile,
            proposal_event_id,
        ))

        command_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return {
            "command_id": command_id,
            "command_type": command_type,
            "status": "pending",
            "timestamp": timestamp,
            "agent_id": agent_id,
            "active_profile": active_profile,
        }

    def update_command_status(
        self,
        command_id: int,
        status: str,
        result: Optional[str] = None,
        execution_event_id: Optional[str] = None,
    ):
        """Update command execution status (used internally after approve)."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if execution_event_id is None:
            cursor.execute("""
                UPDATE collaboration_commands
                SET status = ?, result = ?
                WHERE id = ?
            """, (status, result, command_id))
        else:
            cursor.execute("""
                UPDATE collaboration_commands
                SET status = ?, result = ?, execution_event_id = ?
                WHERE id = ?
            """, (status, result, execution_event_id, command_id))

        conn.commit()
        conn.close()

    def get_pending_command(self, command_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a single command row by id. Returns None if not present.

        Stage 10b: `kind` ('command' | 'ui_directive') drives the approve
        handler's branch. Must be returned for the approve flow to route
        correctly. COALESCE handles legacy rows from before the migration.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, command_type, node_id, edge_id, updates, reason, status,
                   timestamp, agent_id, active_profile, reviewer, reviewed_at,
                   decision_note, proposal_event_id, execution_event_id, result,
                   COALESCE(kind, 'command')
            FROM collaboration_commands WHERE id = ?
        """, (command_id,))
        row = cursor.fetchone()
        conn.close()
        if row is None:
            return None
        return {
            "command_id": row[0],
            "command_type": row[1],
            "node_id": row[2],
            "edge_id": row[3],
            "updates": json.loads(row[4]) if row[4] else {},
            "reason": row[5],
            "status": row[6],
            "timestamp": row[7],
            "agent_id": row[8],
            "active_profile": row[9],
            "reviewer": row[10],
            "reviewed_at": row[11],
            "decision_note": row[12],
            "proposal_event_id": row[13],
            "execution_event_id": row[14],
            "result": row[15],
            "kind": row[16],
        }

    def get_pending_commands(self) -> List[Dict[str, Any]]:
        """Get pending commands AND directives awaiting review.

        Stage 10b: `kind` discriminates 'command' (Stage 8 mutation proposals)
        from 'ui_directive' (Stage 10b approve-tier directives). Frontend
        renders them with different action verbs.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, command_type, node_id, edge_id, updates, reason, timestamp,
                   agent_id, active_profile, proposal_event_id,
                   COALESCE(kind, 'command')
            FROM collaboration_commands
            WHERE status = 'pending'
            ORDER BY id ASC
        """)

        commands = []
        for row in cursor.fetchall():
            commands.append({
                "command_id": row[0],
                "command_type": row[1],
                "node_id": row[2],
                "edge_id": row[3],
                "updates": json.loads(row[4]) if row[4] else {},
                "reason": row[5],
                "timestamp": row[6],
                "agent_id": row[7],
                "active_profile": row[8],
                "proposal_event_id": row[9],
                "kind": row[10],
            })

        conn.close()
        return commands

    def add_directive_proposal(
        self,
        directive_type: str,
        params: Optional[Dict[str, Any]],
        agent_id: str,
        active_profile: Optional[str],
        proposal_event_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Insert an approve-tier UI directive proposal as a pending row.

        Stage 10b: reuses collaboration_commands with kind='ui_directive'.
        We pack params into `updates` so the dock can show them. Approval
        re-broadcasts the directive as a normal `ui_directive` envelope.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        timestamp = datetime.now().isoformat()
        cursor.execute("""
            INSERT INTO collaboration_commands
            (command_type, node_id, edge_id, updates, reason, status, timestamp,
             agent_id, active_profile, proposal_event_id, kind)
            VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, 'ui_directive')
        """, (
            directive_type,
            (params or {}).get("node_id"),
            (params or {}).get("edge_id"),
            json.dumps(params or {}),
            f"Directive proposal: {directive_type}",
            timestamp,
            agent_id,
            active_profile,
            proposal_event_id,
        ))
        command_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return {
            "command_id": command_id,
            "kind": "ui_directive",
            "directive_type": directive_type,
            "status": "pending",
            "timestamp": timestamp,
        }

    def mark_command_reviewed(
        self,
        command_id: int,
        reviewer: str,
        decision: str,
        decision_note: Optional[str] = None,
    ) -> None:
        """Stamp a command as 'approved' or 'rejected'. Does NOT execute —
        the route handler runs the mutation after approval and then calls
        `update_command_status` to flip the status to executed/failed.

        We use a distinct review-state stamp here so the audit trail
        captures the human decision moment even if execution later fails.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE collaboration_commands
            SET reviewer = ?, reviewed_at = ?, decision_note = ?
            WHERE id = ?
        """, (
            reviewer,
            datetime.now().isoformat(),
            decision_note,
            command_id,
        ))
        # If rejected, also flip status. Approval keeps it 'pending' until
        # the executor flips to 'executed'/'failed'.
        if decision == "rejected":
            cursor.execute(
                "UPDATE collaboration_commands SET status = 'rejected' WHERE id = ?",
                (command_id,),
            )
        conn.commit()
        conn.close()

    # ==================== AUDIT LOG ====================

    def write_audit(
        self,
        agent_id: Optional[str],
        action: str,
        target: Optional[str] = None,
        request_payload: Optional[Any] = None,
        result: Optional[str] = None,
        result_detail: Optional[str] = None,
    ) -> None:
        """Append an immutable row to audit_log.

        Designed to be cheap and never raise — audit must not crash the
        request that generated it. `request_payload` is JSON-encoded if a
        dict/list, otherwise stored as-is (str). `result` is a short
        verdict ("allowed", "denied", "executed", "failed", "approved",
        "rejected", "auth_failed", ...) while `result_detail` is free-text.
        """
        try:
            if isinstance(request_payload, (dict, list)):
                payload_str = json.dumps(request_payload)
            elif request_payload is None:
                payload_str = None
            else:
                payload_str = str(request_payload)

            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO audit_log
                (timestamp, agent_id, action, target, request_payload,
                 result, result_detail)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                datetime.now().isoformat(),
                agent_id,
                action,
                target,
                payload_str,
                result,
                result_detail,
            ))
            conn.commit()
            conn.close()
        except Exception as e:
            # Log to stderr but never raise — audit must be best-effort.
            print(f"[audit] failed to record {action!r}: {e}")

    def get_audit_log(
        self,
        agent_id: Optional[str] = None,
        action: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Return audit rows newest-first, optionally filtered by agent or action."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        where = []
        params: List[Any] = []
        if agent_id is not None:
            where.append("agent_id = ?")
            params.append(agent_id)
        if action is not None:
            where.append("action = ?")
            params.append(action)
        sql = (
            "SELECT id, timestamp, agent_id, action, target, request_payload, "
            "result, result_detail FROM audit_log"
        )
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limit)

        cursor.execute(sql, params)
        rows = cursor.fetchall()
        conn.close()

        return [
            {
                "id": r[0],
                "timestamp": r[1],
                "agent_id": r[2],
                "action": r[3],
                "target": r[4],
                "request_payload": json.loads(r[5]) if r[5] else None,
                "result": r[6],
                "result_detail": r[7],
            }
            for r in rows
        ]

    # ==================== WEBSOCKET MANAGEMENT ====================

    def register_connection(self, websocket):
        """Register a WebSocket connection"""
        if websocket not in self.active_connections:
            self.active_connections.append(websocket)

    def unregister_connection(self, websocket):
        """Unregister a WebSocket connection"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_message(self, message: Dict[str, Any]):
        """Broadcast a message to all connected WebSocket clients"""
        import asyncio
        disconnected = []

        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"Error broadcasting to connection: {e}")
                disconnected.append(connection)

        # Clean up disconnected clients
        for conn in disconnected:
            self.unregister_connection(conn)

    # ==================== RUNTIME CONFIG (Stage 10b) ====================

    def runtime_config_get(self, key: str) -> Optional[str]:
        """Read a runtime-config value by key. None if absent."""
        conn = sqlite3.connect(self.db_path)
        row = conn.execute(
            "SELECT value FROM sag_runtime_config WHERE key = ?", (key,)
        ).fetchone()
        conn.close()
        return row[0] if row else None

    def runtime_config_set(
        self,
        key: str,
        value: str,
        updated_by: Optional[str] = None,
    ) -> None:
        """Upsert a runtime-config value."""
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            INSERT INTO sag_runtime_config (key, value, updated_at, updated_by)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = excluded.updated_at,
                updated_by = excluded.updated_by
        """, (key, value, datetime.now().isoformat(), updated_by))
        conn.commit()
        conn.close()

    def runtime_config_delete(self, key: str) -> bool:
        """Delete a key. Returns True if a row was removed."""
        conn = sqlite3.connect(self.db_path)
        cur = conn.execute("DELETE FROM sag_runtime_config WHERE key = ?", (key,))
        conn.commit()
        deleted = cur.rowcount > 0
        conn.close()
        return deleted

    def runtime_config_all(self) -> Dict[str, str]:
        """Return the whole config map as a dict."""
        conn = sqlite3.connect(self.db_path)
        rows = conn.execute(
            "SELECT key, value FROM sag_runtime_config"
        ).fetchall()
        conn.close()
        return {k: v for k, v in rows}

    # ==================== UI DIRECTIVES (Stage 10a) ====================

    def directives_paused(self) -> bool:
        return self._directives_paused

    def set_directives_paused(self, paused: bool) -> None:
        self._directives_paused = bool(paused)

    def get_directive_rate_state(self) -> Dict[str, Any]:
        """Expose the current bucket for UI display + config panel."""
        self._refill_directive_bucket()
        return {
            "bucket_size": self._directive_bucket_size,
            "tokens": round(self._directive_bucket_tokens, 3),
            "refill_per_sec": self._directive_refill_per_sec,
            "paused": self._directives_paused,
        }

    def configure_directive_bucket(
        self,
        bucket_size: Optional[float] = None,
        refill_per_sec: Optional[float] = None,
    ) -> None:
        """Stage 10b config-panel hook. Clamps to sane bounds."""
        if bucket_size is not None:
            self._directive_bucket_size = max(1.0, min(200.0, float(bucket_size)))
            self._directive_bucket_tokens = min(
                self._directive_bucket_tokens, self._directive_bucket_size
            )
        if refill_per_sec is not None:
            self._directive_refill_per_sec = max(
                0.0, min(60.0, float(refill_per_sec))
            )

    def _refill_directive_bucket(self) -> None:
        """Lazy refill — compute elapsed since last call, add tokens."""
        import time
        now = time.monotonic()
        if self._directive_last_refill == 0.0:
            self._directive_last_refill = now
            return
        elapsed = now - self._directive_last_refill
        if elapsed <= 0:
            return
        self._directive_bucket_tokens = min(
            self._directive_bucket_size,
            self._directive_bucket_tokens + elapsed * self._directive_refill_per_sec,
        )
        self._directive_last_refill = now

    def consume_directive_token(self, cost: float = 1.0) -> bool:
        """Try to spend `cost` tokens. Returns True on success."""
        self._refill_directive_bucket()
        if self._directive_bucket_tokens >= cost:
            self._directive_bucket_tokens -= cost
            return True
        return False

    # ==================== UTILITY METHODS ====================

    def get_stats(self) -> Dict[str, Any]:
        """Get collaboration statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM collaboration_messages")
        total_messages = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM collaboration_messages WHERE read = 0")
        unread_messages = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM collaboration_commands WHERE status = 'pending'")
        pending_commands = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM collaboration_commands WHERE status = 'executed'")
        executed_commands = cursor.fetchone()[0]

        conn.close()

        return {
            "total_messages": total_messages,
            "unread_messages": unread_messages,
            "pending_commands": pending_commands,
            "executed_commands": executed_commands,
            "active_connections": len(self.active_connections)
        }

    def clear_old_context(self, keep_recent: int = 100):
        """Clear old context entries, keeping only recent ones"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            DELETE FROM collaboration_context
            WHERE id NOT IN (
                SELECT id FROM collaboration_context
                ORDER BY id DESC
                LIMIT ?
            )
        """, (keep_recent,))

        deleted = cursor.rowcount
        conn.commit()
        conn.close()

        return deleted
