import json
import hashlib
import math
import os
import re
import sqlite3
import uuid
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional

import database as db
import provider_router

EMBEDDING_DIMENSIONS = 256
TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")

# ─── RAG scoring constants (Commit 7) ──────────────────────────────
# Hoisted from magic numbers in the original rag_query. Three notes:
#
# 1. LEXICAL_WEIGHT = 0.0 is explicit (Outside-the-Box blind spot 2).
#    When the Postgres path lands (no FTS column on embeddings yet),
#    the formula becomes `semantic * 8.0 + 0.0` rather than silently
#    `semantic * 8.0`. Operators decide if/when to port lexical into
#    Postgres tsvector as a separate cycle.
# 2. SEMANTIC_WEIGHT >> LEXICAL_WEIGHT preserves the original ratio.
# 3. The expansion constants tune how much the one-hop graph
#    neighborhood contributes vs. direct semantic match.
SEMANTIC_WEIGHT = 8.0
LEXICAL_WEIGHT = 0.0
EXPANSION_ANCHOR_WEIGHT = 0.35
EXPANSION_EDGE_WEIGHT = 1.0
EXPANSION_LEXICAL_WEIGHT = 0.5

# ─── RAM guard (Commit 7 — Red Team #1, score 9/10) ────────────────
# The legacy rag_query embeds every node in Python in a for-loop. On
# the web-components dataset (1770 nodes × 384-dim vectors) this OOMs
# the phone the moment a dual-read window opens. The guard refuses to
# enter the loop when EITHER:
#   * KG_PERSISTENCE_BACKEND != 'sqlite' (postgres/dual paths must
#     use embedding_repo_pg.fetch_similar's HNSW index, not the loop)
#   * node_count > NODE_COUNT_GUARD (the loop is fine for tiny graphs
#     but unsafe at scale regardless of backend)
NODE_COUNT_GUARD = 500


