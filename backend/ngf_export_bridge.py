"""ngf_export_bridge — export canvas → .ngf.md + import .ngf.md → canvas.

M10e Phase 1 (2026-07-01) of lazy-coalescing-abelson.

Sister to claude_tools_bridge (M10b): same shape, opposite direction.
- M10b: external `.md` → kernel-validated → NLKE
- M10e: canvas state → `.ngf.md` on disk + NLKE provenance; reverse on import

Why split frontend codec / backend storage:
- canvas-os/src/lib/ngf/codec.ts is the canonical encoder/decoder.
  We do NOT re-implement it on the backend (no React Flow types here).
- The bridge handles disk + NLKE + kernel-validation only — the frontend
  passes pre-encoded `.ngf.md` text for export, and reads raw text on import
  then decodes via codec.ts.

STRICT validation (per plan §4 + user decision):
- Import validates frontmatter against KIND-graph required slots from
  the ngf-kernel; refuses unless `?force=true`. When force=true, fires
  `canvas_os.ngf_import_force_used` so SAG counts overrides.

Endpoints (wired in main.py):
- GET  /api/ngf-export/stats               — counts + dir
- GET  /api/ngf-export/list                — list recent exports
- GET  /api/ngf-export/{filename}          — read raw .ngf.md + optional sidecar
- POST /api/ngf-export/canvas              — write .ngf.md + sidecar + ingest NLKE
- POST /api/ngf-export/import              — read + kernel-validate; returns body+sidecar
- POST /api/ngf-export/recall              — semantic recall over exports
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


EXPORT_ROOT = Path(os.environ.get(
    "NGF_EXPORT_ROOT",
    str(Path.home() / "kg-factory" / "canvas-os" / "exports"),
))
CACHE_TTL_SEC = 60

# Fallback required slots for KIND-graph (per ~/ngf-kernel/kinds/KIND-graph.ngf.md).
# Sister behavior to claude_tools_bridge — prefer the kernel via
# ngf_kernel_bridge.get_spec('graph'); fall back here only if kernel empty.
_FALLBACK_GRAPH_SLOTS = ["format", "kind", "nodes", "edges"]

# ── In-memory cache ──────────────────────────────────────────────────────────

_cache: dict[str, tuple[float, Any]] = {}


def _cache_get(key: str) -> Any:
    entry = _cache.get(key)
    if not entry:
        return None
    ts, value = entry
    if time.time() - ts > CACHE_TTL_SEC:
        del _cache[key]
        return None
    return value


def _cache_set(key: str, value: Any) -> None:
    _cache[key] = (time.time(), value)


def invalidate_cache() -> None:
    _cache.clear()


# ── Filesystem ───────────────────────────────────────────────────────────────


def _ensure_export_dir() -> Path:
    EXPORT_ROOT.mkdir(parents=True, exist_ok=True)
    return EXPORT_ROOT


_SAFE_NAME = re.compile(r"[^a-zA-Z0-9._-]+")


def _slugify(title: str) -> str:
    base = _SAFE_NAME.sub("-", title.strip().lower()).strip("-") or "canvas"
    return base[:80]


def _resolve_export_path(filename: str) -> Path:
    """Guard against path traversal; return path inside EXPORT_ROOT."""
    safe = _SAFE_NAME.sub("-", filename)
    if not safe.endswith(".ngf.md"):
        safe = safe + ".ngf.md"
    return _ensure_export_dir() / safe


# ── YAML frontmatter (mirror codec.ts shape) ─────────────────────────────────

_FRONT_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _split_frontmatter(content: str) -> tuple[str, str]:
    m = _FRONT_RE.match(content)
    if not m:
        return "", content
    return m.group(1), content[m.end():]


def _parse_top_level_keys(yaml_text: str) -> dict:
    """Extract top-level YAML keys (just for required-slot existence check).

    We don't need to parse nested structures — codec.ts on the frontend
    handles the canonical decode. Here we only validate that required
    top-level slots exist.
    """
    out: dict = {}
    for line in yaml_text.split("\n"):
        if not line or line.startswith(" ") or line.startswith("\t") or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, _, rest = line.partition(":")
        key = key.strip()
        out[key] = rest.strip() or None  # presence-only check
    return out


# ── Kernel validation ────────────────────────────────────────────────────────


def _kind_graph_required_slots() -> tuple[list[str], Optional[str]]:
    try:
        import ngf_kernel_bridge  # type: ignore
        spec = ngf_kernel_bridge.get_spec("graph")
        contract = spec.get("kind_contract", {})
        slots = contract.get("required_frontmatter_slots") or []
        if isinstance(slots, list) and slots:
            normalized = [str(s).split("#", 1)[0].strip() for s in slots]
            return [s for s in normalized if s], spec.get("written") or "kernel"
    except Exception:
        pass
    return _FALLBACK_GRAPH_SLOTS, "fallback"


def validate_ngf_frontmatter(yaml_text: str) -> dict:
    """Validate top-level required slots from KIND-graph."""
    fm = _parse_top_level_keys(yaml_text)
    required, version = _kind_graph_required_slots()
    missing = [s for s in required if s not in fm]
    return {
        "validation_passed": not missing,
        "missing_slots": missing,
        "required_slots": required,
        "kind_spec_version": version,
        "has_format": "format" in fm,
        "has_kind": "kind" in fm,
    }


# ── Public API — list/read ──────────────────────────────────────────────────


def stats() -> dict:
    d = _ensure_export_dir()
    files = sorted(d.glob("*.ngf.md"))
    return {
        "root": str(d),
        "count": len(files),
        "total_bytes": sum(f.stat().st_size for f in files),
    }


def list_exports(limit: int = 50) -> dict:
    def _read() -> dict:
        d = _ensure_export_dir()
        files = sorted(d.glob("*.ngf.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        out: list[dict] = []
        for f in files[:limit]:
            content = f.read_text(encoding="utf-8", errors="ignore")
            yaml_text, _ = _split_frontmatter(content)
            top = _parse_top_level_keys(yaml_text)
            sidecar = f.with_suffix("").with_suffix(".ngf-ui-state.json")
            out.append({
                "filename": f.name,
                "title": top.get("title") or "",
                "written": top.get("written") or "",
                "size_bytes": f.stat().st_size,
                "mtime_iso": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(),
                "has_sidecar": sidecar.exists(),
                "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest()[:16],
            })
        return {"root": str(d), "count": len(out), "exports": out}

    cached = _cache_get(f"list:{limit}")
    if cached is not None:
        return cached
    value = _read()
    _cache_set(f"list:{limit}", value)
    return value


def read_export(filename: str) -> dict:
    """Read one export's raw .ngf.md + sidecar if present."""
    path = _resolve_export_path(filename)
    if not path.exists():
        raise FileNotFoundError(f"export not found: {path}")
    body = path.read_text(encoding="utf-8")
    sidecar_path = path.with_suffix("").with_suffix(".ngf-ui-state.json")
    sidecar: Optional[dict] = None
    if sidecar_path.exists():
        try:
            sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            sidecar = None
    yaml_text, _ = _split_frontmatter(body)
    validation = validate_ngf_frontmatter(yaml_text)
    return {
        "filename": path.name,
        "path": str(path),
        "content": body,
        "sidecar": sidecar,
        "validation": validation,
        "content_hash": hashlib.sha256(body.encode("utf-8")).hexdigest()[:16],
    }


