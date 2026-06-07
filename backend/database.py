import sqlite3
from pathlib import Path
from typing import List, Optional, Dict, Tuple
import json
import logging
import os
from dotenv import load_dotenv

load_dotenv()
BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR.parent / 'frontend' / 'knowledge-graph-factory' / '.env.local', override=True)
load_dotenv(BACKEND_DIR.parent / '.env.local', override=True)
load_dotenv(BACKEND_DIR / '.env.local', override=True)

DATABASE_PATH = Path(os.getenv('DATABASE_PATH', '../../gemini-cli-knowledge-graph.db'))

# sqlite-vec extension state. Resolved on first get_connection() call so a
# missing vec0.so degrades gracefully (router falls back to legacy RAG).
# See backend/embedding_repo_sqlite_vec.py for the Termux-stability rationale.
_VEC_EXT_PATH = str(BACKEND_DIR / "extensions" / "vec0")
_VEC_AVAILABLE: Optional[bool] = None  # tri-state: None=unprobed, True/False=resolved
_VEC_SCHEMA_READY = False
logger = logging.getLogger(__name__)


def _load_vec_extension(conn: sqlite3.Connection) -> bool:
    """Attempt to load sqlite-vec into this connection. Returns True iff
    the extension is now available. Result cached at the module level so
    a missing/broken vec0.so only logs once per process."""
    global _VEC_AVAILABLE
    if _VEC_AVAILABLE is False:
        return False
    try:
        conn.enable_load_extension(True)
        conn.load_extension(_VEC_EXT_PATH)
    except (sqlite3.OperationalError, AttributeError) as exc:
        if _VEC_AVAILABLE is None:
            logger.warning(
                "sqlite-vec unavailable (%s) — RAG falls back to legacy loop "
                "or pgvector depending on KG_PERSISTENCE_BACKEND.", exc
            )
        _VEC_AVAILABLE = False
        return False
    _VEC_AVAILABLE = True
    return True


def _ensure_vec_schema(conn: sqlite3.Connection) -> None:
    """One-time schema bootstrap for the vec_embeddings + meta tables.
    Idempotent — uses CREATE IF NOT EXISTS. Process-cached via the
    _VEC_SCHEMA_READY flag so repeated get_connection() calls are cheap."""
    global _VEC_SCHEMA_READY
    if _VEC_SCHEMA_READY:
        return
    from embedding_repo_sqlite_vec import ensure_schema as _ensure_vec
    _ensure_vec(conn, dim=384)
    _VEC_SCHEMA_READY = True


def get_connection():
    """Get SQLite connection. Loads sqlite-vec on first call if present
    so embedding_repo_sqlite_vec.fetch_similar() works in this process."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    if _load_vec_extension(conn):
        _ensure_vec_schema(conn)
    return conn


def vec_extension_available() -> bool:
    """Public probe — used by repository_router.vector_backend() so the
    router can route RAG to sqlite-vec when the extension is loaded."""
    if _VEC_AVAILABLE is None:
        # Lazy-resolve by opening one throwaway connection.
        _ = get_connection()
        _.close()
    return bool(_VEC_AVAILABLE)

def row_to_dict(row) -> dict:
    """Convert SQLite Row to dict"""
    if row is None:
        return None
    d = dict(row)
    # Parse JSON fields
    json_fields = ['behaviors', 'examples', 'patterns', 'use_cases', 'best_practices',
                   'warnings', 'alternatives', 'prerequisites', 'config', 'capabilities',
                   'advanced_features', 'integration', 'limitations', 'performance',
                   'conditions']
    for field in json_fields:
        if field in d and d[field]:
            try:
                d[field] = json.loads(d[field])
            except:
                pass
    return d

# ============================================================================
# NODES
# ============================================================================

def get_nodes(node_type: Optional[str] = None, limit: int = 100, offset: int = 0) -> Tuple[List[dict], int]:
    """Get nodes with optional filtering"""
    conn = get_connection()
    cursor = conn.cursor()

    query = 'SELECT * FROM nodes'
    params = []

    if node_type:
        query += ' WHERE type = ?'
        params.append(node_type)

    # Get total count
    count_query = query.replace('SELECT *', 'SELECT COUNT(*)')
    cursor.execute(count_query, params)
    total = cursor.fetchone()[0]

    # Get nodes with pagination
    query += ' ORDER BY name LIMIT ? OFFSET ?'
    params.extend([limit, offset])
    cursor.execute(query, params)

    nodes = [row_to_dict(row) for row in cursor.fetchall()]
    conn.close()

    return nodes, total

def get_node_by_id(node_id: str) -> Optional[dict]:
    """Get single node by ID"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM nodes WHERE id = ?', (node_id,))
    row = cursor.fetchone()
    conn.close()

    return row_to_dict(row)

