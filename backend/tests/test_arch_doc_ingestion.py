"""Commit 13 tests — architecture-doc ingestion.

Verifies:
  * ai_card extraction finds the first ```yaml block whose top key
    is `ai_card` (not the first yaml block of any shape)
  * audience scalar → list normalization (Red Team #10)
  * audience list passes through unchanged
  * H2 section chunker uses AST (no false split on ## inside code fence)
  * ingest_doc upserts into the 'architecture' graph + creates one
    architecture_doc node + one architecture_section per H2
  * Re-running ingest_doc is idempotent (no duplicate rows on upsert)
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest


# ════════════════════════════════════════════════════════════════════
# ai_card extraction + normalize_audience
# ════════════════════════════════════════════════════════════════════


def test_extract_ai_card_finds_first_yaml_block():
    import arch_doc_ingestion

    body = textwrap.dedent("""
        # Title

        ```yaml
        ai_card:
          id: arch.test
          audience: [human, ai_agent]
          status: implemented
        ```

        Body text.
    """)
    card = arch_doc_ingestion.extract_ai_card(body)
    assert card is not None
    assert card["id"] == "arch.test"
    assert card["audience"] == ["human", "ai_agent"]


def test_extract_ai_card_ignores_non_aicard_yaml():
    """A code block with a different top key (e.g., a config example)
    must NOT be mistaken for the ai_card. Otherwise every doc with a
    yaml config snippet would corrupt its KG entry."""
    import arch_doc_ingestion

    body = textwrap.dedent("""
        # Title

        ```yaml
        not_an_ai_card:
          some_setting: 42
        ```

        ```yaml
        ai_card:
          id: arch.real
        ```
    """)
    card = arch_doc_ingestion.extract_ai_card(body)
    assert card is not None
    assert card["id"] == "arch.real"


def test_extract_ai_card_returns_none_when_absent():
    import arch_doc_ingestion
    body = "# Title\n\nNo card here.\n"
    assert arch_doc_ingestion.extract_ai_card(body) is None


def test_normalize_audience_scalar_to_list():
    import arch_doc_ingestion
    out = arch_doc_ingestion.normalize_audience({"audience": "human"})
    assert out["audience"] == ["human"]


def test_normalize_audience_list_passes_through():
    import arch_doc_ingestion
    out = arch_doc_ingestion.normalize_audience(
        {"audience": ["human", "ai_agent"]}
    )
    assert out["audience"] == ["human", "ai_agent"]


def test_normalize_audience_missing_becomes_empty_list():
    """A missing field MUST normalize to [] so downstream consumers
    can iterate without a None-check."""
    import arch_doc_ingestion
    out = arch_doc_ingestion.normalize_audience({})
    assert out["audience"] == []


def test_normalize_audience_does_not_mutate_input():
    """Returning a new dict keeps the caller's value intact — important
    for the snapshot/audit flow where the ai_card is logged twice
    (raw + normalized)."""
    import arch_doc_ingestion
    inp = {"audience": "human"}
    arch_doc_ingestion.normalize_audience(inp)
    assert inp["audience"] == "human"  # unchanged


# ════════════════════════════════════════════════════════════════════
# H2 section chunker
# ════════════════════════════════════════════════════════════════════


def test_chunk_by_h2_splits_on_section_boundaries():
    import arch_doc_ingestion
    body = textwrap.dedent("""
        # Title

        Preamble paragraph.

        ## First

        First section body.

        ## Second

        Second section body.
    """).strip()
    sections = arch_doc_ingestion.chunk_by_h2(body)
    # Preamble + 2 H2 sections = 3 entries
    assert len(sections) == 3
    headings = [h for h, _ in sections]
    assert headings == ["", "First", "Second"]


def test_chunk_by_h2_does_not_split_inside_code_fence():
    """A ## inside a code block must NOT trigger a section split.
    Regex-based chunkers fail this; the AST-based one MUST pass."""
    import arch_doc_ingestion
    body = textwrap.dedent("""
        # Title

        ## Real Heading

        Here is some shell:

        ```bash
        # this is ## a comment that mentions hashes
        echo "## not a heading"
        ```

        ## Another Real Heading
    """).strip()
    sections = arch_doc_ingestion.chunk_by_h2(body)
    # preamble + 2 H2 = 3
    assert len(sections) == 3
    assert sections[1][0] == "Real Heading"
    assert sections[2][0] == "Another Real Heading"


# ════════════════════════════════════════════════════════════════════
# Ingest end-to-end
# ════════════════════════════════════════════════════════════════════


@pytest.fixture
def arch_tmpdoc(tmp_path: Path) -> Path:
    """Write a self-contained architecture doc to a temp path."""
    doc = textwrap.dedent("""
        # Test Architecture Doc

        ```yaml
        ai_card:
          id: arch.test.commit13
          kind: architecture_doc
          audience: human
          status: implemented
          owner_area: backend
          last_verified: 2026-06-07
        ```

        Brief intro.

        ## First Topic

        Body of the first topic.

        ## Second Topic

        Body of the second topic.
    """)
    p = tmp_path / "doc.md"
    p.write_text(doc, encoding="utf-8")
    return p


def test_ingest_doc_creates_architecture_graph_and_nodes(
    arch_tmpdoc, migrated_postgres,
):
    import arch_doc_ingestion
    from sqlalchemy import text
    from db_postgres import get_engine

    result = arch_doc_ingestion.ingest_doc(arch_tmpdoc)
    assert result["doc_id"] == "arch.test.commit13"
    assert result["has_ai_card"] is True
    assert result["section_count"] == 2

    engine = get_engine()
    with engine.connect() as conn:
        # Graph exists
        graph_row = conn.execute(
            text("SELECT id FROM graphs WHERE slug = :s"),
            {"s": arch_doc_ingestion.ARCH_GRAPH_SLUG},
        ).fetchone()
        assert graph_row is not None
        graph_id = graph_row[0]

        # Doc node exists
        doc_row = conn.execute(
            text(
                "SELECT type, name, scalars FROM nodes "
                "WHERE graph_id = :g AND id = :id"
            ),
            {"g": graph_id, "id": "arch.test.commit13"},
        ).fetchone()
        assert doc_row is not None
        assert doc_row[0] == "architecture_doc"
        # Scalar audience must have been normalized to a list.
        scalars = doc_row[2]
        assert scalars["audience"] == ["human"]

        # Two section nodes
        section_count = conn.execute(
            text(
                "SELECT COUNT(*) FROM nodes "
                "WHERE graph_id = :g AND type = 'architecture_section' "
                "  AND scalars->>'parent_doc' = :did"
            ),
            {"g": graph_id, "did": "arch.test.commit13"},
        ).scalar_one()
        assert section_count == 2


def test_ingest_doc_is_idempotent(arch_tmpdoc, migrated_postgres):
    """Re-running ingest_doc on the same file must NOT duplicate
    rows — ON CONFLICT DO UPDATE handles re-runs."""
    import arch_doc_ingestion
    from sqlalchemy import text
    from db_postgres import get_engine

    arch_doc_ingestion.ingest_doc(arch_tmpdoc)
    arch_doc_ingestion.ingest_doc(arch_tmpdoc)
    arch_doc_ingestion.ingest_doc(arch_tmpdoc)

    engine = get_engine()
    with engine.connect() as conn:
        n = conn.execute(
            text(
                "SELECT COUNT(*) FROM nodes "
                "WHERE id = 'arch.test.commit13'"
            ),
        ).scalar_one()
        assert n == 1