# ── Public API — write (export) ─────────────────────────────────────────────


SESSION_ID = "ngf-export"
SOURCE_TAG = "canvas_exports"
DOMAIN = "canvas-exports"


def write_export(
    *,
    title: str,
    ngf_content: str,
    sidecar: Optional[dict] = None,
    nodes_count: int = 0,
    edges_count: int = 0,
) -> dict:
    """Write pre-encoded .ngf.md text + sidecar JSON; ingest provenance."""
    slug = _slugify(title)
    ts = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
    filename = f"{slug}-{ts}.ngf.md"
    path = _resolve_export_path(filename)
    path.write_text(ngf_content, encoding="utf-8")

    sidecar_path = path.with_suffix("").with_suffix(".ngf-ui-state.json")
    sidecar_emitted = False
    if sidecar is not None:
        sidecar_path.write_text(json.dumps(sidecar, indent=2), encoding="utf-8")
        sidecar_emitted = True

    content_hash = hashlib.sha256(ngf_content.encode("utf-8")).hexdigest()[:16]
    metadata = {
        "domain": DOMAIN,
        "kind": "canvas_export",
        "title": title,
        "filename": path.name,
        "source_path": str(path),
        "content_hash": content_hash,
        "nodes_count": nodes_count,
        "edges_count": edges_count,
        "sidecar_emitted": sidecar_emitted,
        "owner_user": os.environ.get("USER") or os.environ.get("LOGNAME") or "",
    }
    episode_id: Optional[str] = None
    try:
        import nlke_bridge  # type: ignore
        episode_id = nlke_bridge.store_episode(
            content=ngf_content,
            session_id=SESSION_ID,
            source=SOURCE_TAG,
            speaker="architect",
            metadata=metadata,
        )
    except Exception:
        episode_id = None  # NLKE unavailable — export still on disk

    invalidate_cache()
    return {
        "ok": True,
        "filename": path.name,
        "path": str(path),
        "sidecar_path": str(sidecar_path) if sidecar_emitted else None,
        "sidecar_emitted": sidecar_emitted,
        "content_hash": content_hash,
        "nodes_count": nodes_count,
        "edges_count": edges_count,
        "provenance_episode_id": episode_id,
    }


# ── Public API — import (strict KIND-graph validation) ──────────────────────


def import_ngf(*, path: str, force: bool = False) -> dict:
    """Read a .ngf.md path; validate against KIND-graph; return body+sidecar.

    When force=False (default) and validation fails, returns ok=False
    without surfacing content. Caller may retry with force=True (which
    fires the SAG `ngf_import_force_used` event in the handler).
    """
    p = Path(path).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"file not found: {p}")
    content = p.read_text(encoding="utf-8")
    yaml_text, _ = _split_frontmatter(content)
    validation = validate_ngf_frontmatter(yaml_text)

    sidecar_path = p.with_suffix("").with_suffix(".ngf-ui-state.json")
    sidecar: Optional[dict] = None
    if sidecar_path.exists():
        try:
            sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            sidecar = None

    if not validation["validation_passed"] and not force:
        return {
            "ok": False,
            "reason": "kind_graph_validation_failed",
            "validation": validation,
            "path": str(p),
        }

    return {
        "ok": True,
        "path": str(p),
        "content": content,
        "sidecar": sidecar,
        "sidecar_loaded": sidecar is not None,
        "validation": validation,
        "force_used": bool(force and not validation["validation_passed"]),
        "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest()[:16],
    }
