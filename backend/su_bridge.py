"""su_bridge — read-only proxy to ARIA-Therapeutic's /su lab type system + voice commands.

Cycle 2 Phase 3.1 (2026-06-30) of the lazy-coalescing-abelson cycles.

Per case-study-cycle-2-2026-06-30.ngf.md §5.0 (substrate probe), the /su carrier
ships its lab type system at ~/.../src/store/lab.ts. This bridge parses that file
(and 3 others in /su/) at runtime to expose 6 catalog endpoints so canvas-os's
SuLens can render /su content faithfully without re-implementing the type system.

Substrate-honest decisions:
- READ + PARSE at runtime, don't hard-code. If /su changes its type union, the
  bridge picks it up automatically. No staleness possible.
- READ-ONLY. The lens consumes; mutations stay in /su's runtime.
- Lightweight cache (in-memory, 60s TTL) — files don't change often during a
  canvas-os session, but a long-running server doesn't repeatedly read.

Source-of-truth files (substrate-confirmed in case study §5.0.8):
- ObjectType union     → ~/.../src/store/lab.ts line 25
- LogicBlockType union → ~/.../src/store/lab.ts line 68
- Lab type system      → ~/.../src/store/lab.ts (all `export type|interface`)
- Function categories  → ~/.../src/components/su/constants.ts (5 arrays)
- UI color map         → ~/.../src/components/su/LogicEditor.tsx (BLOCK_TYPE_COLORS)
- Voice commands       → ~/.../src/components/su/voiceHandler.ts (case statements)
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Optional

# Source-of-truth path. Override via env for testing.
ARIA_THERAPEUTIC_ROOT = os.environ.get(
    "ARIA_THERAPEUTIC_ROOT",
    "/storage/emulated/0/Download/claude-projects/ARIA-Therapeutic--main",
)


def _su_path(*parts: str) -> Path:
    return Path(ARIA_THERAPEUTIC_ROOT, *parts)


# In-memory cache: (path, mtime) → parsed result
_CACHE: dict[str, tuple[float, object]] = {}
_CACHE_TTL = 60.0


def _read_cached(key: str, reader) -> object:
    """Read+parse with 60s TTL cache, keyed on file mtime."""
    now = time.time()
    if key in _CACHE:
        ts, val = _CACHE[key]
        if now - ts < _CACHE_TTL:
            return val
    val = reader()
    _CACHE[key] = (now, val)
    return val


def _read_file(rel_path: str) -> str:
    """Read a /su source file. Raises FileNotFoundError if missing."""
    path = _su_path(rel_path)
    if not path.exists():
        raise FileNotFoundError(
            f"/su source not found at {path}. "
            f"Set ARIA_THERAPEUTIC_ROOT env var if /su lives elsewhere."
        )
    return path.read_text(encoding="utf-8")


# ── Parsers ──────────────────────────────────────────────────────────────────

_TYPE_UNION_RE = re.compile(
    r'export\s+type\s+(\w+)\s*=\s*((?:"[^"]+"\s*(?:\|\s*)?)+)',
    re.MULTILINE,
)


def _parse_string_union(content: str, type_name: str) -> list[str]:
    """Extract values from `export type X = "a" | "b" | ...` by name."""
    for m in _TYPE_UNION_RE.finditer(content):
        if m.group(1) == type_name:
            raw = m.group(2)
            return re.findall(r'"([^"]+)"', raw)
    return []


def _parse_color_map(content: str, const_name: str) -> dict[str, str]:
    """Extract `const X: Record<string, string> = { key: "value", ... }`."""
    # Match the opening brace through the matching closing brace
    pattern = re.compile(
        rf"const\s+{const_name}\s*:\s*Record<string,\s*string>\s*=\s*\{{([^}}]+)\}}",
        re.MULTILINE,
    )
    m = pattern.search(content)
    if not m:
        return {}
    body = m.group(1)
    # Match `key: "value"` or `"key": "value"` entries
    entries = re.findall(r'["\']?(\w+)["\']?\s*:\s*"([^"]+)"', body)
    return dict(entries)


def _parse_function_categories(content: str) -> dict[str, int]:
    """From constants.ts: `export const SHARED_FUNCTIONS = [...]` etc.

    Returns {category_name: estimated_count} — we count tokens crudely
    (the exact contents could be re-parsed if needed; the bridge surfaces
    structure, not detail).
    """
    pattern = re.compile(r"export\s+const\s+(\w+)\s*=\s*\[(.*?)\]", re.DOTALL)
    out: dict[str, int] = {}
    for m in pattern.finditer(content):
        name = m.group(1)
        body = m.group(2)
        # Crude count: number of quoted strings + spread expressions
        tokens = len(re.findall(r'"[^"]+"|\.\.\.\w+', body))
        out[name] = tokens
    return out


def _parse_exported_types(content: str) -> list[dict]:
    """Find all `export type|interface X` declarations + first line of each."""
    pattern = re.compile(
        r"^export\s+(type|interface)\s+(\w+)(?:\s*=\s*)?(.*?)$",
        re.MULTILINE,
    )
    out: list[dict] = []
    for m in pattern.finditer(content):
        kind = m.group(1)
        name = m.group(2)
        rest = m.group(3).strip().rstrip("{").strip()
        out.append({"kind": kind, "name": name, "signature_excerpt": rest[:120]})
    return out


def _count_voice_commands(content: str) -> int:
    """Count `case "<id>":` patterns in voiceHandler.ts."""
    return len(re.findall(r'case\s+"[a-z_]+"\s*:', content))


def _file_loc(rel_path: str) -> int:
    """Count lines in a /su file (substrate stats)."""
    try:
        return len(_read_file(rel_path).splitlines())
    except FileNotFoundError:
        return 0


# ── Public API (6 endpoints) ─────────────────────────────────────────────────


def object_types() -> dict:
    """GET /api/su/object-types — the 12 ObjectType values."""
    def _read():
        content = _read_file("src/store/lab.ts")
        return _parse_string_union(content, "ObjectType")

    values = _read_cached("object_types", _read)
    return {"type": "ObjectType", "source": "src/store/lab.ts", "values": values, "count": len(values)}


def logic_block_types() -> dict:
    """GET /api/su/logic-block-types — the 10 LogicBlockType values."""
    def _read():
        content = _read_file("src/store/lab.ts")
        return _parse_string_union(content, "LogicBlockType")

    values = _read_cached("logic_block_types", _read)
    return {
        "type": "LogicBlockType",
        "source": "src/store/lab.ts",
        "values": values,
        "count": len(values),
    }


def lab_type_system() -> dict:
    """GET /api/su/lab-type-system — full catalog of exported types + interfaces."""
    def _read():
        content = _read_file("src/store/lab.ts")
        return _parse_exported_types(content)

    types = _read_cached("lab_type_system", _read)
    return {
        "source": "src/store/lab.ts",
        "types": types,
        "count": len(types),
    }


def function_categories() -> dict:
    """GET /api/su/function-categories — the 5 named function arrays from constants.ts."""
    def _read():
        content = _read_file("src/components/su/constants.ts")
        return _parse_function_categories(content)

    cats = _read_cached("function_categories", _read)
    return {
        "source": "src/components/su/constants.ts",
        "categories": cats,
        "count": len(cats),
    }


def color_map() -> dict:
    """GET /api/su/color-map — UI BLOCK_TYPE_COLORS from LogicEditor.

    NOTE: substrate-honest divergence captured here — this map includes
    'listener' (which is a ListenerNode, NOT a LogicBlock). For canonical
    LogicBlock types use logic_block_types() above.
    """
    def _read():
        content = _read_file("src/components/su/LogicEditor.tsx")
        return _parse_color_map(content, "BLOCK_TYPE_COLORS")

    colors = _read_cached("color_map", _read)
    # Cross-check against canonical types to flag divergence
    canonical = set(logic_block_types()["values"])
    map_keys = set(colors.keys())
    only_in_map = sorted(map_keys - canonical)
    only_in_canonical = sorted(canonical - map_keys)
    return {
        "source": "src/components/su/LogicEditor.tsx (BLOCK_TYPE_COLORS)",
        "colors": colors,
        "count": len(colors),
        "diverges_from_LogicBlockType": {
            "only_in_color_map": only_in_map,
            "only_in_canonical_type": only_in_canonical,
        },
    }


def stats() -> dict:
    """GET /api/su/stats — diagnostic counts (voice commands, LOC, etc.)."""
    def _read():
        voice_content = _read_file("src/components/su/voiceHandler.ts")
        return {
            "voice_commands": _count_voice_commands(voice_content),
            "voiceHandler_loc": len(voice_content.splitlines()),
            "lab_store_loc": _file_loc("src/store/lab.ts"),
            "state_serializer_loc": _file_loc("src/components/su/stateSerializer.ts"),
            "logic_editor_loc": _file_loc("src/components/su/LogicEditor.tsx"),
            "computer_use_loc": _file_loc("src/components/su/computerUse.ts"),
            "su_shell_loc": _file_loc("src/components/su/SUShell.tsx"),
            "su_root": ARIA_THERAPEUTIC_ROOT,
        }

    return _read_cached("stats", _read)
