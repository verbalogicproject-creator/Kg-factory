"""Pure parser for plan markdown — no I/O, no DB.

Returns iterators of Sections / Declarations / Questions. The extractor
orchestrator (extractor.py) wraps these in I/O + emit calls.

The MARKER_PATTERNS constant is the load-bearing tuning knob — it decides
what counts as a "decision worth re-recording." Refine those regexes to
shape the substrate's content.
"""
from __future__ import annotations

import re
from typing import Iterator, List, NamedTuple


# === DECLARATION MARKER PATTERNS ===========================================
# Each regex captures the decision text as group 1.
# Patterns are applied with re.MULTILINE so ^ / $ match line boundaries.
# Be conservative: false-positives pollute the substrate immutably.
MARKER_PATTERNS = {
    # **Locked 2026-06-20 by architect:** … OR **LOCKED:** …
    "LOCKED":      re.compile(r"^\s*\*\*\s*Locked\b[^:*]*:\s*\*\*\s*(.+?)\s*$",
                              re.MULTILINE | re.IGNORECASE),
    # [DECIDED 2026-06-20] → … OR **DECIDED:** …
    "DECIDED":     re.compile(r"\[\s*DECIDED\s+\d{4}-\d{2}-\d{2}\s*\]\s*→?\s*(.+?)\s*$",
                              re.MULTILINE),
    # **Recommend / Recommendation / Recommended (anything):** …
    "RECOMMENDED": re.compile(r"^\s*\*\*\s*(?:My\s+)?Recommend\w*\b[^:*]*:\s*\*\*\s*(.+?)\s*$",
                              re.MULTILINE | re.IGNORECASE),
    # **Authority chain:** … (handoff meta pattern)
    "AUTHORITY":   re.compile(r"^\s*[-*]?\s*\*\*\s*Authority\s+chain\s*:?\s*\*\*\s*(.+?)\s*$",
                              re.MULTILINE | re.IGNORECASE),
    # **Status:** … (plan front-matter)
    "STATUS":      re.compile(r"^\s*\*\*\s*Status\s*:?\s*\*\*\s*(.+?)\s*$",
                              re.MULTILINE | re.IGNORECASE),
}

# === QUESTION DETECTION ===================================================
# Lines that are list items (- or 1.) and end in ?
# Tightened to NOT match prose paragraphs that happen to end in ?
QUESTION_PATTERN = re.compile(r"^\s*(?:[-*]|\d+\.)\s+(.+\?)\s*$", re.MULTILINE)

# === HEADING DETECTION ====================================================
HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)

# === FENCED CODE BLOCKS ===================================================
# We strip these before pattern-matching so code samples don't false-positive.
CODE_FENCE_PATTERN = re.compile(r"```.*?```", re.DOTALL)


class Section(NamedTuple):
    level: int           # 1-6 (number of leading #)
    heading: str         # raw heading text after the #s
    section_path: str    # synthesized path like "## Heading" or preserved "§5.3 …"
    body: str            # text between this heading and the next (stripped)
    body_line_start: int # 1-indexed source line where body begins


class Declaration(NamedTuple):
    marker: str          # one of LOCKED / DECIDED / RECOMMENDED / AUTHORITY / STATUS
    text: str
    line: int            # 1-indexed source line


class Question(NamedTuple):
    text: str
    line: int


def _strip_code_fences(content: str) -> str:
    """Replace fenced code blocks with blank lines (preserves line numbers)."""
    def _blank(match: re.Match) -> str:
        return "\n" * match.group(0).count("\n")
    return CODE_FENCE_PATTERN.sub(_blank, content)


def parse_sections(content: str) -> List[Section]:
    """Walk headings; for each, slice the body between it and the next heading."""
    stripped = _strip_code_fences(content)
    headings = list(HEADING_PATTERN.finditer(stripped))
    sections: List[Section] = []
    for i, m in enumerate(headings):
        level = len(m.group(1))
        heading = m.group(2).strip()
        start = m.end()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(stripped)
        body = stripped[start:end].strip()
        body_line_start = stripped[:start].count("\n") + 2  # +1 for 1-index, +1 for next line
        section_path = _synthesize_section_path(heading, level)
        sections.append(Section(level, heading, section_path, body, body_line_start))
    return sections


def _synthesize_section_path(heading: str, level: int) -> str:
    """Preserve existing §-numbering / numeric-prefix in heading; else prefix with #s."""
    if re.match(r"^(§\d+(?:\.\d+)*|\d+(?:\.\d+)*\.?)\s+", heading):
        return heading
    return f"{'#' * level} {heading}"


def find_declarations(body: str, body_line_start: int) -> Iterator[Declaration]:
    for marker, pattern in MARKER_PATTERNS.items():
        for match in pattern.finditer(body):
            text = match.group(1).strip()
            line = body_line_start + body[: match.start()].count("\n")
            yield Declaration(marker, text, line)


def find_questions(body: str, body_line_start: int) -> Iterator[Question]:
    for match in QUESTION_PATTERN.finditer(body):
        text = match.group(1).strip()
        line = body_line_start + body[: match.start()].count("\n")
        yield Question(text, line)
