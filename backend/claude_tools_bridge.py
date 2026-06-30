"""claude_tools_bridge — read + install Claude Code tools from ~/.claude/

M10b Phase 1 (2026-06-30) of lazy-coalescing-abelson.

Why this lives in kg-factory backend (5th bridge in the series):
- Browser apps cannot spawn stdio MCP children — HTTP-backend-as-proxy
  is the proven composition pattern (coding_expert / su / devhub /
  ngf_kernel + this one).
- canvas-os's M4 stub claude_{skill,agent,command,hook} node components
  light up against this bridge's data.

Features shipped (per plan §4 + user selection — must + good):
- A. Kernel-validated loading: validates frontmatter against KIND specs
- B. NLKE-indexed registry: install writes to NLKE domain="claude-tools"
- C. SCD2 versioning: prior-episode detection triggers superseded event
- D. Sister-KIND framing: same shape as ngf_export_bridge (M10e)
- F. Provenance-by-design: metadata captures kernel_spec_version,
     content_hash, source_path, owner_user
- (E. DevHub panel + H. voice flow are wired in extended-tools.ts handlers
  and the canvas-os frontend — not here)

Endpoints (wired in main.py):
- GET  /api/claude-tools/stats             — counts per kind
- GET  /api/claude-tools/{kind}            — list one kind's tools
- GET  /api/claude-tools/{kind}/{name}     — get one tool + validation
- POST /api/claude-tools/install           — validate + ingest to NLKE
- POST /api/claude-tools/validate          — dry-run validation only
"""
from __future__ import annotations

import hashlib
import os
import re
import time
from pathlib import Path
from typing import Any, Optional


CLAUDE_ROOT = Path(os.environ.get("CLAUDE_HOME", str(Path.home() / ".claude")))
CACHE_TTL_SEC = 60

# Required frontmatter slots per kernel KIND spec. We mirror these here for
# fast pre-validation; the canonical source is ~/ngf-kernel/kinds/KIND-*.ngf.md
# and `ngf_kernel_bridge.get_spec(<kind>)` returns them at runtime. The
# install handler calls ngf_kernel_bridge directly — this map is only the
# fallback when the kernel bridge is unavailable.
_KIND_BY_DIR: dict[str, str] = {
    "skills": "claude_skill",
    "agents": "claude_agent",
    "commands": "claude_command",
    "hooks": "claude_hook",
}

_FALLBACK_REQUIRED_SLOTS: dict[str, list[str]] = {
    "claude_skill": ["name", "description"],
    "claude_agent": ["name", "description", "tools"],
    "claude_command": ["name"],
    "claude_hook": ["event"],
}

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
    """Drop the cache. Called from /api/claude-tools/install + /reload."""
    _cache.clear()


# ── Filesystem discovery ─────────────────────────────────────────────────────


def _tool_dir(kind_dir: str) -> Path:
    return CLAUDE_ROOT / kind_dir


def _discover_files(kind_dir: str) -> list[Path]:
    """Return all .md files for a kind dir.

    Skills can be either:
      - ~/.claude/skills/<name>.md
      - ~/.claude/skills/<name>/SKILL.md
    Agents/commands are single .md files.
    Hooks are typically .py scripts referenced from settings.json — for M10b
    we surface .md/.ngf.md only; .py hooks are listed but not validated
    against a frontmatter contract (no frontmatter possible).
    """
    d = _tool_dir(kind_dir)
    if not d.exists():
        return []
    out: list[Path] = []
    if kind_dir == "skills":
        for entry in sorted(d.iterdir()):
            if entry.is_file() and entry.suffix in (".md",):
                out.append(entry)
            elif entry.is_dir():
                for fname in ("SKILL.md", "skill.md"):
                    candidate = entry / fname
                    if candidate.exists():
                        out.append(candidate)
                        break
    elif kind_dir == "hooks":
        # Surface .md if present; otherwise list .py for completeness
        for entry in sorted(d.iterdir()):
            if entry.is_file() and entry.suffix in (".md", ".py"):
                out.append(entry)
    else:
        for entry in sorted(d.iterdir()):
            if entry.is_file() and entry.suffix == ".md":
                out.append(entry)
    return out


# ── YAML frontmatter parser ──────────────────────────────────────────────────

_FRONT_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _split_frontmatter(content: str) -> tuple[str, str]:
    m = _FRONT_RE.match(content)
    if not m:
        return "", content
    return m.group(1), content[m.end():]


