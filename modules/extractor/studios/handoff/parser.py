"""Pure parser for handoff files — YAML primers + markdown session handoffs.

YAML: walks the dict/list tree, emits one IntentSlot per leaf string.
MD:   detects standard "Written / Written by / For" header → HandoffCreated.
      detects "**Locked YYYY-MM-DD by architect:**" pattern → LockedDecision.

No I/O, no DB.
"""
from __future__ import annotations

import re
from typing import Any, Iterator, List, NamedTuple, Optional

import yaml

VALUE_MAX_CHARS = 2000

# === MD HEADER PATTERNS (handoff.created) =================================
HEADER_WRITTEN     = re.compile(r"^\*\*Written:\*\*\s*(.+?)\s*$", re.MULTILINE)
HEADER_WRITTEN_BY  = re.compile(r"^\*\*Written by:\*\*\s*(.+?)\s*$", re.MULTILINE)
HEADER_FOR         = re.compile(r"^\*\*For:\*\*\s*(.+?)\s*$", re.MULTILINE)

# === MD LOCKED-BY-ARCHITECT PATTERN (handoff.locked_decision_declared) ====
# Matches: **Locked 2026-06-20 by architect:** decision text here
LOCKED_BY_ARCHITECT = re.compile(
    r"\*\*\s*Locked\s+(\d{4}-\d{2}-\d{2})\s+by\s+architect\s*:\s*\*\*\s*(.+?)(?=\n\n|\*\*|$)",
    re.MULTILINE | re.IGNORECASE | re.DOTALL,
)

# === HEADING DETECTION (for section context of MD events) =================
HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)


class IntentSlot(NamedTuple):
    slot_path: str   # dotted: "architect.signals.cognitive_limit" or "list[0].x"
    value: str       # truncated to VALUE_MAX_CHARS
    section: str     # top-level key for YAML; nearest heading for MD


class HandoffMetadata(NamedTuple):
    written_at: str
    written_by: str
    for_target: str


class LockedDecision(NamedTuple):
    locked_at: str   # YYYY-MM-DD
    decision_text: str
    section: str     # nearest preceding heading; "" if before any heading
    line: int


# === YAML ===============================================================

def walk_yaml_intent_slots(content: str) -> Iterator[IntentSlot]:
    """Walk YAML; emit one IntentSlot per leaf string (skip empty / non-string)."""
    try:
        data = yaml.safe_load(content)
    except yaml.YAMLError:
        return
    yield from _walk(data, path=[])


def _walk(node: Any, path: List[str]) -> Iterator[IntentSlot]:
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk(v, path + [str(k)])
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, path + [f"[{i}]"])
    elif isinstance(node, str):
        text = node.strip()
        if not text:
            return
        slot_path = ".".join(path).replace(".[", "[")  # "foo.[0]" → "foo[0]"
        section = path[0] if path else "(root)"
        yield IntentSlot(slot_path, text[:VALUE_MAX_CHARS], section)


# === MARKDOWN ============================================================

def parse_md_metadata(content: str) -> Optional[HandoffMetadata]:
    """Detect Written / Written by / For triple. Returns None if any missing."""
    w  = HEADER_WRITTEN.search(content)
    wb = HEADER_WRITTEN_BY.search(content)
    fr = HEADER_FOR.search(content)
    if not (w and wb and fr):
        return None
    return HandoffMetadata(w.group(1).strip(), wb.group(1).strip(), fr.group(1).strip())


def find_locked_decisions(content: str) -> Iterator[LockedDecision]:
    headings = list(HEADING_PATTERN.finditer(content))
    for match in LOCKED_BY_ARCHITECT.finditer(content):
        line = content[: match.start()].count("\n") + 1
        section = _nearest_preceding_heading(headings, match.start())
        text = re.sub(r"\s+", " ", match.group(2).strip())
        yield LockedDecision(
            locked_at=match.group(1),
            decision_text=text[:VALUE_MAX_CHARS],
            section=section,
            line=line,
        )


def _nearest_preceding_heading(headings, pos: int) -> str:
    last = ""
    for h in headings:
        if h.start() >= pos:
            break
        last = h.group(2).strip()
    return last or "(pre-heading)"
