"""
Backend helper for the agentic-studio frontend (Stage 5).

Thin wrapper over the existing modules/agentic-studio/nof_parser.py — the
parser stays untouched; this file owns discovery + path mapping + the API
shape that /api/agentic/workflows + /api/agentic/workflows/{id}/graph
return.

Workflow discovery:
    Defaults to ~/gemini-sdk/agents/level2/ (where the 10+ shipped
    .nof.md files live). Override via KG_NOF_WORKFLOWS_DIR env var.
    Stage 5 is read-only; no write-back here.

Workflow id derivation:
    sha1(absolute_path)[:12]. Stable across sessions, path-safe, doesn't
    collide across discovery dirs.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
from dataclasses import is_dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

# ── nof_parser import ───────────────────────────────────────────────────────
# The parser lives at modules/agentic-studio/nof_parser.py (kept there as the
# source of truth; not duplicated into backend/). Load it explicitly so the
# import is independent of however the backend sys.path is configured.

_REPO_ROOT = Path(__file__).resolve().parent.parent
_NOF_PARSER_PATH = _REPO_ROOT / "modules" / "agentic-studio" / "nof_parser.py"


def _load_nof_parser():
    """Load modules/agentic-studio/nof_parser.py as a module without polluting
    sys.path. Memoized via sys.modules so subsequent calls reuse the same
    module object."""
    if "kg_factory_nof_parser" in sys.modules:
        return sys.modules["kg_factory_nof_parser"]
    if not _NOF_PARSER_PATH.exists():
        raise RuntimeError(
            f"nof_parser.py not found at {_NOF_PARSER_PATH}; "
            "agentic-studio backend cannot operate without it."
        )
    spec = importlib.util.spec_from_file_location(
        "kg_factory_nof_parser", _NOF_PARSER_PATH
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not build module spec for {_NOF_PARSER_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["kg_factory_nof_parser"] = module
    spec.loader.exec_module(module)
    return module


# ── discovery + projection ──────────────────────────────────────────────────


def workflows_root() -> Path:
    """Where to discover .nof.md files. Defaults to ~/gemini-sdk/agents/level2."""
    override = os.environ.get("KG_NOF_WORKFLOWS_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return Path("~/gemini-sdk/agents/level2").expanduser().resolve()


def _workflow_id(path: Path) -> str:
    """Stable, path-safe id derived from the file's absolute path."""
    return hashlib.sha1(str(path.resolve()).encode("utf-8")).hexdigest()[:12]


def _path_for_id(workflow_id: str) -> Optional[Path]:
    """Reverse the id → path lookup by re-walking the discovery root.

    Stage 5 is read-only; the workflow set is small (tens of files), so a
    full re-walk per request is acceptable. Future stages can cache.
    """
    root = workflows_root()
    if not root.exists():
        return None
    for candidate in sorted(root.rglob("*.nof.md")):
        if _workflow_id(candidate) == workflow_id:
            return candidate
    return None


def discover_workflows() -> Dict[str, Any]:
    """List all .nof.md files under the discovery root.

    Returns {workflows: [{id, name, path, parse_status, node_count?, edge_count?, error?}, ...]}.
    parse_status is one of: 'valid' / 'parse_error'. node_count and
    edge_count are populated only on valid parses.
    """
    root = workflows_root()
    if not root.exists():
        return {
            "workflows": [],
            "root": str(root),
            "message": (
                f"Workflows root {root} does not exist. "
                "Set KG_NOF_WORKFLOWS_DIR to override, or create the directory."
            ),
        }

    parser_module = _load_nof_parser()
    parser = parser_module.NOFParser()
    items: List[Dict[str, Any]] = []

    for path in sorted(root.rglob("*.nof.md")):
        item: Dict[str, Any] = {
            "id": _workflow_id(path),
            "name": path.stem.replace(".nof", ""),
            "path": str(path),
        }
        try:
            wf = parser.parse_file(str(path))
            item["parse_status"] = "valid"
            item["node_count"] = len(wf.nodes)
            item["edge_count"] = len(wf.edges)
            if wf.name:
                # Prefer the in-file name when present.
                item["name"] = wf.name
        except Exception as exc:
            item["parse_status"] = "parse_error"
            item["error"] = str(exc)[:500]
        items.append(item)

    return {"workflows": items, "root": str(root)}


def _workflow_to_payload(wf: Any) -> Dict[str, Any]:
    """Convert a Workflow dataclass instance to the JSON payload shape the
    frontend consumes. Workflow already has to_dict(); this is a thin
    indirection in case we need to massage the shape later."""
    if hasattr(wf, "to_dict"):
        return wf.to_dict()
    if is_dataclass(wf):
        from dataclasses import asdict
        return asdict(wf)
    raise TypeError(f"Cannot serialize workflow of type {type(wf)!r}")


def workflow_graph(workflow_id: str) -> Dict[str, Any]:
    """Parse the .nof.md for workflow_id and return Workflow.to_dict() shape.

    Raises FileNotFoundError if the id doesn't resolve to a file.
    Raises ValueError on parse failure.
    """
    path = _path_for_id(workflow_id)
    if path is None:
        raise FileNotFoundError(f"Workflow id {workflow_id!r} not found under {workflows_root()}")

    parser_module = _load_nof_parser()
    parser = parser_module.NOFParser()
    try:
        wf = parser.parse_file(str(path))
    except Exception as exc:
        raise ValueError(f"Failed to parse {path}: {exc}") from exc

    payload = _workflow_to_payload(wf)
    # Augment with discovery metadata so the frontend can show provenance.
    payload["_meta"] = {
        "workflow_id": workflow_id,
        "source_path": str(path),
        "root": str(workflows_root()),
    }
    return payload
