"""
Collaboration module for Knowledge Graph Factory

Handles:
- Context tracking (what user is viewing)
- Message routing (user <-> Claude)
- Command queue management
- WebSocket connection management
"""

import sqlite3
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


class CollaborationManager:
    """Manages collaboration state and messages between GUI and Claude"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.active_connections: List[Any] = []  # WebSocket connections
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

    # ==================== CONTEXT TRACKING ====================

    def update_context(
        self,
        active_node: Optional[str] = None,
        selected_nodes: Optional[List[str]] = None,
        view_mode: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
        user_message: Optional[str] = None
    ) -> Dict[str, Any]:
        """Update the current collaboration context"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        timestamp = datetime.now().isoformat()

        cursor.execute("""
            INSERT INTO collaboration_context
            (active_node, selected_nodes, view_mode, filters, user_message, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            active_node,
            json.dumps(selected_nodes) if selected_nodes else None,
            view_mode,
            json.dumps(filters) if filters else None,
            user_message,
            timestamp
        ))

        conn.commit()
        conn.close()

        return {
            "active_node": active_node,
            "selected_nodes": selected_nodes or [],
            "view_mode": view_mode,
            "filters": filters or {},
            "user_message": user_message,
            "timestamp": timestamp
        }

    def get_current_context(self) -> Dict[str, Any]:
        """Get the most recent collaboration context"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT active_node, selected_nodes, view_mode, filters, user_message, timestamp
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
                "timestamp": None
            }

        return {
            "active_node": row[0],
            "selected_nodes": json.loads(row[1]) if row[1] else [],
            "view_mode": row[2] or "graph",
            "filters": json.loads(row[3]) if row[3] else {},
            "user_message": row[4],
            "timestamp": row[5]
        }

    # ==================== MESSAGE ROUTING ====================

    def add_message(
        self,
        sender: str,
        message: str,
        highlight_nodes: Optional[List[str]] = None,
        action_required: bool = False
    ) -> Dict[str, Any]:
        """Add a message to the collaboration chat"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        timestamp = datetime.now().isoformat()

        cursor.execute("""
            INSERT INTO collaboration_messages
            (sender, message, highlight_nodes, action_required, timestamp, read)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            sender,
            message,
            json.dumps(highlight_nodes) if highlight_nodes else None,
            action_required,
            timestamp,
            False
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
            "timestamp": timestamp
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
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """Add a command from Claude to be executed"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        timestamp = datetime.now().isoformat()

        cursor.execute("""
            INSERT INTO collaboration_commands
            (command_type, node_id, edge_id, updates, reason, status, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            command_type,
            node_id,
            edge_id,
            json.dumps(updates) if updates else None,
            reason,
            'pending',
            timestamp
        ))

        command_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return {
            "command_id": command_id,
            "command_type": command_type,
            "status": "pending",
            "timestamp": timestamp
        }

    def update_command_status(
        self,
        command_id: int,
        status: str,
        result: Optional[str] = None
    ):
        """Update command execution status"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE collaboration_commands
            SET status = ?, result = ?
            WHERE id = ?
        """, (status, result, command_id))

        conn.commit()
        conn.close()

    def get_pending_commands(self) -> List[Dict[str, Any]]:
        """Get pending commands to be executed"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, command_type, node_id, edge_id, updates, reason, timestamp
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
                "timestamp": row[6]
            })

        conn.close()
        return commands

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