def utc_now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def ensure_intelligence_tables() -> None:
    conn = db.get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ai_proposals (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            intent TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            provider TEXT NOT NULL DEFAULT 'local',
            confidence REAL DEFAULT 0.0,
            patches TEXT NOT NULL,
            affected_nodes TEXT,
            provenance TEXT,
            validation TEXT,
            created_at TEXT NOT NULL,
            reviewed_at TEXT,
            reviewer TEXT,
            result TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_events (
            id TEXT PRIMARY KEY,
            event_type TEXT NOT NULL,
            actor TEXT NOT NULL,
            target_type TEXT,
            target_id TEXT,
            payload TEXT,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rag_sources (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            source_type TEXT NOT NULL DEFAULT 'text',
            metadata TEXT,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rag_embeddings (
            entity_kind TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            vector TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (entity_kind, entity_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kg_templates (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            steps TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kg_todos (
            id TEXT PRIMARY KEY,
            content TEXT NOT NULL,
            active_form TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            level INTEGER NOT NULL DEFAULT 1,
            graph_id TEXT,
            session_id TEXT,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


def audit_event(
    event_type: str,
    actor: str,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> None:
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO audit_events (id, event_type, actor, target_type, target_id, payload, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            f"audit_{uuid.uuid4().hex}",
            event_type,
            actor,
            target_type,
            target_id,
            json.dumps(payload or {}),
            utc_now(),
        ),
    )
    conn.commit()
    conn.close()


def analyze_gaps(limit: int = 20) -> Dict[str, Any]:
    nodes, _ = db.get_nodes(limit=10000)
    edges, _ = db.get_edges(limit=10000)

    degree: Dict[str, int] = defaultdict(int)
    outgoing_types: Dict[str, Counter] = defaultdict(Counter)
    incoming_types: Dict[str, Counter] = defaultdict(Counter)
    connected_pairs = set()

    for edge in edges:
        source = edge.get("from_node")
        target = edge.get("to_node")
        edge_type = edge.get("type", "related_to")
        if not source or not target:
            continue
        degree[source] += 1
        degree[target] += 1
        outgoing_types[source][edge_type] += 1
        incoming_types[target][edge_type] += 1
        connected_pairs.add((source, target))

    node_by_id = {node["id"]: node for node in nodes}
    gaps: List[Dict[str, Any]] = []

    for node in nodes:
        node_degree = degree.get(node["id"], 0)
        if node_degree == 0:
            gaps.append({
                "id": f"gap_orphan_{node['id']}",
                "kind": "orphan_node",
                "severity": "high",
                "node_ids": [node["id"]],
                "title": f"{node['name']} is disconnected",
                "description": "This node has no incoming or outgoing edges, so it is invisible to traversal and weak for RAG.",
                "recommendation": "Connect it to at least one prerequisite, parent concept, workflow, or evidence node.",
            })
        elif node_degree == 1:
            gaps.append({
                "id": f"gap_leaf_{node['id']}",
                "kind": "thin_context",
                "severity": "medium",
                "node_ids": [node["id"]],
                "title": f"{node['name']} has thin context",
                "description": "This node has only one graph connection.",
                "recommendation": "Add supporting evidence, examples, prerequisites, or related workflow edges.",
            })

    type_groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for node in nodes:
        type_groups[node.get("type", "unknown")].append(node)

    for node_type, typed_nodes in type_groups.items():
        if len(typed_nodes) < 2:
            continue
        sparse = [node for node in typed_nodes if degree.get(node["id"], 0) <= 1]
        if len(sparse) >= 2:
            sample = sparse[:4]
            gaps.append({
                "id": f"gap_sparse_type_{node_type}",
                "kind": "schema_coverage",
                "severity": "medium",
                "node_ids": [node["id"] for node in sample],
                "title": f"{node_type} nodes are under-connected",
                "description": f"{len(sparse)} nodes of this type have one or fewer relationships.",
                "recommendation": "Review whether this type needs required relationship patterns or a template.",
            })

    suggestions: List[Dict[str, Any]] = []
    by_type = defaultdict(list)
    for node in nodes:
        by_type[node.get("type", "unknown")].append(node)

    for edge in edges[:500]:
        source = node_by_id.get(edge.get("from_node"))
        target = node_by_id.get(edge.get("to_node"))
        if not source or not target:
            continue
        for candidate in by_type.get(source.get("type"), [])[:20]:
            if candidate["id"] == source["id"]:
                continue
            pair = (candidate["id"], target["id"])
            if pair not in connected_pairs:
                suggestions.append({
                    "from_node": candidate["id"],
                    "to_node": target["id"],
                    "edge_type": edge.get("type", "related_to"),
                    "description": f"Similar {source.get('type')} nodes often use this relationship pattern.",
                    "confidence": 0.52,
                    "reasoning": f"Mirrors {source.get('name')} -> {target.get('name')} via {edge.get('type')}.",
                })
                if len(suggestions) >= limit:
                    break
        if len(suggestions) >= limit:
            break

    return {
        "generated_at": utc_now(),
        "summary": {
            "nodes": len(nodes),
            "edges": len(edges),
            "gaps": min(len(gaps), limit),
            "suggested_edges": len(suggestions),
        },
        "gaps": gaps[:limit],
        "suggestions": suggestions,
    }


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        return json.dumps(value, sort_keys=True)
    return str(value)


def tokenize(text: str) -> List[str]:
    raw_tokens = [token.lower() for token in TOKEN_RE.findall(text)]
    tokens: List[str] = []
    for token in raw_tokens:
        if len(token) <= 2:
            continue
        tokens.append(token)
        if token.endswith("ing") and len(token) > 5:
            tokens.append(token[:-3])
        elif token.endswith("ed") and len(token) > 4:
            tokens.append(token[:-2])
        elif token.endswith("s") and len(token) > 4:
            tokens.append(token[:-1])
    return tokens


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hash_index(value: str) -> int:
    return int(hashlib.md5(value.encode("utf-8")).hexdigest()[:8], 16) % EMBEDDING_DIMENSIONS


def local_embedding(text: str) -> List[float]:
    vector = [0.0] * EMBEDDING_DIMENSIONS
    tokens = tokenize(text)
    for token in tokens:
        vector[hash_index(f"tok:{token}")] += 1.0
        if len(token) >= 5:
            for index in range(0, len(token) - 2):
                vector[hash_index(f"tri:{token[index:index + 3]}")] += 0.25

    length = math.sqrt(sum(value * value for value in vector))
    if not length:
        return vector
    return [value / length for value in vector]


def cosine_similarity(left: List[float], right: List[float]) -> float:
    if not left or not right:
        return 0.0
    return sum(a * b for a, b in zip(left, right))


def lexical_score(query: str, text: str) -> float:
    normalized_query = query.lower().strip()
    normalized_text = text.lower()
    score = 0.0
    if normalized_query and normalized_query in normalized_text:
        score += 4.0
    text_tokens = Counter(tokenize(normalized_text))
    for token in tokenize(normalized_query):
        score += min(text_tokens.get(token, 0), 3) * 0.75
    return score


def node_rag_text(node: Dict[str, Any]) -> str:
    fields = [
        node.get("name"),
        node.get("type"),
        node.get("description"),
        node.get("complexity"),
        node.get("syntax"),
        node.get("doc_reference"),
        node.get("behaviors"),
        node.get("examples"),
        node.get("patterns"),
        node.get("use_cases"),
        node.get("best_practices"),
        node.get("warnings"),
        node.get("capabilities"),
        node.get("limitations"),
    ]
    return " ".join(normalize_text(field) for field in fields if field)


def edge_rag_text(edge: Dict[str, Any], node_by_id: Dict[str, Dict[str, Any]]) -> str:
    source = node_by_id.get(edge.get("from_node"), {})
    target = node_by_id.get(edge.get("to_node"), {})
    fields = [
        source.get("name"),
        edge.get("type"),
        target.get("name"),
        edge.get("description"),
        edge.get("synergy"),
        edge.get("impact"),
        edge.get("examples"),
        edge.get("conditions"),
    ]
    return " ".join(normalize_text(field) for field in fields if field)


def fetch_rag_sources() -> List[Dict[str, Any]]:
    conn = db.get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM rag_sources ORDER BY created_at DESC")
        rows = [dict(row) for row in cursor.fetchall()]
    except sqlite3.OperationalError:
        rows = []
    conn.close()
    return rows


def get_or_create_embedding(
    provider: provider_router.EmbeddingProvider,
    entity_kind: str,
    entity_id: str,
    text: str,
    purpose: str = "document",
) -> List[float]:
    digest = content_hash(text)
    cache_entity_id = f"{provider.provider_id}:{provider.model_id}:{entity_id}"
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT content_hash, vector FROM rag_embeddings
        WHERE entity_kind = ? AND entity_id = ?
        """,
        (entity_kind, cache_entity_id),
    )
    row = cursor.fetchone()
    if row and row["content_hash"] == digest:
        conn.close()
        return json.loads(row["vector"])

    vector = provider.embed_one(text, purpose=purpose)
    cursor.execute(
        """
        INSERT INTO rag_embeddings (entity_kind, entity_id, content_hash, vector, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(entity_kind, entity_id) DO UPDATE SET
            content_hash = excluded.content_hash,
            vector = excluded.vector,
            updated_at = excluded.updated_at
        """,
        (entity_kind, cache_entity_id, digest, json.dumps(vector), utc_now()),
    )
    conn.commit()
    conn.close()
    return vector


def snippet(text: str, length: int = 240) -> str:
    compact = " ".join(text.split())
    if len(compact) <= length:
        return compact
    return compact[:length].rstrip() + "..."


class RagGuardError(RuntimeError):
    """Raised when rag_query refuses to enter the legacy O(n) loop.

    The exception type is distinct so /api/rag/query handlers can
    return a clean 503-equivalent diagnostic ('go embed the corpus
    first') rather than a generic 500 with a stack trace.
    """


def _rag_ram_guard_active(node_count: int) -> Optional[str]:
    """Return a refusal reason string if the legacy O(n) loop is
    unsafe to enter under the current backend, OR None if it's OK.

    The guard fires when:
      - KG_PERSISTENCE_BACKEND is anything but 'sqlite' (postgres
        and dual paths must use embedding_repo_pg.fetch_similar)
      - OR node_count exceeds NODE_COUNT_GUARD (500) regardless of
        backend (the loop OOMs even on sqlite for big graphs)
    """
    backend = os.getenv("KG_PERSISTENCE_BACKEND", "sqlite").lower()
    if backend != "sqlite":
        return (
            f"Refusing legacy O(n) embedding loop under "
            f"KG_PERSISTENCE_BACKEND={backend!r}. "
            f"Use the Postgres-backed retrieval path (Commit 7) — "
            f"call embedding_repo_pg.fetch_similar against the HNSW "
            f"index. Populate embeddings first with "
            f"`python3 backend/cli_embed_corpus.py`."
        )
    if node_count > NODE_COUNT_GUARD:
        return (
            f"Refusing legacy O(n) embedding loop on a graph with "
            f"{node_count} nodes (threshold is {NODE_COUNT_GUARD}). "
            f"Even on sqlite, the per-node ONNX inference will OOM "
            f"the device. Move to KG_PERSISTENCE_BACKEND=postgres "
            f"and use the HNSW retrieval path."
        )
    return None


def rag_query(query: str, limit: int = 8, embedding_provider: Optional[str] = None) -> Dict[str, Any]:
    ensure_intelligence_tables()
    nodes, _ = db.get_nodes(limit=10000)
    edges, _ = db.get_edges(limit=10000)

    # ── Vector backend resolution (Termux-stability follow-up) ──
    # vector_backend() returns 'pgvector' | 'sqlite_vec' | 'none'. Only
    # 'none' falls through to the legacy O(n) loop + RAM guard. sqlite_vec
    # and pgvector both skip the guard because they have C-speed indexes.
    from repository_router import vector_backend
    vec_backend = vector_backend()

    if vec_backend == "none":
        refusal = _rag_ram_guard_active(node_count=len(nodes))
        if refusal is not None:
            raise RagGuardError(refusal)
    sources = fetch_rag_sources()
    node_by_id = {node["id"]: node for node in nodes}
    provider = provider_router.get_embedding_provider(embedding_provider)
    try:
        query_vector = provider.embed_one(query, purpose="query")
    except Exception as exc:
        if provider.provider_id != "onnx_minilm":
            provider = provider_router.get_embedding_provider("onnx_minilm")
            query_vector = provider.embed_one(query, purpose="query")
        else:
            provider = provider_router.get_embedding_provider("local_hash")
            query_vector = provider.embed_one(query, purpose="query")

    candidates: List[Dict[str, Any]] = []

    if vec_backend == "sqlite_vec":
        # Fast path: ask sqlite-vec for the top (limit * overfetch) nearest
        # nodes by cosine distance. Only those get lexical scoring + the
        # candidate-build, so we never embed all N nodes at query time.
        # Embeddings must be pre-populated (run cli_embed_corpus.py once).
        import embedding_repo_sqlite_vec
        from repository_router import active_graph_slug
        conn = db.get_connection()
        try:
            top = embedding_repo_sqlite_vec.fetch_similar(
                conn,
                graph_id=None,  # sqlite-vec graph_id was always None pre-import
                query_vector=list(query_vector),
                limit=limit * 4,  # overfetch — lexical re-rank below trims
                entity_kind="node",
            )
        finally:
            conn.close()
        for hit in top:
            node = node_by_id.get(hit["entity_id"])
            if node is None:
                continue
            text = node_rag_text(node)
            # cosine distance ∈ [0,2] → similarity ∈ [-1,1]; clamp at 0.
            semantic = max(0.0, 1.0 - (hit["distance"] / 2.0))
            lexical = lexical_score(query, text)
            score = semantic * SEMANTIC_WEIGHT + lexical * LEXICAL_WEIGHT
            if score > 0:
                candidates.append({
                    "kind": "node",
                    "id": node["id"],
                    "title": node.get("name"),
                    "text": text,
                    "score": score,
                    "semantic_score": round(semantic, 4),
                    "lexical_score": round(lexical, 4),
                    "content_hash": content_hash(text),
                    "node": node,
                })
    else:
        for node in nodes:
            text = node_rag_text(node)
            try:
                node_vector = get_or_create_embedding(provider, "node", node["id"], text, purpose="document")
            except Exception:
                provider = provider_router.get_embedding_provider("local_hash")
                query_vector = provider.embed_one(query, purpose="query")
                node_vector = get_or_create_embedding(provider, "node", node["id"], text, purpose="document")
            semantic = cosine_similarity(query_vector, node_vector)
            lexical = lexical_score(query, text)
            score = semantic * SEMANTIC_WEIGHT + lexical * LEXICAL_WEIGHT
            if score > 0:
                candidates.append({
                    "kind": "node",
                    "id": node["id"],
                    "title": node.get("name"),
                    "text": text,
                    "score": score,
                    "semantic_score": round(semantic, 4),
                    "lexical_score": round(lexical, 4),
                    "content_hash": content_hash(text),
                    "node": node,
                })

    for source in sources:
        text = " ".join([
            normalize_text(source.get("title")),
            normalize_text(source.get("content")),
            normalize_text(source.get("metadata")),
        ])
        semantic = cosine_similarity(
            query_vector,
            get_or_create_embedding(provider, "source", source["id"], text, purpose="document"),
        )
        lexical = lexical_score(query, text)
        score = semantic * SEMANTIC_WEIGHT + lexical * LEXICAL_WEIGHT
        if score > 0:
            candidates.append({
                "kind": "source",
                "id": source["id"],
                "title": source.get("title"),
                "text": text,
                "score": score,
                "semantic_score": round(semantic, 4),
                "lexical_score": round(lexical, 4),
                "content_hash": content_hash(text),
                "source": source,
            })

    candidates.sort(key=lambda item: item["score"], reverse=True)

    # MMR-lite dedup: when two candidates have the same normalized text
    # (content_hash), keep only the higher-scoring one. Cheap but kills
    # the most common duplicate-noise case (same description copied
    # across nodes during import).
    _seen_hashes = set()
    deduped: List[Dict[str, Any]] = []
    for item in candidates:
        h = item.get("content_hash")
        if h is None:
            deduped.append(item)
            continue
        if h in _seen_hashes:
            continue
        _seen_hashes.add(h)
        deduped.append(item)
    candidates = deduped

    primary = candidates[:max(1, limit)]
    primary_node_ids = [item["id"] for item in primary if item["kind"] == "node"]

    neighbor_scores: Dict[str, Dict[str, Any]] = {}
    relationship_context: List[Dict[str, Any]] = []
    primary_score_by_node = {
        item["id"]: item["score"]
        for item in primary
        if item["kind"] == "node"
    }

    for edge in edges:
        source_id = edge.get("from_node")
        target_id = edge.get("to_node")
        if not source_id or not target_id:
            continue
        source_selected = source_id in primary_score_by_node
        target_selected = target_id in primary_score_by_node
        if not source_selected and not target_selected:
            continue

        related_id = target_id if source_selected else source_id
        anchor_id = source_id if source_selected else target_id
        related_node = node_by_id.get(related_id)
        anchor_node = node_by_id.get(anchor_id)
        if not related_node or not anchor_node or related_id in primary_node_ids:
            continue

        edge_weight = float(edge.get("weight") or 0.5)
        edge_text = edge_rag_text(edge, node_by_id)
        expansion_score = (
            primary_score_by_node[anchor_id] * EXPANSION_ANCHOR_WEIGHT
            + edge_weight * EXPANSION_EDGE_WEIGHT
            + lexical_score(query, edge_text) * EXPANSION_LEXICAL_WEIGHT
        )
        existing = neighbor_scores.get(related_id)
        if not existing or expansion_score > existing["score"]:
            neighbor_scores[related_id] = {
                "kind": "node",
                "id": related_id,
                "title": related_node.get("name"),
                "text": node_rag_text(related_node),
                "score": expansion_score,
                "semantic_score": 0.0,
                "lexical_score": round(lexical_score(query, node_rag_text(related_node)), 4),
                "node": related_node,
                "expanded_from": anchor_id,
                "via_edge": edge.get("id"),
            }

        relationship_context.append({
            "edge_id": edge.get("id"),
            "from_node": source_id,
            "from_title": node_by_id.get(source_id, {}).get("name"),
            "to_node": target_id,
            "to_title": node_by_id.get(target_id, {}).get("name"),
            "type": edge.get("type", "related_to"),
            "weight": edge_weight,
            "description": edge.get("description") or "",
        })

    expanded = sorted(neighbor_scores.values(), key=lambda item: item["score"], reverse=True)
    selected = (primary + expanded)[:limit]
    citations = []
    for item in selected:
        citation = {
            "kind": item["kind"],
            "id": item["id"],
            "title": item.get("title"),
            "snippet": snippet(item.get("text", "")),
            "score": round(item["score"], 4),
            "semantic_score": item.get("semantic_score", 0.0),
            "lexical_score": item.get("lexical_score", 0.0),
        }
        if item.get("expanded_from"):
            citation["expanded_from"] = item["expanded_from"]
            citation["via_edge"] = item.get("via_edge")
        citations.append(citation)

    top_titles = [citation["title"] for citation in citations[:3] if citation.get("title")]
    if citations:
        answer = (
            f"Retrieved {len(primary)} semantic matches and expanded them through "
            f"{len(relationship_context)} one-hop graph relationships. "
            f"Most relevant context: {', '.join(top_titles)}."
        )
    else:
        answer = (
            "No relevant graph or source context matched the query. Add source text, richer node descriptions, "
            "or relationships before asking this again."
        )

    overlay_node_ids = [c["id"] for c in citations if c.get("kind") == "node"]
    expanded_ids = [c["id"] for c in citations if c.get("expanded_from")]
    edge_ids = [
        r.get("edge_id") for r in relationship_context[:limit * 2]
        if r.get("edge_id")
    ]

    return {
        "query": query,
        "mode": "semantic_graph_rag",
        "answer": answer,
        "citations": citations,
        "graph_context": {
            "primary_node_ids": primary_node_ids,
            "expanded_node_ids": [item["id"] for item in expanded[:limit]],
            "relationships": relationship_context[:limit * 2],
        },
        "coverage": {
            "matched_nodes": len([item for item in selected if item["kind"] == "node"]),
            "matched_sources": len([item for item in selected if item["kind"] == "source"]),
            "expanded_neighbors": len(expanded),
            "retrieval_ready": bool(citations),
            "embedding_backend": provider.provider_id,
            "embedding_model": provider.model_id,
            "embedding_dimensions": provider.dimensions,
            "embedding_provider_chain": [
                provider.provider_id,           # active provider after fallbacks
            ],
            # The retrieval path that ran. Commit 7 SQLite legacy path is
            # in-process Python loop; the postgres-backed path (used when
            # the RAM guard sends callers elsewhere) is 'pgvector_hnsw'.
            "retrieval_path": "in_process_loop",
            "overlay_node_ids": overlay_node_ids,
            "expanded_ids": expanded_ids,
            "edge_ids": edge_ids,
            "target_backend": "pgvector",
            "scoring_weights": {
                "semantic": SEMANTIC_WEIGHT,
                "lexical": LEXICAL_WEIGHT,
                "expansion_anchor": EXPANSION_ANCHOR_WEIGHT,
                "expansion_edge": EXPANSION_EDGE_WEIGHT,
                "expansion_lexical": EXPANSION_LEXICAL_WEIGHT,
            },
        },
    }


def create_proposal(
    title: str,
    intent: str,
    patches: List[Dict[str, Any]],
    provider: str = "local",
    confidence: float = 0.0,
    provenance: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    proposal_id = f"prop_{uuid.uuid4().hex}"
    affected_nodes = sorted({
        value
        for patch in patches
        for value in [patch.get("node_id"), patch.get("from_node"), patch.get("to_node")]
        if value
    })
    validation = validate_patches(patches)

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO ai_proposals
        (id, title, intent, status, provider, confidence, patches, affected_nodes, provenance, validation, created_at)
        VALUES (?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            proposal_id,
            title,
            intent,
            provider,
            confidence,
            json.dumps(patches),
            json.dumps(affected_nodes),
            json.dumps(provenance or {}),
            json.dumps(validation),
            utc_now(),
        ),
    )
    conn.commit()
    conn.close()
    audit_event("proposal_created", "ai-router", "proposal", proposal_id, {"title": title})
    return get_proposal(proposal_id) or {}


def validate_patches(patches: List[Dict[str, Any]]) -> Dict[str, Any]:
    allowed = {"create_node", "update_node", "create_edge", "update_edge", "delete_edge"}
    errors = []
    for index, patch in enumerate(patches):
        operation = patch.get("op")
        if operation not in allowed:
            errors.append(f"Patch {index}: unsupported op '{operation}'")
        if operation == "create_node" and not patch.get("node"):
            errors.append(f"Patch {index}: create_node requires node")
        if operation == "create_edge" and not patch.get("edge"):
            errors.append(f"Patch {index}: create_edge requires edge")
        if operation == "update_node" and not patch.get("node_id"):
            errors.append(f"Patch {index}: update_node requires node_id")
    return {"valid": not errors, "errors": errors, "checked_at": utc_now()}


def list_proposals(status: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    conn = db.get_connection()
    cursor = conn.cursor()
    if status:
        cursor.execute(
            "SELECT * FROM ai_proposals WHERE status = ? ORDER BY created_at DESC LIMIT ?",
            (status, limit),
        )
    else:
        cursor.execute("SELECT * FROM ai_proposals ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [_proposal_row_to_dict(row) for row in rows]


def get_proposal(proposal_id: str) -> Optional[Dict[str, Any]]:
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM ai_proposals WHERE id = ?", (proposal_id,))
    row = cursor.fetchone()
    conn.close()
    return _proposal_row_to_dict(row) if row else None


def _proposal_row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    item = dict(row)
    for key in ["patches", "affected_nodes", "provenance", "validation", "result"]:
        if item.get(key):
            item[key] = json.loads(item[key])
    return item


def approve_proposal(proposal_id: str, reviewer: str = "user") -> Dict[str, Any]:
    proposal = get_proposal(proposal_id)
    if not proposal:
        raise ValueError("Proposal not found")
    if proposal["status"] != "pending":
        raise ValueError(f"Proposal is already {proposal['status']}")
    validation = proposal.get("validation") or validate_patches(proposal["patches"])
    if not validation.get("valid"):
        raise ValueError("; ".join(validation.get("errors", [])))

    applied = []
    for patch in proposal["patches"]:
        operation = patch["op"]
        if operation == "create_node":
            node = patch["node"]
            node.setdefault("id", f"node_{uuid.uuid4().hex[:12]}")
            node_id = db.create_node(node)
            if not node_id:
                raise ValueError("Failed to create node")
            applied.append({"op": operation, "id": node_id})
        elif operation == "update_node":
            if not db.update_node(patch["node_id"], patch.get("updates", {})):
                raise ValueError(f"Failed to update node {patch['node_id']}")
            applied.append({"op": operation, "id": patch["node_id"]})
        elif operation == "create_edge":
            edge = patch["edge"]
            edge.setdefault("id", f"edge_{uuid.uuid4().hex[:12]}")
            edge_id = db.create_edge(edge)
            if not edge_id:
                raise ValueError("Failed to create edge")
            applied.append({"op": operation, "id": edge_id})
        elif operation == "update_edge":
            if not db.update_edge(patch["edge_id"], patch.get("updates", {})):
                raise ValueError(f"Failed to update edge {patch['edge_id']}")
            applied.append({"op": operation, "id": patch["edge_id"]})
        elif operation == "delete_edge":
            if not db.delete_edge(patch["edge_id"]):
                raise ValueError(f"Failed to delete edge {patch['edge_id']}")
            applied.append({"op": operation, "id": patch["edge_id"]})

    result = {"applied": applied, "applied_at": utc_now()}
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE ai_proposals
        SET status = 'approved', reviewed_at = ?, reviewer = ?, result = ?
        WHERE id = ?
        """,
        (utc_now(), reviewer, json.dumps(result), proposal_id),
    )
    conn.commit()
    conn.close()
    audit_event("proposal_approved", reviewer, "proposal", proposal_id, result)
    return get_proposal(proposal_id) or {}


def reject_proposal(proposal_id: str, reviewer: str = "user") -> Dict[str, Any]:
    proposal = get_proposal(proposal_id)
    if not proposal:
        raise ValueError("Proposal not found")
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE ai_proposals
        SET status = 'rejected', reviewed_at = ?, reviewer = ?
        WHERE id = ?
        """,
        (utc_now(), reviewer, proposal_id),
    )
    conn.commit()
    conn.close()
    audit_event("proposal_rejected", reviewer, "proposal", proposal_id)
    return get_proposal(proposal_id) or {}
