"""ngf_kernel_bridge — read-only access to ~/ngf-kernel/kinds/*.ngf.md.

Cycle 4 Phase 4.2 (2026-06-30) of lazy-coalescing-abelson.

Why this lives in kg-factory backend (not a stdio MCP child):
- canvas-os runs in a browser (Vite). It cannot spawn stdio MCP children.
- HTTP-backend-as-proxy is the canonical composition pattern (proven 3x:
  coding_expert_bridge, su_bridge, devhub_bridge).
- This module reads `.ngf.md` files at runtime + parses YAML frontmatter
  so the kernel KIND library is queryable from canvas-os without
  bundling the 40 spec files into the frontend.

Substrate-honest decisions (mirroring su_bridge.py Cycle 2):
- READ + PARSE at runtime; don't hard-code KIND names. If a new
  KIND-*.ngf.md lands in ngf-kernel/kinds/, the bridge picks it up
  after a 60s cache refresh. No staleness possible.
- READ-ONLY. The bridge surfaces specs; ngf-kernel/kinds/ remains the
  source of truth for editing (KIND specs are authored manually or via
  future write-tooling, not via this bridge).
- Lightweight in-memory cache (60s TTL) — KIND files don't change often
  during a canvas-os session.

3 endpoints (wired in main.py):
- GET /api/ngf-kernel/kinds              — list all KINDs with metadata
- GET /api/ngf-kernel/kinds/{name}       — raw .ngf.md content of one KIND
- GET /api/ngf-kernel/kinds/{name}/spec  — parsed frontmatter + slot extraction
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Optional

NGF_KERNEL_ROOT = os.environ.get(
    "NGF_KERNEL_ROOT",
    str(Path.home() / "ngf-kernel"),
)
KIND_DIR = "kinds"
CACHE_TTL_SEC = 60

# ── In-memory cache ──────────────────────────────────────────────────────────

_cache: dict[str, tuple[float, object]] = {}


def _cache_get(key: str):
    entry = _cache.get(key)
    if not entry:
        return None
    ts, value = entry
    if time.time() - ts > CACHE_TTL_SEC:
        del _cache[key]
        return None
    return value


def _cache_set(key: str, value):
    _cache[key] = (time.time(), value)


def _read_cached(key: str, loader):
    cached = _cache_get(key)
    if cached is not None:
        return cached
    value = loader()
    _cache_set(key, value)
    return value


# ── File access ──────────────────────────────────────────────────────────────


def _kinds_dir() -> Path:
    return Path(NGF_KERNEL_ROOT) / KIND_DIR


def _read_kind_file(name: str) -> str:
    """Read KIND-<name>.ngf.md. Raises FileNotFoundError if missing.

    Accepts both `voice_command` and `KIND-voice_command` as input; normalizes.
    """
    bare = name[5:] if name.startswith("KIND-") else name
    path = _kinds_dir() / f"KIND-{bare}.ngf.md"
    if not path.exists():
        raise FileNotFoundError(f"KIND spec not found: {path}")
    return path.read_text(encoding="utf-8")


# ── YAML frontmatter parser (zero-dep) ───────────────────────────────────────


_FRONT_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _split_frontmatter(content: str) -> tuple[str, str]:
    """Returns (frontmatter_yaml, body). Empty frontmatter if no `---` block."""
    m = _FRONT_RE.match(content)
    if not m:
        return "", content
    return m.group(1), content[m.end():]


def _parse_simple_yaml(yaml_text: str) -> dict:
    """Minimal YAML parser sufficient for KIND-spec frontmatter.

    Handles:
    - top-level key: value pairs
    - block scalars (`key: |`) by joining following indented lines
    - lists with `- ` items at indent 2 (one level deep)
    - nested maps at indent 2 (one level deep)

    Does NOT handle: anchors, flow style, deeply-nested structures.
    For richer parsing later: swap to `yaml.safe_load` (stdlib `yaml`
    may not be available in Termux without `pip install pyyaml`).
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
        # Top-level only (indent 0)
        if line.startswith(" "):
            i += 1
            continue
        if ":" not in line:
            i += 1
            continue
        key, _, rest = line.partition(":")
        key = key.strip()
        rest = rest.strip()
        # Block scalar `key: |`
        if rest == "|":
            block_lines = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or lines[i].strip() == ""):
                if lines[i].strip() == "":
                    block_lines.append("")
                else:
                    block_lines.append(lines[i][2:])
                i += 1
            out[key] = "\n".join(block_lines).rstrip()
            continue
        # Empty rest → look ahead for list or nested map
        if rest == "":
            children: list = []
            nested: dict = {}
            mode: Optional[str] = None  # 'list' | 'map'
            i += 1
            while i < len(lines) and lines[i].startswith("  ") and lines[i].strip():
                child = lines[i][2:]
                if child.startswith("- "):
                    if mode is None:
                        mode = "list"
                    if mode == "list":
                        children.append(child[2:].strip())
                else:
                    if mode is None:
                        mode = "map"
                    if mode == "map" and ":" in child:
                        ck, _, cv = child.partition(":")
                        nested[ck.strip()] = cv.strip()
                i += 1
            out[key] = children if mode == "list" else nested if mode == "map" else ""
            continue
        # Inline scalar
        out[key] = rest.strip().strip('"').strip("'")
        i += 1
    return out


