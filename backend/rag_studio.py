import json
import hashlib
import os
import re
import signal
import sqlite3
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import database as db
import kg_intelligence as intelligence
import provider_router


BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
HOME_DIR = Path.home()
COOKBOOK_DIR = HOME_DIR / "openai-cookbook-kg-rag"
RUNTIME_LOG_DIR = ROOT_DIR / ".rag-runtime-logs"
PROJECTS_DIR = ROOT_DIR / "rag-projects"
LLAMA_SERVER = Path(os.getenv("LLAMA_SERVER", str(HOME_DIR / "llama.cpp" / "build" / "bin" / "llama-server")))
TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_./-]{2,}")
RUN_THREADS: Dict[str, threading.Thread] = {}
CANCELLED_RUNS: set[str] = set()
STOP_TERMS = {
    "about", "after", "also", "and", "are", "because", "been", "before", "being", "between",
    "but", "can", "could", "does", "for", "from", "have", "how", "into", "its", "more",
    "not", "one", "only", "other", "should", "some", "such", "than", "that", "the", "their",
    "then", "there", "these", "they", "this", "those", "through", "use", "used", "using",
    "was", "what", "when", "where", "which", "while", "with", "would", "you", "your",
}

PROJECT_TEMPLATES = [
    {
        "id": "generic",
        "name": "Generic KG-RAG",
        "description": "Concept, source, chunk, claim, and relation-oriented project.",
        "schema_summary": {"entities": 5, "relations": 5},
    },
    {
        "id": "code-docs",
        "name": "Code Docs RAG",
        "description": "Functions, classes, modules, imports, examples, and API references.",
        "schema_summary": {"entities": 6, "relations": 6},
    },
    {
        "id": "api-cookbook",
        "name": "API Cookbook RAG",
        "description": "Cookbook-style examples, endpoints, model ids, code patterns, and modules.",
        "schema_summary": {"entities": 6, "relations": 6},
    },
    {
        "id": "research",
        "name": "Research Archive RAG",
        "description": "Papers, claims, concepts, evidence, methods, and open questions.",
        "schema_summary": {"entities": 6, "relations": 6},
    },
]

RUNTIME_PROFILES = {
    "gguf_bge": {
        "provider_id": "gguf_bge",
        "name": "BGE Large GGUF",
        "model_path": ROOT_DIR / "models" / "gguf" / "bge-large" / "bge-large-en-v1.5.Q4_K_M.gguf",
        "port": 18181,
        "pooling": "mean",
        "env_name": "KG_GGUF_BGE_EMBED_URL",
        "backend_flag": "--gguf-bge",
    },
    "gguf_qwen": {
        "provider_id": "gguf_qwen",
        "name": "Qwen3 Embedding GGUF",
        "model_path": ROOT_DIR / "models" / "gguf" / "qwen" / "Qwen3-Embedding-0.6B-Q4_K_M.gguf",
        "port": 18182,
        "pooling": "last",
        "env_name": "KG_GGUF_QWEN_EMBED_URL",
        "backend_flag": "--gguf-qwen",
    },
}

RUNTIME_PROCESSES: Dict[str, subprocess.Popen] = {}