def get_node_relationships(node_id: str, direction: str = 'both',
                          edge_type: Optional[str] = None) -> dict:
    """Get relationships for a node"""
    conn = get_connection()
    cursor = conn.cursor()

    result = {
        'node_id': node_id,
        'outgoing': [],
        'incoming': []
    }

    # Outgoing edges
    if direction in ['both', 'outgoing']:
        query = '''
            SELECT e.*, n.id as target_id, n.name as target_name, n.type as target_type
            FROM edges e
            JOIN nodes n ON e.to_node = n.id
            WHERE e.from_node = ?
        '''
        params = [node_id]

        if edge_type:
            query += ' AND e.type = ?'
            params.append(edge_type)

        cursor.execute(query, params)
        for row in cursor.fetchall():
            edge = row_to_dict(row)
            result['outgoing'].append({
                'edge': {
                    'id': edge['id'],
                    'type': edge['type'],
                    'weight': edge.get('weight', 0.5),
                    'confidence': edge.get('confidence', None),
                    'description': edge.get('description', '')
                },
                'target_node': {
                    'id': edge['target_id'],
                    'name': edge['target_name'],
                    'type': edge['target_type']
                }
            })

    # Incoming edges
    if direction in ['both', 'incoming']:
        query = '''
            SELECT e.*, n.id as source_id, n.name as source_name, n.type as source_type
            FROM edges e
            JOIN nodes n ON e.from_node = n.id
            WHERE e.to_node = ?
        '''
        params = [node_id]

        if edge_type:
            query += ' AND e.type = ?'
            params.append(edge_type)

        cursor.execute(query, params)
        for row in cursor.fetchall():
            edge = row_to_dict(row)
            result['incoming'].append({
                'edge': {
                    'id': edge['id'],
                    'type': edge['type'],
                    'weight': edge.get('weight', 0.5),
                    'confidence': edge.get('confidence', None),
                    'description': edge.get('description', '')
                },
                'source_node': {
                    'id': edge['source_id'],
                    'name': edge['source_name'],
                    'type': edge['source_type']
                }
            })

    conn.close()
    return result

def update_node(node_id: str, updates: dict) -> bool:
    """Update node fields"""
    conn = get_connection()
    cursor = conn.cursor()

    # Check if node exists
    cursor.execute('SELECT id FROM nodes WHERE id = ?', (node_id,))
    if not cursor.fetchone():
        conn.close()
        return False

    # Build update query
    set_clauses = []
    params = []

    for field, value in updates.items():
        # JSON fields need to be serialized
        if isinstance(value, (list, dict)):
            value = json.dumps(value)

        set_clauses.append(f'{field} = ?')
        params.append(value)

    params.append(node_id)

    query = f'UPDATE nodes SET {", ".join(set_clauses)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?'
    cursor.execute(query, params)

    conn.commit()
    success = cursor.rowcount > 0
    conn.close()

    return success

def create_node(node_data: dict) -> Optional[str]:
    """Create a new node"""
    conn = get_connection()
    cursor = conn.cursor()

    # Required fields
    node_id = node_data.get('id')
    node_type = node_data.get('type')
    name = node_data.get('name')
    description = node_data.get('description')

    if not all([node_id, node_type, name, description]):
        conn.close()
        return None

    # Optional fields
    fields = ['id', 'type', 'name', 'description', 'complexity', 'safety',
              'token_cost', 'use_frequency', 'syntax', 'doc_reference']
    json_fields = ['behaviors', 'examples', 'patterns', 'use_cases', 'best_practices',
                   'warnings', 'alternatives', 'prerequisites', 'config', 'capabilities',
                   'advanced_features', 'integration', 'limitations', 'performance']

    values = []
    placeholders = []

    for field in fields:
        if field in node_data:
            values.append(node_data[field])
            placeholders.append('?')
        else:
            values.append(None)
            placeholders.append('?')

    for field in json_fields:
        if field in node_data:
            values.append(json.dumps(node_data[field]))
            placeholders.append('?')
        else:
            values.append(None)
            placeholders.append('?')

    columns = fields + json_fields
    query = f'INSERT INTO nodes ({", ".join(columns)}) VALUES ({", ".join(placeholders)})'

    try:
        cursor.execute(query, values)
        conn.commit()
        conn.close()
        return node_id
    except Exception as e:
        conn.close()
        print(f"Error creating node: {e}")
        return None

