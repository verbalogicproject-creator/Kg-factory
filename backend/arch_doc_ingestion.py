"""Architecture-doc ingestion for the KG (Commit 13).

Walks docs/architecture/**/*.md, extracts each doc's `ai_card` YAML
block, normalizes shape, and writes one node per doc + one node per
H2 section so the Graph-RAG layer can retrieve them by topic.

Why this matters: the architecture docs ARE the system's source of
truth for "what does file X do, why does it exist, who owns it".
Today that knowledge is locked inside markdown read only by humans.
Ingesting it into the KG lets the supervisor LLM (Snapshot tick) and
the RAG retrieval pipeline answer "show me everything documented
about /api/snapshot" with one hybrid-search call.

Schema written:
  * Graph slug: 'architecture'
  * Node type 'architecture_doc' (one per file) — id = ai_card.id
    or sha-derived if no ai_card
  * Node type 'architecture_section' (one per H2) — id = doc_id + '#' + slugified-heading
  * scalars JSONB carries: audience (list), status, owner_area,
    last_verified
  * attrs JSONB carries: full ai_card block + section_path

Red Team #10 mitigations applied:
  * `audience` scalar → normalized to list (defensive against a
    hand-written `audience: human` instead of `[human]`)
  * Empty ai_card → file still ingested as a node with computed id
    (so undocumented files surface as gaps in retrieval)
  * H2 chunker uses markdown_it AST (deterministic), not regex,
    to avoid splitting on code-block headings that happen to start
    with `##`
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

import yaml
from markdown_it import MarkdownIt
from sqlalchemy import text

from db_postgres import get_engine

logger = logging.getLogger(__name__)

ARCH_GRAPH_SLUG = "architecture"


# ────────────────────────────────────────────────────────────────────
# ai_card extraction
# ────────────────────────────────────────────────────────────────────


def extract_ai_card(markdown_text: str) -> Optional[Dict[str, Any]]:
    """Return the first ```yaml block whose top-level key is `ai_card`.

    Returns None if no such block exists — caller decides whether to
    skip the file or ingest it with a degraded placeholder.

    Uses markdown_it's AST so a yaml block embedded in a deeper section
    is still found, but only the FIRST one wins (convention: ai_card
    goes at the top of every architecture doc).
    """
    md = MarkdownIt()
    tokens = md.parse(markdown_text)
    for tok in tokens:
        if tok.type == "fence" and tok.info.strip().lower() == "yaml":
            try:
                parsed = yaml.safe_load(tok.content)
            except yaml.YAMLError as exc:
                logger.warning("Failed to parse yaml fence: %s", exc)
                continue
            if isinstance(parsed, dict) and "ai_card" in parsed:
                return parsed["ai_card"]
    return None


def normalize_audience(card: Dict[str, Any]) -> Dict[str, Any]:
    """Closes Red Team #10: defensively coerce `audience` scalar → list.

    The schema convention is `audience: [human, ai_agent, graph_rag]`,
    but a hand-written `audience: human` should not crash downstream
    consumers that expect to iterate. This is the kind of soft-failure
    surface that gets flagged in code review but rarely *fixed* —
    safer to normalize on ingest.

    Returns a NEW dict; doesn't mutate the input.
    """
    out = dict(card)
    aud = out.get("audience")
    if aud is None:
        out["audience"] = []
    elif isinstance(aud, str):
        out["audience"] = [aud]
    elif isinstance(aud, list):
        # Coerce list items to strings — yaml might parse a bare word
        # as a non-string in rare cases.
        out["audience"] = [str(x) for x in aud]
    else:
        # Unknown shape (number? mapping?) — wrap so downstream
        # iteration is still safe.
        out["audience"] = [str(aud)]
    return out


# ────────────────────────────────────────────────────────────────────
# H2 section chunker
# ────────────────────────────────────────────────────────────────────


_SLUG_RE = re.compile(r"[^a-z0-9-]+")


def _slugify(heading: str) -> str:
    s = heading.strip().lower().replace(" ", "-")
    s = _SLUG_RE.sub("-", s)
    return s.strip("-")[:80]


def chunk_by_h2(markdown_text: str) -> List[Tuple[str, str]]:
    """Split markdown into [(heading, body), ...] by H2 boundaries.

    Uses the AST so a `##` inside a code fence doesn't split. Sections
    BEFORE the first H2 are returned with heading='' (preamble — often
    the H1 + summary paragraph + the ai_card block).
    """
    md = MarkdownIt()
    tokens = md.parse(markdown_text)
    sections: List[Tuple[str, List[str]]] = [("", [])]
    in_h2_heading = False

    # Track line ranges from tokens.map so we can re-slice the source
    # rather than re-rendering (round-trip would lose formatting).
    lines = markdown_text.split("\n")
    section_starts: List[int] = [0]  # line index where each section begins
    headings: List[str] = [""]

    for tok in tokens:
        if tok.type == "heading_open" and tok.tag == "h2":
            in_h2_heading = True
            if tok.map:
                section_starts.append(tok.map[0])
        elif in_h2_heading and tok.type == "inline":
            headings.append(tok.content.strip())
            in_h2_heading = False

    # Now slice the source by section_starts.
    out: List[Tuple[str, str]] = []
    for i, start_line in enumerate(section_starts):
        end_line = section_starts[i + 1] if i + 1 < len(section_starts) else len(lines)
        body = "\n".join(lines[start_line:end_line]).strip()
        out.append((headings[i] if i < len(headings) else "", body))
    return out


# ────────────────────────────────────────────────────────────────────
# Ingestion
# ────────────────────────────────────────────────────────────────────


def _ensure_arch_graph(conn) -> str:
    """Idempotently create the 'architecture' graph row and return its id."""
    row = conn.execute(
        text("SELECT id FROM graphs WHERE slug = :slug"),
        {"slug": ARCH_GRAPH_SLUG},
    ).fetchone()
    if row is not None:
        return str(row[0])
    # source_schema is NOT NULL with a CHECK in
    # ('standard','gemini_cli','web_components','handbooks').
    # 'standard' is the right bucket for our own nodes/edges shape.
    new_row = conn.execute(
        text(
            "INSERT INTO graphs (slug, display_name, source_schema) "
            "VALUES (:slug, :name, 'standard') "
            "RETURNING id"
        ),
        {"slug": ARCH_GRAPH_SLUG, "name": "Architecture Documentation"},
    ).fetchone()
    return str(new_row[0])


def _doc_id_from_card(card: Optional[Dict[str, Any]], file_path: Path) -> str:
    """Prefer ai_card.id; fall back to a sha-derived slug from the path."""
    if card and isinstance(card.get("id"), str):
        return card["id"]
    digest = hashlib.sha1(str(file_path).encode("utf-8")).hexdigest()[:12]
    return f"arch.unindexed.{digest}"


def _extract_title(markdown_text: str) -> str:
    """First H1 line; fallback to '(untitled)'."""
    for line in markdown_text.split("\n"):
        if line.startswith("# "):
            return line[2:].strip()
    return "(untitled)"


def _upsert_arch_node(
    conn,
    graph_id: str,
    node_id: str,
    node_type: str,
    name: str,
    description: str,
    attrs: Dict[str, Any],
    scalars: Dict[str, Any],
) -> None:
    """ON CONFLICT (graph_id, id) DO UPDATE — re-ingestion is idempotent."""
    conn.execute(
        text(
            "INSERT INTO nodes (graph_id, id, type, name, description, attrs, scalars) "
            "VALUES (:gid, :id, :type, :name, :desc, "
            "        CAST(:attrs AS jsonb), CAST(:scalars AS jsonb)) "
            "ON CONFLICT (graph_id, id) DO UPDATE SET "
            "  type = EXCLUDED.type, "
            "  name = EXCLUDED.name, "
            "  description = EXCLUDED.description, "
            "  attrs = EXCLUDED.attrs, "
            "  scalars = EXCLUDED.scalars"
        ),
        {
            "gid": graph_id,
            "id": node_id,
            "type": node_type,
            "name": name,
            "desc": description,
            "attrs": json.dumps(attrs, default=str),
            "scalars": json.dumps(scalars, default=str),
        },
    )


def ingest_doc(file_path: Path) -> Dict[str, Any]:
    """Ingest a single architecture .md file.

    Returns a summary dict — caller can aggregate into a CLI report.
    """
    text_body = file_path.read_text(encoding="utf-8")
    raw_card = extract_ai_card(text_body)
    card = normalize_audience(raw_card) if raw_card else None
    sections = chunk_by_h2(text_body)
    title = _extract_title(text_body)
    doc_id = _doc_id_from_card(card, file_path)

    scalars = {
        "audience": (card or {}).get("audience", []),
        "status": (card or {}).get("status"),
        "owner_area": (card or {}).get("owner_area"),
        "last_verified": (card or {}).get("last_verified"),
    }

    attrs = {
        "ai_card": card,
        "file_path": str(file_path),
        "section_count": max(0, len(sections) - 1),  # exclude preamble
    }

    engine = get_engine()
    section_count = 0
    with engine.begin() as conn:
        graph_id = _ensure_arch_graph(conn)
        _upsert_arch_node(
            conn,
            graph_id=graph_id,
            node_id=doc_id,
            node_type="architecture_doc",
            name=title,
            description=(sections[0][1] if sections else "")[:512],
            attrs=attrs,
            scalars=scalars,
        )

        for heading, body in sections[1:]:  # skip preamble
            if not heading:
                continue
            slug = _slugify(heading)
            section_id = f"{doc_id}#{slug}"
            _upsert_arch_node(
                conn,
                graph_id=graph_id,
                node_id=section_id,
                node_type="architecture_section",
                name=heading,
                description=body[:1024],
                attrs={
                    "doc_id": doc_id,
                    "heading_slug": slug,
                    "full_body": body,
                },
                scalars={"parent_doc": doc_id},
            )
            section_count += 1

    return {
        "file": str(file_path),
        "doc_id": doc_id,
        "title": title,
        "has_ai_card": card is not None,
        "section_count": section_count,
    }


def iter_arch_docs(root: Path) -> Iterator[Path]:
    """Yield each .md under docs/architecture/, deterministic order."""
    yield from sorted(root.rglob("*.md"))


def ingest_all(root: Path) -> List[Dict[str, Any]]:
    """Walk root recursively, ingest every .md, return summary list."""
    results: List[Dict[str, Any]] = []
    for md_path in iter_arch_docs(root):
        try:
            results.append(ingest_doc(md_path))
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to ingest %s: %s", md_path, exc)
            results.append({
                "file": str(md_path),
                "status": "error",
                "error": str(exc),
            })
    return results
