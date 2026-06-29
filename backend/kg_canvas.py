"""kg_canvas REST router for the unified canvas prototype.

The 8th-namespace HTTP surface the canvas mode in `modules/agentic-studio/`
talks to. Loads ngf-kernel KIND specs at startup (cached for the process
lifetime), exposes the kernel graph, individual KIND specs, and a thin
proxy to Declarum's :8001 substrate. NLKE retrieval lives in `nlke_bridge`
to keep this module focused on canvas concerns.

Mount:
    from backend.kg_canvas import router as kg_canvas_router
    app.include_router(kg_canvas_router, prefix="/api/kg", tags=["kg-canvas"])

Endpoints (mounted under /api/kg):
    GET  /kinds              -> {nodes, edges, meta}      — kernel graph
    GET  /kinds/{name}       -> KindSpec dict             — single KIND
    GET  /kinds/{name}/raw   -> {path, content}           — raw .ngf.md
    GET  /presets            -> [{id, title, ...}]        — Step 5 stub
    GET  /healthz            -> {ok, kinds_loaded}        — module-level health
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

# kg-factory runs uvicorn from inside backend/ (start-backend.sh `cd "$BACKEND_DIR"`),
# so sibling modules import bare — no `backend.` prefix.
from ngf_kind_loader import (
    DEFAULT_KINDS_DIR,
    KindSpec,
    kinds_to_graph,
    load_kinds,
)


# Process-level cache. The kernel doesn't change between startups in a
# prototype demo; reloading on every request would just add latency.
# A future cycle can add file-mtime invalidation if needed.
_KIND_CACHE: dict[str, KindSpec] | None = None


def _kinds() -> dict[str, KindSpec]:
    global _KIND_CACHE
    if _KIND_CACHE is None:
        _KIND_CACHE = {k.name: k for k in load_kinds()}
    return _KIND_CACHE


router = APIRouter()


@router.get("/healthz")
def health() -> dict[str, Any]:
    """Module-level health — confirms the kernel directory is reachable."""
    k = _kinds()
    return {
        "ok": True,
        "module": "kg_canvas",
        "kinds_dir": str(DEFAULT_KINDS_DIR),
        "kinds_loaded": len(k),
        "parse_errors": [
            {"name": name, "error": spec.parse_error}
            for name, spec in k.items()
            if not spec.parse_ok
        ],
    }


@router.get("/kinds")
def kinds_graph() -> dict[str, Any]:
    """Return the kernel graph (nodes + edges) for the canvas to render."""
    specs = list(_kinds().values())
    graph = kinds_to_graph(specs)
    return {
        **graph,
        "meta": {
            "count": len(specs),
            "kinds_dir": str(DEFAULT_KINDS_DIR),
        },
    }


@router.post("/kinds/reload")
def reload_kinds() -> dict[str, Any]:
    """Invalidate the process-level KIND cache and rescan the kernel dir.

    Added 2026-06-29 after dropping a new KIND spec
    (`~/ngf-kernel/kinds/KIND-llm_provider.ngf.md`) and needing to refresh
    without bouncing the whole FastAPI process. The cache is module-level
    (see `_KIND_CACHE` above) — setting it to None forces `_kinds()` to
    rescan on next call. Returns the new count + any parse errors so the
    caller can confirm the rescan picked up what they expected.
    """
    global _KIND_CACHE
    before = len(_KIND_CACHE) if _KIND_CACHE is not None else 0
    _KIND_CACHE = None
    k = _kinds()
    return {
        "ok": True,
        "kinds_before": before,
        "kinds_after": len(k),
        "parse_errors": [
            {"name": name, "error": spec.parse_error}
            for name, spec in k.items()
            if not spec.parse_ok
        ],
    }


@router.get("/kinds/{name}")
def kind_detail(name: str) -> dict[str, Any]:
    """Return the parsed KindSpec for one KIND by name (e.g. 'fact')."""
    k = _kinds().get(name)
    if k is None:
        raise HTTPException(status_code=404, detail=f"unknown kind: {name}")
    return k.to_dict()


@router.get("/kinds/{name}/raw")
def kind_raw(name: str) -> dict[str, Any]:
    """Return the raw .ngf.md text — used by the Monaco editor (Step 6)."""
    k = _kinds().get(name)
    if k is None:
        raise HTTPException(status_code=404, detail=f"unknown kind: {name}")
    p = Path(k.file_path)
    if not p.is_file():
        raise HTTPException(status_code=410, detail=f"file gone: {k.file_path}")
    return {
        "name": name,
        "path": str(p),
        "content": p.read_text(encoding="utf-8"),
    }


@router.get("/presets")
def presets_stub() -> list[dict[str, Any]]:
    """Step 5 will populate this with the 8 atlas-gemini presets ported to KIND names.

    Empty list until Step 5 lands; keeps the contract stable so frontend
    code can wire to it now without a 404.
    """
    return []