def delete_node(node_id: str) -> bool:
    """Delete a node"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('DELETE FROM nodes WHERE id = ?', (node_id,))
    conn.commit()
    success = cursor.rowcount > 0
    conn.close()

    return success

# ============================================================================
# EDGES
# ============================================================================

def get_edges(edge_type: Optional[str] = None, limit: int = 500, offset: int = 0) -> Tuple[List[dict], int]:
    """Get edges with optional filtering"""
    conn = get_connection()
    cursor = conn.cursor()

    query = 'SELECT * FROM edges'
    params = []

    if edge_type:
        query += ' WHERE type = ?'
        params.append(edge_type)

    # Get total count
    count_query = query.replace('SELECT *', 'SELECT COUNT(*)')
    cursor.execute(count_query, params)
    total = cursor.fetchone()[0]

    # Get edges with pagination
    query += ' ORDER BY weight DESC LIMIT ? OFFSET ?'
    params.extend([limit, offset])
    cursor.execute(query, params)

    edges = [row_to_dict(row) for row in cursor.fetchall()]
    conn.close()

    return edges, total

def get_edge_by_id(edge_id: str) -> Optional[dict]:
    """Get single edge by ID"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM edges WHERE id = ?', (edge_id,))
    row = cursor.fetchone()
    conn.close()

    return row_to_dict(row)

def update_edge(edge_id: str, updates: dict) -> bool:
    """Update edge fields"""
    conn = get_connection()
    cursor = conn.cursor()

    # Check if edge exists
    cursor.execute('SELECT id FROM edges WHERE id = ?', (edge_id,))
    if not cursor.fetchone():
        conn.close()
        return False

    # Build update query
    set_clauses = []
    params = []

    for field, value in updates.items():
        # JSON fields need to be serialized
        if isinstance(value, (list, dict)):
            value = json.dumps(value)

        set_clauses.append(f'{field} = ?')
        params.append(value)

    params.append(edge_id)

    query = f'UPDATE edges SET {", ".join(set_clauses)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?'
    cursor.execute(query, params)

    conn.commit()
    success = cursor.rowcount > 0
    conn.close()

    return success

