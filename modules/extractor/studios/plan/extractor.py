"""plan studio orchestrator — walks PLAN_SOURCE_ROOTS, parses each .md,
emits declared events. sha-tracked for idempotency.

dry_run=True returns the same summary but prints what would emit instead
of writing to the substrate.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterator

import config
from core import state
from core.emitter import emit

from . import parser as plan_parser
from .manifest import STUDIO_ID

BODY_EXCERPT_MAX = 500


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iter_source_files() -> Iterator[Path]:
    excludes = set(config.PLAN_EXCLUDE_DIRS)
    for root in config.PLAN_SOURCE_ROOTS:
        root_p = Path(root)
        if not root_p.exists():
            continue
        for md in sorted(root_p.rglob("*.md")):
            if any(part in excludes for part in md.parts):
                continue
            yield md


def _session_id_for(path: Path) -> str:
    return f"{config.EXTRACTOR_SESSION_PREFIX}-{STUDIO_ID}-{path.name}"


def run(dry_run: bool = False, limit_files: int | None = None) -> dict:
    state.init_state_db(config.EXTRACTOR_STATE_DB)

    files_total = 0
    files_processed = 0
    files_skipped = 0
    events_total = 0
    by_kind = {"plan.section_declared": 0, "plan.decision_declared": 0, "plan.open_question_declared": 0}
    by_marker: dict[str, int] = {}

    for path in _iter_source_files():
        files_total += 1
        if limit_files is not None and files_processed >= limit_files:
            files_skipped += 1
            continue

        sha = _sha256_file(path)
        last = state.get_last_sha(config.EXTRACTOR_STATE_DB, str(path), STUDIO_ID)
        if last == sha and not dry_run:
            files_skipped += 1
            continue

        content = path.read_text(encoding="utf-8", errors="replace")
        session_id = _session_id_for(path)
        events_for_file = 0

        for section in plan_parser.parse_sections(content):
            events_for_file += _handle_section(path, section, session_id, by_kind, dry_run)
            for decl in plan_parser.find_declarations(section.body, section.body_line_start):
                events_for_file += _handle_declaration(path, section, decl, session_id, by_kind, by_marker, dry_run)
            for q in plan_parser.find_questions(section.body, section.body_line_start):
                events_for_file += _handle_question(path, section, q, session_id, by_kind, dry_run)

        if not dry_run:
            state.mark_processed(config.EXTRACTOR_STATE_DB, str(path), STUDIO_ID, sha, events_for_file)
        files_processed += 1
        events_total += events_for_file
        prefix = "[dry-run]" if dry_run else "[plan]"
        print(f"{prefix} {path.name:60s} events={events_for_file}")

    return {
        "files_total": files_total,
        "files_processed": files_processed,
        "files_skipped": files_skipped,
        "events_emitted": events_total,
        "by_kind": by_kind,
        "by_marker": by_marker,
        "dry_run": dry_run,
    }


def _handle_section(path: Path, section, session_id: str, by_kind: dict, dry_run: bool) -> int:
    payload = {
        "file_path": str(path),
        "section_path": section.section_path,
        "heading": section.heading,
        "body_excerpt": section.body[:BODY_EXCERPT_MAX],
    }
    anchor = f"{path}:{section.section_path}"
    if dry_run:
        print(f"  + plan.section_declared          {section.section_path[:80]}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="plan.section_declared",
                 session_id=session_id, payload=payload, audit_anchor=anchor)
        except Exception as exc:
            print(f"  ! plan.section_declared FAILED: {exc}")
            return 0
    by_kind["plan.section_declared"] += 1
    return 1


def _handle_declaration(path: Path, section, decl, session_id: str,
                        by_kind: dict, by_marker: dict, dry_run: bool) -> int:
    payload = {
        "file_path": str(path),
        "section_path": section.section_path,
        "decision_text": decl.text[:BODY_EXCERPT_MAX],
        "marker_pattern": decl.marker,
    }
    anchor = f"{path}:{section.section_path}:line_{decl.line}"
    if dry_run:
        print(f"  + plan.decision_declared  [{decl.marker:11s}] {decl.text[:80]}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="plan.decision_declared",
                 session_id=session_id, payload=payload, audit_anchor=anchor)
        except Exception as exc:
            print(f"  ! plan.decision_declared FAILED: {exc}")
            return 0
    by_kind["plan.decision_declared"] += 1
    by_marker[decl.marker] = by_marker.get(decl.marker, 0) + 1
    return 1


def _handle_question(path: Path, section, q, session_id: str, by_kind: dict, dry_run: bool) -> int:
    payload = {
        "file_path": str(path),
        "section_path": section.section_path,
        "question_text": q.text[:BODY_EXCERPT_MAX],
    }
    anchor = f"{path}:{section.section_path}:line_{q.line}"
    if dry_run:
        print(f"  + plan.open_question_declared    {q.text[:80]}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="plan.open_question_declared",
                 session_id=session_id, payload=payload, audit_anchor=anchor)
        except Exception as exc:
            print(f"  ! plan.open_question_declared FAILED: {exc}")
            return 0
    by_kind["plan.open_question_declared"] += 1
    return 1