def ensure_tables() -> None:
    intelligence.ensure_intelligence_tables()
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS rag_projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            path TEXT,
            template TEXT,
            active_database_path TEXT,
            embedding_provider TEXT,
            metadata TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS rag_studio_state (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS rag_project_sources (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            title TEXT NOT NULL,
            source_type TEXT NOT NULL,
            path TEXT,
            content_hash TEXT NOT NULL,
            metadata TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS rag_pipeline_runs (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            status TEXT NOT NULL,
            stage TEXT NOT NULL,
            progress INTEGER NOT NULL DEFAULT 0,
            config TEXT,
            summary TEXT,
            error TEXT,
            proposal_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            finished_at TEXT
        )
        """
    )
    conn.commit()
    conn.close()
    PROJECTS_DIR.mkdir(exist_ok=True)


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True))


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip().lower()).strip("-")
    return slug[:48] or "rag-project"


def project_bundle_path(project_id: str, name: str) -> Path:
    return (PROJECTS_DIR / f"{project_id}-{safe_slug(name)}").resolve()


def schema_for_template(template: str) -> Dict[str, Any]:
    cookbook_schema = read_json(COOKBOOK_DIR / "config" / "schema.json", None)
    if template in {"api-cookbook", "code-docs"} and cookbook_schema:
        return cookbook_schema
    if template == "research":
        return {
            "entity_types": [
                {"name": "Paper", "description": "Research paper or report"},
                {"name": "Claim", "description": "Specific finding or assertion"},
                {"name": "Method", "description": "Technique, experiment, or protocol"},
                {"name": "Dataset", "description": "Data source used as evidence"},
                {"name": "Metric", "description": "Evaluation measure"},
                {"name": "OpenQuestion", "description": "Unresolved research direction"},
            ],
            "relation_types": [
                {"name": "supports", "description": "Evidence supports a claim"},
                {"name": "uses", "description": "Work uses a method, metric, or dataset"},
                {"name": "compares_to", "description": "Entity is compared with another"},
                {"name": "extends", "description": "Builds on prior work"},
                {"name": "contradicts", "description": "Conflicts with another claim"},
                {"name": "mentions", "description": "Loose reference"},
            ],
        }
    if template == "code-docs":
        return {
            "entity_types": [
                {"name": "Module", "description": "Package, module, or file"},
                {"name": "Class", "description": "Class or object type"},
                {"name": "Function", "description": "Function, method, or command"},
                {"name": "APIEndpoint", "description": "External API or SDK method"},
                {"name": "CodePattern", "description": "Reusable implementation idiom"},
                {"name": "Concept", "description": "Technical concept"},
            ],
            "relation_types": [
                {"name": "imports", "description": "Module import relationship"},
                {"name": "calls", "description": "Function/API call relationship"},
                {"name": "defines", "description": "Module defines a function/class"},
                {"name": "demonstrates", "description": "Example demonstrates a pattern"},
                {"name": "requires", "description": "Dependency or prerequisite"},
                {"name": "mentions", "description": "Loose reference"},
            ],
        }
    return {
        "entity_types": [
            {"name": "Concept", "description": "Important topic, idea, or term"},
            {"name": "Source", "description": "Document or imported source"},
            {"name": "Chunk", "description": "Text segment with provenance"},
            {"name": "Claim", "description": "Specific assertion from a source"},
            {"name": "Workflow", "description": "Step or process described by sources"},
        ],
        "relation_types": [
            {"name": "mentions", "description": "Source or chunk mentions an entity"},
            {"name": "supports", "description": "Evidence supports an entity or claim"},
            {"name": "requires", "description": "Prerequisite relationship"},
            {"name": "part_of", "description": "Hierarchical containment"},
            {"name": "related_to", "description": "General semantic relationship"},
        ],
    }


def default_project_config(template: str) -> Dict[str, Any]:
    return {
        "template": template,
        "chunk_size": 1200,
        "chunk_overlap": 150,
        "top_k": 8,
        "kg_walk_depth": 1,
        "embedding_provider": os.getenv("KG_EMBEDDING_PROVIDER", "onnx_minilm"),
        "extraction_provider": os.getenv("KG_EXTRACTION_PROVIDER", "gemini"),
        "apply_policy": "review_then_apply",
    }


def initialize_bundle(path: Path, name: str, template: str) -> None:
    for subdir in ["config", "sources", "embeddings", "kg", "eval", "runs", ".cache"]:
        (path / subdir).mkdir(parents=True, exist_ok=True)
    write_json(path / "config" / "config.json", default_project_config(template))
    write_json(path / "config" / "schema.json", schema_for_template(template))
    write_json(path / "config" / "prompts.json", {
        "extract_entities_relations": "Extract entities and relationships as strict JSON using the configured schema.",
    })
    write_json(path / "eval" / "queries.json", [])
    (path / "README.md").write_text(f"# {name}\n\nKG Factory NLKE bundle.\n")


def source_counts(project_id: str) -> int:
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM rag_project_sources WHERE project_id = ?", (project_id,))
    count = int(cursor.fetchone()[0])
    conn.close()
    return count


def run_counts(project_id: str) -> Dict[str, int]:
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM rag_pipeline_runs WHERE project_id = ?", (project_id,))
    runs = int(cursor.fetchone()[0])
    cursor.execute("SELECT COUNT(*) FROM rag_pipeline_runs WHERE project_id = ? AND status = 'completed'", (project_id,))
    completed = int(cursor.fetchone()[0])
    conn.close()
    return {"runs": runs, "completed_runs": completed}


def sqlite_count(path: Path, table: str) -> int:
    if not path.exists():
        return 0
    conn = sqlite3.connect(path)
    cursor = conn.cursor()
    try:
        cursor.execute(f'SELECT COUNT(*) FROM "{table}"')
        value = int(cursor.fetchone()[0])
    except Exception:
        value = 0
    conn.close()
    return value


def resolve_registry_path(raw_path: str) -> Path:
    path = Path(raw_path)
    if path.is_absolute():
        return path
    return (BACKEND_DIR / path).resolve()


def kg_databases() -> Dict[str, Any]:
    registry = read_json(BACKEND_DIR / "kg_databases.json", {"databases": []})
    databases = []
    for item in registry.get("databases", []):
        resolved = resolve_registry_path(item.get("path", ""))
        next_item = dict(item)
        next_item["resolved_path"] = str(resolved)
        next_item["available"] = resolved.exists()
        if next_item["available"]:
            next_item.setdefault("stats", {})
            next_item["stats"] = {
                **next_item["stats"],
                "size_mb": round(resolved.stat().st_size / (1024 * 1024), 2),
            }
        databases.append(next_item)
    return {
        "default_database": registry.get("default_database"),
        "schema_types": registry.get("schema_types", {}),
        "databases": databases,
    }


def cookbook_bundle_summary() -> Optional[Dict[str, Any]]:
    if not COOKBOOK_DIR.exists():
        return None
    config = read_json(COOKBOOK_DIR / "config" / "config.json", {})
    schema = read_json(COOKBOOK_DIR / "config" / "schema.json", {})
    prompts = read_json(COOKBOOK_DIR / "config" / "prompts.json", {})
    eval_queries = read_json(COOKBOOK_DIR / "eval" / "queries.json", [])
    sources = list((COOKBOOK_DIR / "sources").glob("*.json")) if (COOKBOOK_DIR / "sources").exists() else []
    return {
        "id": "bundle_openai_cookbook",
        "name": "OpenAI Cookbook KG-RAG",
        "kind": "bundle",
        "path": str(COOKBOOK_DIR),
        "available": True,
        "template": "api-cookbook",
        "description": "Existing KG-RAG bundle with sources, KG, vectors, prompts, schema, and eval queries.",
        "counts": {
            "sources": len(sources),
            "nodes": sqlite_count(COOKBOOK_DIR / "kg" / "kg.db", "nodes"),
            "edges": sqlite_count(COOKBOOK_DIR / "kg" / "kg.db", "edges"),
            "vectors": sqlite_count(COOKBOOK_DIR / "embeddings" / "vectors.db", "vectors"),
            "eval_queries": len(eval_queries),
        },
        "config": {
            "chunk_size": config.get("chunk_size"),
            "chunk_overlap": config.get("chunk_overlap"),
            "top_k": config.get("top_k"),
            "kg_walk_depth": config.get("kg_walk_depth"),
            "embedding_model": config.get("embedding_model"),
        },
        "schema_summary": {
            "entities": len(schema.get("entity_types", [])),
            "relations": len(schema.get("relation_types", [])),
        },
        "prompt_presets": [key for key in prompts.keys() if not key.startswith("_")],
    }


def db_projects() -> List[Dict[str, Any]]:
    ensure_tables()
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM rag_projects ORDER BY updated_at DESC")
    rows = cursor.fetchall()
    conn.close()
    projects = []
    for row in rows:
        item = dict(row)
        item["metadata"] = json.loads(item["metadata"] or "{}")
        item["available"] = bool(item.get("path") and Path(item["path"]).exists())
        item["counts"] = {
            "sources": source_counts(item["id"]),
            **run_counts(item["id"]),
        }
        item["stages"] = stage_status(template=item.get("template") or "generic", project=item)
        projects.append(item)
    return projects


def project_templates() -> List[Dict[str, Any]]:
    return PROJECT_TEMPLATES


def list_projects() -> Dict[str, Any]:
    projects = db_projects()
    cookbook = cookbook_bundle_summary()
    if cookbook:
        projects.append(cookbook)
    for item in kg_databases()["databases"]:
        projects.append({
            "id": f"kg_{item['id']}",
            "name": item["name"],
            "kind": "kg_database",
            "path": item.get("resolved_path"),
            "available": item.get("available", False),
            "template": item.get("schema_type", "standard"),
            "description": item.get("description", ""),
            "counts": item.get("stats", {}),
            "database_id": item["id"],
        })
    return {"templates": PROJECT_TEMPLATES, "projects": projects, "active_project": get_state("active_project")}


def create_project(name: str, template: str = "generic") -> Dict[str, Any]:
    ensure_tables()
    template_ids = {item["id"] for item in PROJECT_TEMPLATES}
    if template not in template_ids:
        template = "generic"
    project_id = f"proj_{int(time.time())}_{hashlib.md5(name.encode('utf-8')).hexdigest()[:6]}"
    bundle_path = project_bundle_path(project_id, name)
    initialize_bundle(bundle_path, name, template)
    metadata = {
        "stages": stage_status(template=template),
        "source_drafts": [],
        "retrieval_config": {"top_k": 8, "kg_walk_depth": 1},
        "bundle_layout": ["config", "sources", "embeddings", "kg", "eval", "runs"],
    }
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO rag_projects
        (id, name, kind, path, template, active_database_path, embedding_provider, metadata, created_at, updated_at)
        VALUES (?, ?, 'bundle', ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project_id,
            name,
            str(bundle_path),
            template,
            str(db.DATABASE_PATH),
            os.getenv("KG_EMBEDDING_PROVIDER", "onnx_minilm"),
            json.dumps(metadata),
            now(),
            now(),
        ),
    )
    conn.commit()
    conn.close()
    return get_project(project_id) or {}


def get_project(project_id: str) -> Optional[Dict[str, Any]]:
    for project in list_projects()["projects"]:
        if project["id"] == project_id:
            if "stages" not in project:
                project["stages"] = stage_status(project=project)
            return project
    return None


def stage_status(template: str = "generic", project: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    counts = (project or {}).get("counts", {})
    kind = (project or {}).get("kind", "scratch")
    return [
        {"id": "project", "label": "Project", "status": "ready", "detail": kind},
        {"id": "sources", "label": "Sources", "status": "ready" if counts.get("sources") else "draft", "detail": f"{counts.get('sources', 0)} sources"},
        {"id": "schema", "label": "Schema", "status": "ready", "detail": template},
        {"id": "chunk", "label": "Chunk", "status": "configured", "detail": "editable config"},
        {"id": "embed", "label": "Embed", "status": "ready" if counts.get("vectors") else "configured", "detail": f"{counts.get('vectors', 0)} vectors"},
        {"id": "graph", "label": "Graph", "status": "ready" if counts.get("nodes") else "configured", "detail": f"{counts.get('nodes', 0)} nodes"},
        {"id": "retrieve", "label": "Retrieve/Eval", "status": "ready", "detail": f"{counts.get('eval_queries', 0)} eval queries"},
    ]


def set_state(key: str, value: str) -> None:
    ensure_tables()
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO rag_studio_state (key, value, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (key, value, now()),
    )
    conn.commit()
    conn.close()


def get_state(key: str) -> Optional[str]:
    ensure_tables()
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM rag_studio_state WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


def activate_project(project_id: str) -> Dict[str, Any]:
    project = get_project(project_id)
    if not project:
        raise ValueError("Project not found")
    set_state("active_project", project_id)
    return {"active_project": project_id, "project": project}


def activate_database(database_id: str) -> Dict[str, Any]:
    registry = kg_databases()
    match = next((item for item in registry["databases"] if item["id"] == database_id), None)
    if not match:
        raise ValueError("Database not found in registry")
    if not match.get("available"):
        raise ValueError("Database file is not available")
    db.DATABASE_PATH = Path(match["resolved_path"])
    set_state("active_database", database_id)
    return {"active_database": database_id, "database_path": str(db.DATABASE_PATH), "database": match}


def require_bundle_project(project_id: str) -> Dict[str, Any]:
    project = get_project(project_id)
    if not project:
        raise ValueError("Project not found")
    path = Path(project.get("path") or "")
    if project.get("kind") not in {"bundle", "scratch"} or not path.exists():
        raise ValueError("Pipeline runs require a KG Factory bundle project")
    return project


def is_safe_source_path(path: Path) -> bool:
    resolved = path.expanduser().resolve()
    allowed_roots = [ROOT_DIR.resolve(), HOME_DIR.resolve()]
    return any(resolved == root or root in resolved.parents for root in allowed_roots)


def read_local_sources(raw_path: str, limit: int = 24) -> List[Dict[str, str]]:
    path = Path(raw_path).expanduser().resolve()
    if not is_safe_source_path(path):
        raise ValueError("Source path is outside the allowlisted workspace/home roots")
    if not path.exists():
        raise ValueError("Source path does not exist")
    files = [path] if path.is_file() else [
        item for item in sorted(path.rglob("*"))
        if item.is_file() and item.suffix.lower() in {".txt", ".md", ".json", ".py", ".ts", ".tsx", ".js", ".jsx"}
    ][:limit]
    sources = []
    for item in files:
        try:
            text = item.read_text(errors="replace")
        except Exception:
            continue
        if text.strip():
            sources.append({"title": item.name, "content": text[:200000], "path": str(item)})
    return sources


def add_project_source(
    project_id: str,
    title: str,
    content: Optional[str] = None,
    source_type: str = "text",
    path: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    project = require_bundle_project(project_id)
    bundle = Path(project["path"])
    imported: List[Dict[str, str]]
    if source_type == "path":
        if not path:
            raise ValueError("path source requires a path")
        imported = read_local_sources(path)
        if not imported:
            raise ValueError("No supported text files found at path")
    else:
        if not content or not content.strip():
            raise ValueError("text source requires content")
        imported = [{"title": title or "Pasted source", "content": content, "path": path or ""}]

    created = []
    conn = db.get_connection()
    cursor = conn.cursor()
    for item in imported:
        source_id = f"src_{hashlib.sha1((project_id + item['title'] + item['content']).encode('utf-8')).hexdigest()[:16]}"
        content_hash = hashlib.sha256(item["content"].encode("utf-8")).hexdigest()
        payload = {
            "id": source_id,
            "project_id": project_id,
            "title": item["title"],
            "source_type": "path" if item.get("path") else "text",
            "path": item.get("path") or "",
            "content_hash": content_hash,
            "content": item["content"],
            "metadata": metadata or {},
            "created_at": now(),
        }
        write_json(bundle / "sources" / f"{source_id}.json", payload)
        cursor.execute(
            """
            INSERT OR REPLACE INTO rag_project_sources
            (id, project_id, title, source_type, path, content_hash, metadata, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source_id,
                project_id,
                item["title"],
                payload["source_type"],
                payload["path"],
                content_hash,
                json.dumps(metadata or {}),
                payload["created_at"],
            ),
        )
        created.append({key: payload[key] for key in ["id", "project_id", "title", "source_type", "path", "content_hash", "created_at"]})
    cursor.execute("UPDATE rag_projects SET updated_at = ? WHERE id = ?", (now(), project_id))
    conn.commit()
    conn.close()
    return {"project": get_project(project_id), "sources": created}


def list_project_sources(project_id: str) -> Dict[str, Any]:
    project = require_bundle_project(project_id)
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM rag_project_sources WHERE project_id = ? ORDER BY created_at DESC", (project_id,))
    rows = cursor.fetchall()
    conn.close()
    sources = []
    for row in rows:
        item = dict(row)
        item["metadata"] = json.loads(item.get("metadata") or "{}")
        item["available"] = (Path(project["path"]) / "sources" / f"{item['id']}.json").exists()
        sources.append(item)
    return {"project_id": project_id, "sources": sources}


def chunk_text(text: str, chunk_size: int, overlap: int) -> List[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    chunk_size = max(300, min(int(chunk_size), 6000))
    overlap = max(0, min(int(overlap), chunk_size // 2))
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return chunks


def load_source_payloads(project: Dict[str, Any]) -> List[Dict[str, Any]]:
    bundle = Path(project["path"])
    payloads = []
    for path in sorted((bundle / "sources").glob("*.json")):
        payload = read_json(path, {})
        if payload.get("content"):
            payloads.append(payload)
    return payloads


def update_run(run_id: str, **updates: Any) -> None:
    if not updates:
        return
    updates["updated_at"] = now()
    conn = db.get_connection()
    cursor = conn.cursor()
    fields = []
    values = []
    for key, value in updates.items():
        fields.append(f"{key} = ?")
        if isinstance(value, (dict, list)):
            value = json.dumps(value)
        values.append(value)
    values.append(run_id)
    cursor.execute(f"UPDATE rag_pipeline_runs SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    conn.close()


def append_run_log(project: Dict[str, Any], run_id: str, message: str) -> None:
    log_path = Path(project["path"]) / "runs" / f"{run_id}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a") as handle:
        handle.write(f"{now()} {message}\n")


def generation_provider_status() -> Dict[str, Any]:
    providers = {
        "gemini": {"id": "gemini", "available": bool(os.getenv("GEMINI_API_KEY")), "model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash")},
        "openai": {"id": "openai", "available": bool(os.getenv("OPENAI_API_KEY")), "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini")},
        "anthropic": {"id": "anthropic", "available": bool(os.getenv("ANTHROPIC_API_KEY")), "model": os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")},
        "heuristic": {"id": "heuristic", "available": True, "model": "local_terms_v1"},
    }
    selected = os.getenv("KG_EXTRACTION_PROVIDER", "gemini")
    return {"selected": selected, "providers": providers}


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except Exception:
        return None


def llm_extract(chunks: List[Dict[str, Any]], schema: Dict[str, Any], provider_id: str) -> Dict[str, Any]:
    sample = "\n\n".join(f"[{item['id']}]\n{item['text'][:1400]}" for item in chunks[:8])
    prompt = (
        "Extract a knowledge graph proposal as strict JSON with keys entities and relations. "
        "Each entity needs name, type, description, confidence, source_chunk_ids. "
        "Each relation needs source, target, type, description, confidence, source_chunk_ids. "
        f"Allowed schema: {json.dumps(schema)}\n\nText:\n{sample}"
    )
    try:
        if provider_id == "gemini" and os.getenv("GEMINI_API_KEY"):
            try:
                os.environ["GOOGLE_API_KEY"] = os.getenv("GEMINI_API_KEY", "")
                from google import genai
                from google.genai import types
                client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
                response = client.models.generate_content(
                    model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash"),
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        thinking_config=types.ThinkingConfig(
                            thinking_level=os.getenv("GEMINI_THINKING_LEVEL", "medium")
                        ),
                    ),
                )
                parsed = extract_json_object(getattr(response, "text", "") or "")
                if parsed:
                    parsed["_provider"] = "gemini"
                    return parsed
                return {"_error": "Gemini returned no parseable JSON"}
            except Exception as exc:
                return {"_error": f"Gemini extraction failed: {exc}"}
        if provider_id == "openai" and os.getenv("OPENAI_API_KEY"):
            from openai import OpenAI
            client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            response = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
            )
            parsed = json.loads(response.choices[0].message.content or "{}")
            parsed["_provider"] = "openai"
            return parsed
        if provider_id == "anthropic" and os.getenv("ANTHROPIC_API_KEY"):
            from anthropic import Anthropic
            client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
            response = client.messages.create(
                model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514"),
                max_tokens=3000,
                messages=[{"role": "user", "content": prompt}],
            )
            text = "".join(getattr(block, "text", "") for block in response.content)
            parsed = extract_json_object(text)
            if parsed:
                parsed["_provider"] = "anthropic"
                return parsed
            return {"_error": "Anthropic returned no parseable JSON"}
    except Exception as exc:
        return {"_error": f"{provider_id} extraction failed: {exc}"}
    return {"_error": f"{provider_id} is not configured"}


def heuristic_extract(chunks: List[Dict[str, Any]], schema: Dict[str, Any]) -> Dict[str, Any]:
    entity_type = (schema.get("entity_types") or [{"name": "Concept"}])[0]["name"]
    relation_type = (schema.get("relation_types") or [{"name": "mentions"}])[0]["name"]
    terms: Dict[str, Dict[str, Any]] = {}
    for chunk in chunks:
        seen = []
        for token in TOKEN_RE.findall(chunk["text"]):
            clean = token.strip(".,:;()[]{}").replace("_", " ")
            lower = clean.lower()
            if len(clean) < 4 or lower in STOP_TERMS or lower.endswith("ional"):
                continue
            if clean.islower() and "-" not in clean and "/" not in clean and len(clean) < 7:
                continue
            if lower not in [item.lower() for item in seen]:
                seen.append(clean)
            if len(seen) >= 8:
                break
        for term in seen:
            key = term.lower()
            entry = terms.setdefault(key, {
                "name": term[:80],
                "type": entity_type,
                "description": f"Concept mentioned in imported source chunks: {term}",
                "confidence": 0.48,
                "source_chunk_ids": [],
            })
            entry["source_chunk_ids"].append(chunk["id"])
    entities = list(terms.values())[:24]
    relations = []
    for left, right in zip(entities, entities[1:]):
        relations.append({
            "source": left["name"],
            "target": right["name"],
            "type": relation_type,
            "description": "Co-mentioned in adjacent extracted source context.",
            "confidence": 0.42,
            "source_chunk_ids": list(set(left["source_chunk_ids"] + right["source_chunk_ids"]))[:4],
        })
    return {"entities": entities, "relations": relations, "provider": "heuristic"}


def _latest_extraction_path(bundle: Path) -> Optional[Path]:
    """Return the newest <run_id>.extraction.json under bundle/kg/, or None."""
    kg_dir = bundle / "kg"
    if not kg_dir.exists():
        return None
    candidates = sorted(
        (p for p in kg_dir.glob("*.extraction.json") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def project_graph(project_id: str) -> Dict[str, Any]:
    """
    Project a rag-project's latest KG extraction as graph {nodes, edges, stats}.

    Reads the most recent proj_<id>/kg/<run_id>.extraction.json. Returns an empty
    graph (no error) when the project has no extraction yet — Stage 4's
    rag-graph-pipeline studio surfaces this as "no graph extracted yet"
    rather than treating it as a 404.

    Node id derivation mirrors patches_from_extraction so the same sha1
    scheme survives if a later stage wires this projection into graph
    patches (avoids cross-projection id drift).
    """
    project = require_bundle_project(project_id)
    bundle = Path(project["path"])
    extraction_path = _latest_extraction_path(bundle)

    if extraction_path is None:
        return {
            "nodes": [],
            "edges": [],
            "stats": {
                "entity_count": 0,
                "relation_count": 0,
                "provider": "",
                "run_id": "",
                "message": "No extraction.json found under bundle/kg/. Run a pipeline to populate.",
            },
        }

    run_id = extraction_path.stem.replace(".extraction", "")
    extraction = read_json(extraction_path, {}) or {}
    entities = extraction.get("entities") or []
    relations = extraction.get("relations") or []

    node_ids: Dict[str, str] = {}
    nodes: List[Dict[str, Any]] = []
    for entity in entities:
        name = str(entity.get("name") or "").strip()
        if not name:
            continue
        node_id = f"nlke_{hashlib.sha1((project['id'] + name).encode('utf-8')).hexdigest()[:12]}"
        # First occurrence wins; later duplicates collapse onto the same id.
        if name.lower() not in node_ids:
            node_ids[name.lower()] = node_id
            nodes.append({
                "id": node_id,
                "label": name[:160],
                "type": str(entity.get("type") or "Concept")[:64],
                "confidence": float(entity.get("confidence") or 0.5),
                "source_chunk_ids": entity.get("source_chunk_ids") or [],
                "description": str(entity.get("description") or "")[:2000],
            })

    edges: List[Dict[str, Any]] = []
    seen_edge_ids: set[str] = set()
    for relation in relations:
        source = node_ids.get(str(relation.get("source") or "").lower())
        target = node_ids.get(str(relation.get("target") or "").lower())
        if not source or not target or source == target:
            continue
        rel_type = str(relation.get("type") or "related_to")[:64]
        edge_id = f"nlke_edge_{hashlib.sha1((source + target + rel_type).encode('utf-8')).hexdigest()[:12]}"
        if edge_id in seen_edge_ids:
            continue
        seen_edge_ids.add(edge_id)
        edges.append({
            "id": edge_id,
            "source": source,
            "target": target,
            "type": rel_type,
            "confidence": float(relation.get("confidence") or 0.5),
            "description": str(relation.get("description") or "")[:1000],
        })

    return {
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "entity_count": len(nodes),
            "relation_count": len(edges),
            "provider": str(extraction.get("provider") or ""),
            "run_id": run_id,
        },
    }


def patches_from_extraction(project: Dict[str, Any], extraction: Dict[str, Any]) -> List[Dict[str, Any]]:
    entities = extraction.get("entities") or []
    relations = extraction.get("relations") or []
    node_ids: Dict[str, str] = {}
    patches: List[Dict[str, Any]] = []
    for entity in entities[:40]:
        name = str(entity.get("name") or "").strip()
        if not name:
            continue
        node_id = f"nlke_{hashlib.sha1((project['id'] + name).encode('utf-8')).hexdigest()[:12]}"
        node_ids[name.lower()] = node_id
        patches.append({
            "op": "create_node",
            "node": {
                "id": node_id,
                "type": str(entity.get("type") or "Concept")[:64],
                "name": name[:160],
                "description": str(entity.get("description") or f"Extracted from {project['name']}")[:2000],
                "examples": entity.get("source_chunk_ids") or [],
            },
            "confidence": float(entity.get("confidence") or 0.5),
            "source_chunk_ids": entity.get("source_chunk_ids") or [],
        })
    for relation in relations[:60]:
        source = node_ids.get(str(relation.get("source") or "").lower())
        target = node_ids.get(str(relation.get("target") or "").lower())
        if not source or not target or source == target:
            continue
        patches.append({
            "op": "create_edge",
            "edge": {
                "id": f"nlke_edge_{hashlib.sha1((source + target + str(relation.get('type'))).encode('utf-8')).hexdigest()[:12]}",
                "from_node": source,
                "to_node": target,
                "type": str(relation.get("type") or "related_to")[:64],
                "description": str(relation.get("description") or "Extracted relationship")[:1000],
                "weight": max(0.1, min(float(relation.get("confidence") or 0.5), 1.0)),
            },
            "confidence": float(relation.get("confidence") or 0.5),
            "source_chunk_ids": relation.get("source_chunk_ids") or [],
        })
    return patches


def run_pipeline_worker(run_id: str) -> None:
    run = get_pipeline_run(run_id)
    if not run:
        return
    project = require_bundle_project(run["project_id"])
    bundle = Path(project["path"])
    config = {**default_project_config(project.get("template") or "generic"), **(run.get("config") or {})}
    try:
        append_run_log(project, run_id, "Starting NLKE pipeline")
        update_run(run_id, status="running", stage="sources", progress=8)
        sources = load_source_payloads(project)
        if not sources:
            raise ValueError("Project has no sources")
        if run_id in CANCELLED_RUNS:
            raise ValueError("Run cancelled")

        append_run_log(project, run_id, f"Loaded {len(sources)} source(s)")
        chunks = []
        for source in sources:
            for index, text in enumerate(chunk_text(source["content"], config["chunk_size"], config["chunk_overlap"])):
                chunks.append({
                    "id": f"chk_{hashlib.sha1((source['id'] + str(index) + text[:80]).encode('utf-8')).hexdigest()[:16]}",
                    "source_id": source["id"],
                    "source_title": source["title"],
                    "chunk_index": index,
                    "text": text,
                })
        write_json(bundle / "runs" / f"{run_id}.chunks.json", chunks)
        update_run(run_id, stage="chunk", progress=25)
        append_run_log(project, run_id, f"Created {len(chunks)} chunk(s)")

        provider = provider_router.get_embedding_provider(config.get("embedding_provider"))
        vectors = provider.embed([chunk["text"] for chunk in chunks], purpose="document")
        vector_payload = [
            {
                "chunk_id": chunk["id"],
                "source_id": chunk["source_id"],
                "source_title": chunk["source_title"],
                "embedding_provider": provider.provider_id,
                "embedding_model": provider.model_id,
                "dimensions": len(vector),
                "text_preview": chunk["text"][:240],
                "vector": vector,
            }
            for chunk, vector in zip(chunks, vectors)
        ]
        write_json(bundle / "embeddings" / f"{run_id}.vectors.json", vector_payload)
        update_run(run_id, stage="embed", progress=50)
        append_run_log(project, run_id, f"Embedded {len(vector_payload)} chunk(s) with {provider.provider_id}")

        schema = read_json(bundle / "config" / "schema.json", schema_for_template(project.get("template") or "generic"))
        requested_provider = config.get("extraction_provider") or "gemini"
        extraction = llm_extract(chunks, schema, requested_provider)
        extraction_provider = requested_provider
        if not extraction or not extraction.get("entities"):
            if extraction and extraction.get("_error"):
                append_run_log(project, run_id, extraction["_error"])
            extraction = heuristic_extract(chunks, schema)
            extraction_provider = "heuristic"
        write_json(bundle / "kg" / f"{run_id}.extraction.json", extraction)
        update_run(run_id, stage="extract", progress=72)
        append_run_log(project, run_id, f"Extracted {len(extraction.get('entities', []))} entities using {extraction_provider}")

        patches = patches_from_extraction(project, extraction)
        proposal = intelligence.create_proposal(
            title=f"NLKE proposal for {project['name']}",
            intent=f"Create reviewed graph changes from pipeline run {run_id}",
            patches=patches,
            provider=extraction_provider,
            confidence=0.64 if extraction_provider != "heuristic" else 0.45,
            provenance={
                "source": "rag_studio_nlke_pipeline",
                "project_id": project["id"],
                "run_id": run_id,
                "bundle_path": str(bundle),
                "chunk_count": len(chunks),
                "source_count": len(sources),
            },
        )
        summary = {
            "sources": len(sources),
            "chunks": len(chunks),
            "vectors": len(vector_payload),
            "entities": len(extraction.get("entities", [])),
            "relations": len(extraction.get("relations", [])),
            "patches": len(patches),
            "proposal_id": proposal.get("id"),
            "embedding_provider": provider.provider_id,
            "extraction_provider": extraction_provider,
        }
        write_json(bundle / "runs" / f"{run_id}.summary.json", summary)
        update_run(run_id, status="completed", stage="proposal", progress=100, summary=summary, proposal_id=proposal.get("id"), finished_at=now())
        append_run_log(project, run_id, f"Completed with proposal {proposal.get('id')}")
    except Exception as exc:
        update_run(run_id, status="failed", stage="error", error=str(exc), finished_at=now())
        append_run_log(project, run_id, f"Failed: {exc}")


def create_pipeline_run(project_id: str, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    project = require_bundle_project(project_id)
    run_id = f"run_{int(time.time())}_{hashlib.md5(project_id.encode('utf-8')).hexdigest()[:6]}"
    merged_config = {**default_project_config(project.get("template") or "generic"), **(config or {})}
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO rag_pipeline_runs
        (id, project_id, status, stage, progress, config, summary, created_at, updated_at)
        VALUES (?, ?, 'queued', 'queued', 0, ?, ?, ?, ?)
        """,
        (run_id, project_id, json.dumps(merged_config), json.dumps({}), now(), now()),
    )
    conn.commit()
    conn.close()
    thread = threading.Thread(target=run_pipeline_worker, args=(run_id,), daemon=True)
    RUN_THREADS[run_id] = thread
    thread.start()
    return get_pipeline_run(run_id) or {}


def list_pipeline_runs(project_id: str) -> Dict[str, Any]:
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM rag_pipeline_runs WHERE project_id = ? ORDER BY created_at DESC LIMIT 50", (project_id,))
    rows = cursor.fetchall()
    conn.close()
    return {"project_id": project_id, "runs": [_run_row_to_dict(row) for row in rows]}


def _run_row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    item = dict(row)
    for key in ["config", "summary"]:
        item[key] = json.loads(item.get(key) or "{}")
    return item


def get_pipeline_run(run_id: str) -> Optional[Dict[str, Any]]:
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM rag_pipeline_runs WHERE id = ?", (run_id,))
    row = cursor.fetchone()
    conn.close()
    return _run_row_to_dict(row) if row else None


def cancel_pipeline_run(run_id: str) -> Dict[str, Any]:
    CANCELLED_RUNS.add(run_id)
    run = get_pipeline_run(run_id)
    if run and run["status"] in {"queued", "running"}:
        update_run(run_id, status="cancelled", stage="cancelled", finished_at=now())
    return get_pipeline_run(run_id) or {"id": run_id, "status": "cancelled"}


def pipeline_run_logs(run_id: str, lines: int = 160) -> Dict[str, Any]:
    run = get_pipeline_run(run_id)
    if not run:
        raise ValueError("Run not found")
    project = require_bundle_project(run["project_id"])
    log_path = Path(project["path"]) / "runs" / f"{run_id}.log"
    if not log_path.exists():
        return {"run_id": run_id, "logs": []}
    return {"run_id": run_id, "logs": log_path.read_text(errors="replace").splitlines()[-max(1, min(lines, 500)) :]}


def nl_command_preview(project_id: str, intent: str) -> Dict[str, Any]:
    project = require_bundle_project(project_id)
    lowered = intent.lower()
    config = default_project_config(project.get("template") or "generic")
    if "small" in lowered or "quick" in lowered:
        config.update({"chunk_size": 800, "chunk_overlap": 80})
    if "deep" in lowered or "large" in lowered:
        config.update({"chunk_size": 1600, "chunk_overlap": 220})
    for provider_id in provider_router.embedding_providers().keys():
        if provider_id.lower() in lowered:
            config["embedding_provider"] = provider_id
    for provider_id in generation_provider_status()["providers"].keys():
        if provider_id in lowered:
            config["extraction_provider"] = provider_id
    return {
        "project_id": project_id,
        "intent": intent,
        "actions": ["start_pipeline_run"],
        "config": config,
        "requires_confirmation": True,
        "notes": ["Preview only; no run starts until confirmed."],
    }


def import_cookbook_bundle() -> Dict[str, Any]:
    if not COOKBOOK_DIR.exists():
        raise ValueError("OpenAI Cookbook KG-RAG bundle not found")
    project = create_project("OpenAI Cookbook Import", "api-cookbook")
    bundle = Path(project["path"])
    source_count = 0
    for source_path in sorted((COOKBOOK_DIR / "sources").glob("*.json"))[:200]:
        payload = read_json(source_path, {})
        text = payload.get("text") or payload.get("content") or ""
        if text:
            add_project_source(
                project["id"],
                title=payload.get("source_file") or source_path.stem,
                content=text,
                source_type="text",
                metadata={"imported_from": str(source_path), "cell_type": payload.get("cell_type")},
            )
            source_count += 1
    write_json(bundle / "config" / "schema.json", read_json(COOKBOOK_DIR / "config" / "schema.json", schema_for_template("api-cookbook")))
    return {"project": get_project(project["id"]), "imported_sources": source_count, "source_bundle": str(COOKBOOK_DIR)}


def runtime_status() -> Dict[str, Any]:
    profiles = []
    for profile_id, profile in RUNTIME_PROFILES.items():
        proc = RUNTIME_PROCESSES.get(profile_id)
        running = bool(proc and proc.poll() is None)
        profiles.append({
            "id": profile_id,
            "provider_id": profile["provider_id"],
            "name": profile["name"],
            "model_path": str(profile["model_path"]),
            "model_available": profile["model_path"].exists(),
            "default_port": profile["port"],
            "pooling": profile["pooling"],
            "running": running,
            "pid": proc.pid if running else None,
            "url": f"http://127.0.0.1:{profile['port']}/embedding",
            "env_name": profile["env_name"],
            "start_command": f"./start-gguf-embeddings.sh --{'bge' if profile_id == 'gguf_bge' else 'qwen'}",
            "backend_command": f"./start-backend.sh {profile['backend_flag']}",
            "managed": running,
        })
    return {"llama_server": str(LLAMA_SERVER), "llama_server_available": LLAMA_SERVER.exists(), "profiles": profiles}


def start_runtime(profile_id: str, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    options = options or {}
    if profile_id not in RUNTIME_PROFILES:
        raise ValueError("Unknown runtime profile")
    profile = RUNTIME_PROFILES[profile_id]
    if not LLAMA_SERVER.exists():
        raise ValueError(f"llama-server not found: {LLAMA_SERVER}")
    if not profile["model_path"].exists():
        raise ValueError(f"Model not found: {profile['model_path']}")
    existing = RUNTIME_PROCESSES.get(profile_id)
    if existing and existing.poll() is None:
        return {"started": False, "message": "Runtime already running", "runtime": runtime_status()}

    port = int(options.get("port") or profile["port"])
    threads = max(1, min(int(options.get("threads") or 4), 12))
    ctx_size = max(128, min(int(options.get("ctx_size") or 2048), 8192))
    cache_ram = max(64, min(int(options.get("cache_ram_mib") or 256), 2048))
    gpu_layers = str(options.get("gpu_layers") or "auto")

    RUNTIME_LOG_DIR.mkdir(exist_ok=True)
    log_path = RUNTIME_LOG_DIR / f"{profile_id}.log"
    log_file = log_path.open("ab")
    cmd = [
        str(LLAMA_SERVER),
        "--model", str(profile["model_path"]),
        "--embedding",
        "--pooling", profile["pooling"],
        "--host", "127.0.0.1",
        "--port", str(port),
        "-ngl", gpu_layers,
        "-t", str(threads),
        "--ctx-size", str(ctx_size),
        "-b", str(ctx_size),
        "-ub", str(ctx_size),
        "--cache-ram", str(cache_ram),
    ]
    proc = subprocess.Popen(cmd, stdout=log_file, stderr=log_file, preexec_fn=os.setsid)
    RUNTIME_PROCESSES[profile_id] = proc
    os.environ[profile["env_name"]] = f"http://127.0.0.1:{port}/embedding"
    if profile_id == os.getenv("KG_EMBEDDING_PROVIDER"):
        provider_router._PROVIDERS = None
    return {"started": True, "pid": proc.pid, "log_path": str(log_path), "runtime": runtime_status()}


def stop_runtime(profile_id: str) -> Dict[str, Any]:
    proc = RUNTIME_PROCESSES.get(profile_id)
    if not proc or proc.poll() is not None:
        return {"stopped": False, "message": "Runtime is not managed/running", "runtime": runtime_status()}
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=5)
    except Exception:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass
    return {"stopped": True, "runtime": runtime_status()}


def runtime_logs(profile_id: str, lines: int = 120) -> Dict[str, Any]:
    log_path = RUNTIME_LOG_DIR / f"{profile_id}.log"
    if not log_path.exists():
        return {"profile_id": profile_id, "logs": []}
    data = log_path.read_text(errors="replace").splitlines()
    return {"profile_id": profile_id, "logs": data[-max(1, min(lines, 500)) :]}