def _parse_simple_yaml(yaml_text: str) -> dict:
    """Minimal YAML parser — handles top-level scalars, block strings (`|`),
    inline lists `[a, b]`, and one-deep bullet lists.

    Sufficient for Claude Code tool frontmatter (name/description/tools/event).
    """
    out: dict = {}
    lines = yaml_text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if line.startswith(" ") or line.startswith("\t"):
            i += 1
            continue
        if ":" not in line:
            i += 1
            continue
        key, _, rest = line.partition(":")
        key = key.strip()
        rest = rest.strip()
        if rest == "|":
            block: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                block.append(lines[i][2:] if lines[i].startswith("  ") else "")
                i += 1
            out[key] = "\n".join(block).rstrip()
            continue
        if rest == "":
            items: list[str] = []
            i += 1
            while i < len(lines) and lines[i].startswith("  ") and lines[i].strip():
                child = lines[i][2:].strip()
                if child.startswith("- "):
                    items.append(child[2:].strip())
                i += 1
            out[key] = items
            continue
        # Inline list `[a, b, c]`
        if rest.startswith("[") and rest.endswith("]"):
            inner = rest[1:-1].strip()
            out[key] = [x.strip().strip('"').strip("'") for x in inner.split(",") if x.strip()]
        else:
            out[key] = rest.strip('"').strip("'")
        i += 1
    return out


# ── Kernel validation ────────────────────────────────────────────────────────


def _required_slots(tool_kind: str) -> tuple[list[str], Optional[str], dict]:
    """Resolve the required frontmatter slots for a tool_kind.

    Prefer the live kernel via ngf_kernel_bridge; fall back to baked-in map
    if the kernel is unavailable. Returns (required_slots, kind_spec_version,
    kernel_spec_dict).
    """
    try:
        import ngf_kernel_bridge  # type: ignore
        spec = ngf_kernel_bridge.get_spec(tool_kind)
        contract = spec.get("kind_contract", {})
        slots = contract.get("required_frontmatter_slots") or []
        if isinstance(slots, list) and slots:
            # ngf_kernel_bridge's simple YAML parser preserves inline
            # `# comments` on list items. Strip them here so slot names
            # round-trip through `if "name" in frontmatter` checks.
            normalized = [
                str(s).split("#", 1)[0].strip()
                for s in slots
            ]
            return (
                [s for s in normalized if s],
                spec.get("written") or "kernel",
                spec,
            )
        # Kernel returned empty slot list (M4-stub-style spec missing closing
        # ``` fence). Fall back to the baked-in map rather than soft-pass.
    except FileNotFoundError:
        pass
    except Exception:
        # Bridge unavailable — fall through to fallback
        pass
    return _FALLBACK_REQUIRED_SLOTS.get(tool_kind, []), "fallback", {}


def validate_frontmatter(tool_kind: str, frontmatter: dict) -> dict:
    """Check frontmatter against required slots from the kernel KIND spec.

    Returns {validation_passed, missing_slots, kind_spec_version,
    kernel_spec_used} — the install handler emits these as the payload of
    canvas_os.claude_tool_validated_against_kind.
    """
    required, version, spec = _required_slots(tool_kind)
    missing = [s for s in required if s not in frontmatter or frontmatter[s] in (None, "", [])]
    return {
        "validation_passed": not missing,
        "missing_slots": missing,
        "required_slots": required,
        "kind_spec_version": version,
        "kernel_spec_used": bool(spec),
    }


# ── Public API — reads ───────────────────────────────────────────────────────


def stats() -> dict:
    """Counts per kind. Cheap; for DevHub Claude Tools panel + persona tools."""

    def _read() -> dict:
        out: dict = {"root": str(CLAUDE_ROOT), "kinds": {}}
        for kind_dir, kind_name in _KIND_BY_DIR.items():
            files = _discover_files(kind_dir)
            out["kinds"][kind_name] = {"count": len(files), "dir": str(_tool_dir(kind_dir))}
        out["total"] = sum(v["count"] for v in out["kinds"].values())
        return out

    return _cache_get("stats") or _cache_set("stats", _read()) or _read()


def _stats_cached() -> dict:
    cached = _cache_get("stats")
    if cached is not None:
        return cached
    value = stats()
    _cache_set("stats", value)
    return value


def list_tools(kind_dir: str) -> dict:
    """List all tools for one kind. Returns {kind, count, tools: [{name, path,
    title, valid, ...}]}."""
    kind_name = _KIND_BY_DIR.get(kind_dir)
    if not kind_name:
        raise ValueError(f"unknown kind dir: {kind_dir!r}")

    def _read() -> dict:
        files = _discover_files(kind_dir)
        tools: list[dict] = []
        for path in files:
            entry = _summarize_one(kind_name, path)
            tools.append(entry)
        return {"kind": kind_name, "dir": str(_tool_dir(kind_dir)), "count": len(tools), "tools": tools}

    cached = _cache_get(f"list:{kind_dir}")
    if cached is not None:
        return cached
    value = _read()
    _cache_set(f"list:{kind_dir}", value)
    return value


def _tool_name_from_path(path: Path) -> str:
    if path.name in ("SKILL.md", "skill.md"):
        return path.parent.name
    return path.stem