def create_edge(edge_data: dict) -> Optional[str]:
    """Create a new edge"""
    conn = get_connection()
    cursor = conn.cursor()

    # Required fields
    edge_id = edge_data.get('id')
    from_node = edge_data.get('from_node')
    to_node = edge_data.get('to_node')
    edge_type = edge_data.get('type')
    description = edge_data.get('description')

    if not all([edge_id, from_node, to_node, edge_type, description]):
        conn.close()
        return None

    # Optional fields
    weight = edge_data.get('weight', 0.5)
    confidence = edge_data.get('confidence')
    synergy = edge_data.get('synergy')
    impact = edge_data.get('impact')
    anti_pattern = edge_data.get('anti_pattern')

    # JSON fields
    examples = json.dumps(edge_data['examples']) if 'examples' in edge_data else None
    conditions = json.dumps(edge_data['conditions']) if 'conditions' in edge_data else None

    try:
        cursor.execute('''
            INSERT INTO edges (id, from_node, to_node, type, weight, confidence,
                             description, synergy, examples, conditions, impact, anti_pattern)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (edge_id, from_node, to_node, edge_type, weight, confidence,
              description, synergy, examples, conditions, impact, anti_pattern))

        conn.commit()
        conn.close()
        return edge_id
    except Exception as e:
        conn.close()
        print(f"Error creating edge: {e}")
        return None

def delete_edge(edge_id: str) -> bool:
    """Delete an edge"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('DELETE FROM edges WHERE id = ?', (edge_id,))
    conn.commit()
    success = cursor.rowcount > 0
    conn.close()

    return success

# ============================================================================
# SEARCH
# ============================================================================

def search_nodes(query: str, search_in: List[str] = ['name', 'description'],
                node_types: Optional[List[str]] = None, limit: int = 20) -> List[dict]:
    """Simple text search across nodes"""
    conn = get_connection()
    cursor = conn.cursor()

    # Build search query
    search_clauses = []
    params = []

    for field in search_in:
        search_clauses.append(f'{field} LIKE ?')
        params.append(f'%{query}%')

    where_clause = ' OR '.join(search_clauses)

    # Add type filter if specified
    if node_types:
        type_placeholders = ','.join('?' * len(node_types))
        where_clause = f'({where_clause}) AND type IN ({type_placeholders})'
        params.extend(node_types)

    sql = f'SELECT * FROM nodes WHERE {where_clause} LIMIT ?'
    params.append(limit)

    cursor.execute(sql, params)
    results = [row_to_dict(row) for row in cursor.fetchall()]
    conn.close()

    return results

# ============================================================================
# STATS
# ============================================================================

def get_stats() -> dict:
    """Get knowledge graph statistics"""
    conn = get_connection()
    cursor = conn.cursor()

    stats = {}

    # Node stats
    cursor.execute('SELECT COUNT(*) FROM nodes')
    stats['nodes'] = {'total': cursor.fetchone()[0]}

    cursor.execute('SELECT type, COUNT(*) as count FROM nodes GROUP BY type ORDER BY count DESC')
    stats['nodes']['by_type'] = {row[0]: row[1] for row in cursor.fetchall()}

    cursor.execute('SELECT complexity, COUNT(*) as count FROM nodes WHERE complexity IS NOT NULL GROUP BY complexity')
    stats['nodes']['by_complexity'] = {row[0]: row[1] for row in cursor.fetchall()}

    # Edge stats
    cursor.execute('SELECT COUNT(*) FROM edges')
    stats['edges'] = {'total': cursor.fetchone()[0]}

    cursor.execute('SELECT type, COUNT(*) as count FROM edges GROUP BY type ORDER BY count DESC')
    stats['edges']['by_type'] = {row[0]: row[1] for row in cursor.fetchall()}

    cursor.execute('SELECT AVG(weight), MAX(weight), MIN(weight) FROM edges')
    row = cursor.fetchone()
    stats['edges']['avg_weight'] = round(row[0], 2) if row[0] else 0
    stats['edges']['max_weight'] = row[1] if row[1] else 0
    stats['edges']['min_weight'] = row[2] if row[2] else 0

    # Most connected nodes
    cursor.execute('''
        SELECT n.id, n.name, COUNT(*) as connections
        FROM nodes n
        LEFT JOIN edges e ON n.id = e.from_node OR n.id = e.to_node
        GROUP BY n.id
        ORDER BY connections DESC
        LIMIT 5
    ''')
    stats['most_connected'] = [
        {'id': row[0], 'name': row[1], 'connections': row[2]}
        for row in cursor.fetchall()
    ]

    conn.close()
    return stats


def init_graph_schema(db_path: str) -> None:
    """Idempotently create the graph (nodes + edges) schema on a SQLite DB.

    Mirrors the canonical schema that historically lived inside the tracked
    `master-kg.db` seed file. Used by the test conftest when no seed DB is
    present and by Commit 6's dual-read fixtures.
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS nodes (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            complexity TEXT,
            safety TEXT,
            token_cost INTEGER,
            use_frequency TEXT,
            syntax TEXT,
            doc_reference TEXT,
            behaviors TEXT,
            examples TEXT,
            patterns TEXT,
            use_cases TEXT,
            best_practices TEXT,
            warnings TEXT,
            alternatives TEXT,
            prerequisites TEXT,
            config TEXT,
            capabilities TEXT,
            advanced_features TEXT,
            integration TEXT,
            limitations TEXT,
            performance TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_nodes_type ON nodes(type);

        CREATE TABLE IF NOT EXISTS edges (
            id TEXT PRIMARY KEY,
            from_node TEXT NOT NULL,
            to_node TEXT NOT NULL,
            type TEXT NOT NULL,
            weight REAL DEFAULT 0.5,
            confidence REAL,
            description TEXT,
            synergy TEXT,
            examples TEXT,
            conditions TEXT,
            impact TEXT,
            anti_pattern TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (from_node) REFERENCES nodes(id),
            FOREIGN KEY (to_node) REFERENCES nodes(id)
        );
        CREATE INDEX IF NOT EXISTS idx_edges_from ON edges(from_node);
        CREATE INDEX IF NOT EXISTS idx_edges_to ON edges(to_node);
        CREATE INDEX IF NOT EXISTS idx_edges_type ON edges(type);
        """
    )
    conn.commit()
    conn.close()