# ── Spec extraction ──────────────────────────────────────────────────────────

_SLOT_BLOCK_RE = re.compile(
    r"```yaml\s*\n(.*?)```",
    re.DOTALL,
)


def _extract_slot_contracts(body: str) -> list[dict]:
    """Find ```yaml ... slot: <name> ...``` blocks; return parsed dicts.

    The KIND-graph + KIND-substrate_query + Cycle 4 specs all use this
    convention: each slot definition is a fenced YAML block inside the
    body. We return one dict per slot.
    """
    out: list[dict] = []
    for m in _SLOT_BLOCK_RE.finditer(body):
        block = m.group(1)
        parsed = _parse_simple_yaml(block)
        if parsed.get("slot"):
            out.append(parsed)
    return out


def _kind_name_from_filename(filename: str) -> Optional[str]:
    m = re.match(r"^KIND-(.+)\.ngf\.md$", filename)
    return m.group(1) if m else None


# ── Public API ───────────────────────────────────────────────────────────────


def list_kinds() -> dict:
    """GET /api/ngf-kernel/kinds — list all KINDs with brief metadata."""

    def _read():
        d = _kinds_dir()
        if not d.exists():
            return []
        result: list[dict] = []
        for path in sorted(d.glob("KIND-*.ngf.md")):
            kind_name = _kind_name_from_filename(path.name)
            if not kind_name:
                continue
            content = path.read_text(encoding="utf-8")
            yaml_text, body = _split_frontmatter(content)
            front = _parse_simple_yaml(yaml_text)
            slots = _extract_slot_contracts(body)
            kind_contract = next(
                (s for s in slots if s.get("kind_name") == kind_name),
                None,
            )
            result.append({
                "kind_name": kind_name,
                "title": front.get("title", ""),
                "status": kind_contract.get("status", "") if kind_contract else "",
                "slot_count": len(slots),
                "written": front.get("written", ""),
                "file": path.name,
            })
        return result

    items = _read_cached("list_kinds", _read)
    return {"source": str(_kinds_dir()), "count": len(items), "kinds": items}


def get_kind(name: str) -> dict:
    """GET /api/ngf-kernel/kinds/{name} — raw .ngf.md content + minimal metadata."""
    content = _read_kind_file(name)
    yaml_text, body = _split_frontmatter(content)
    return {
        "kind_name": name[5:] if name.startswith("KIND-") else name,
        "raw": content,
        "frontmatter_yaml": yaml_text,
        "body": body,
        "size_bytes": len(content),
    }


def get_spec(name: str) -> dict:
    """GET /api/ngf-kernel/kinds/{name}/spec — parsed frontmatter + slot extraction."""
    content = _read_kind_file(name)
    yaml_text, body = _split_frontmatter(content)
    front = _parse_simple_yaml(yaml_text)
    slots = _extract_slot_contracts(body)
    bare = name[5:] if name.startswith("KIND-") else name
    kind_contract = next(
        (s for s in slots if s.get("kind_name") == bare),
        None,
    )
    return {
        "kind_name": bare,
        "title": front.get("title", ""),
        "written": front.get("written", ""),
        "intent_user": front.get("intent_user", ""),
        "intent_ai": front.get("intent_ai", ""),
        "edges": front.get("edges", {}),
        "slot_count": len(slots),
        "kind_contract": kind_contract or {},
        "all_slots": [s.get("slot", "") for s in slots],
    }


def stats() -> dict:
    """Diagnostic — KIND library scale."""
    d = _kinds_dir()
    files = list(d.glob("KIND-*.ngf.md")) if d.exists() else []
    return {
        "root": str(NGF_KERNEL_ROOT),
        "kinds_dir": str(d),
        "kind_count": len(files),
        "kinds_dir_exists": d.exists(),
    }