def _summarize_one(kind_name: str, path: Path) -> dict:
    if path.suffix == ".py":
        # No frontmatter on .py hooks — surface but skip validation
        content = path.read_text(encoding="utf-8", errors="ignore")
        return {
            "name": _tool_name_from_path(path),
            "path": str(path),
            "format": "py",
            "size_bytes": len(content.encode("utf-8")),
            "validation_passed": None,
            "missing_slots": [],
            "kind_spec_version": None,
            "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest()[:16],
        }
    content = path.read_text(encoding="utf-8")
    yaml_text, _ = _split_frontmatter(content)
    fm = _parse_simple_yaml(yaml_text)
    val = validate_frontmatter(kind_name, fm)
    return {
        "name": fm.get("name") or _tool_name_from_path(path),
        "path": str(path),
        "format": "md",
        "size_bytes": len(content.encode("utf-8")),
        "title": (fm.get("description") or "")[:120],
        "validation_passed": val["validation_passed"],
        "missing_slots": val["missing_slots"],
        "kind_spec_version": val["kind_spec_version"],
        "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest()[:16],
    }


def get_tool(kind_dir: str, name: str) -> dict:
    """Get one tool's raw content + frontmatter + validation result."""
    kind_name = _KIND_BY_DIR.get(kind_dir)
    if not kind_name:
        raise ValueError(f"unknown kind dir: {kind_dir!r}")
    candidates = [p for p in _discover_files(kind_dir) if _tool_name_from_path(p) == name]
    if not candidates:
        raise FileNotFoundError(f"{kind_name} not found: {name}")
    path = candidates[0]
    content = path.read_text(encoding="utf-8", errors="ignore")
    yaml_text, body = _split_frontmatter(content)
    fm = _parse_simple_yaml(yaml_text)
    val = validate_frontmatter(kind_name, fm)
    return {
        "kind": kind_name,
        "name": name,
        "path": str(path),
        "frontmatter": fm,
        "body": body,
        "size_bytes": len(content.encode("utf-8")),
        "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest()[:16],
        "validation": val,
    }


# ── Public API — install (writes to NLKE) ────────────────────────────────────


SESSION_ID = "claude-tools-install"
DOMAIN = "claude-tools"
SOURCE_TAG = "claude_tools_install"


def _find_prior_episode(tool_name: str, kind_name: str) -> Optional[dict]:
    """Look up the most recent claude-tools episode for this tool_name.

    NLKE's recall returns mixed sources; we filter client-side by source +
    metadata.tool_name (matches Cycle 4's ngf-kernel-kinds pattern).
    """
    try:
        import nlke_bridge  # type: ignore
        hits = nlke_bridge.recall(query=f"{kind_name} {tool_name}", k=30, include_episodes=True)
    except Exception:
        return None
    for h in hits:
        if h.get("source") != SOURCE_TAG:
            continue
        meta = h.get("metadata") or {}
        if meta.get("tool_name") == tool_name and meta.get("kind") == kind_name:
            return h
    return None


def install_tool(kind_dir: str, name: str, *, strict: bool = True) -> dict:
    """Validate + ingest a tool into NLKE. Returns the full install record.

    strict=True (default) refuses to ingest if validation fails.
    """
    tool = get_tool(kind_dir, name)  # raises FileNotFoundError if missing
    val = tool["validation"]
    if strict and not val["validation_passed"]:
        return {
            "ok": False,
            "reason": "kind_validation_failed",
            "validation": val,
            "tool_name": tool["name"],
            "kind": tool["kind"],
        }

    prior = _find_prior_episode(tool["name"], tool["kind"])
    superseded = False
    prior_episode_id: Optional[str] = None
    if prior is not None and (prior.get("metadata") or {}).get("content_hash") != tool["content_hash"]:
        superseded = True
        prior_episode_id = prior.get("id")

    metadata = {
        "domain": DOMAIN,
        "kind": tool["kind"],
        "tool_name": tool["name"],
        "source_path": tool["path"],
        "content_hash": tool["content_hash"],
        "kind_spec_version": val["kind_spec_version"],
        "validation_passed": val["validation_passed"],
        "supersedes_episode_id": prior_episode_id,
        "owner_user": os.environ.get("USER") or os.environ.get("LOGNAME") or "",
    }
    try:
        import nlke_bridge  # type: ignore
        episode_id = nlke_bridge.store_episode(
            content=Path(tool["path"]).read_text(encoding="utf-8", errors="ignore"),
            session_id=SESSION_ID,
            source=SOURCE_TAG,
            speaker="architect",
            metadata=metadata,
        )
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": f"nlke_store_failed: {e}", "validation": val}

    return {
        "ok": True,
        "tool_name": tool["name"],
        "kind": tool["kind"],
        "episode_id": episode_id,
        "superseded": superseded,
        "prior_episode_id": prior_episode_id,
        "validation": val,
        "content_hash": tool["content_hash"],
    }


def validate_only(kind_dir: str, name: str) -> dict:
    """Dry-run — load + validate without installing."""
    tool = get_tool(kind_dir, name)
    return {
        "kind": tool["kind"],
        "name": tool["name"],
        "path": tool["path"],
        "validation": tool["validation"],
        "content_hash": tool["content_hash"],
    }
