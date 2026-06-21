"""handoff studio orchestrator — walks HANDOFF_SOURCE_GLOBS, parses YAML/MD,
emits declared events. sha-tracked.
"""
from __future__ import annotations

import glob
import hashlib
from pathlib import Path
from typing import Iterator

import config
from core import state
from core.emitter import emit

from . import parser as handoff_parser
from .manifest import STUDIO_ID


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iter_source_files() -> Iterator[Path]:
    seen: set[str] = set()
    for pattern in config.HANDOFF_SOURCE_GLOBS:
        for match in sorted(glob.glob(pattern)):
            if match in seen:
                continue
            seen.add(match)
            p = Path(match)
            if p.is_file():
                yield p


def _session_id_for(path: Path) -> str:
    return f"{config.EXTRACTOR_SESSION_PREFIX}-{STUDIO_ID}-{path.name}"


def run(dry_run: bool = False, limit_files: int | None = None) -> dict:
    state.init_state_db(config.EXTRACTOR_STATE_DB)

    files_total = 0
    files_processed = 0
    files_skipped = 0
    events_total = 0
    by_kind = {
        "handoff.created": 0,
        "handoff.intent_slot_declared": 0,
        "handoff.locked_decision_declared": 0,
    }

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
        is_yaml = path.suffix in (".yaml", ".yml")

        # All file types: try to detect metadata for handoff.created
        metadata = handoff_parser.parse_md_metadata(content) if not is_yaml else None
        if metadata:
            events_for_file += _emit_created(path, metadata, session_id, by_kind, dry_run)

        # YAML: walk intent slots
        if is_yaml:
            for slot in handoff_parser.walk_yaml_intent_slots(content):
                events_for_file += _emit_intent_slot(path, slot, session_id, by_kind, dry_run)

        # MD: detect locked decisions
        if not is_yaml:
            for ld in handoff_parser.find_locked_decisions(content):
                events_for_file += _emit_locked_decision(path, ld, session_id, by_kind, dry_run)

        if not dry_run:
            state.mark_processed(config.EXTRACTOR_STATE_DB, str(path), STUDIO_ID, sha, events_for_file)
        files_processed += 1
        events_total += events_for_file
        prefix = "[dry-run]" if dry_run else "[handoff]"
        print(f"{prefix} {path.name:65s} events={events_for_file}")

    return {
        "files_total": files_total,
        "files_processed": files_processed,
        "files_skipped": files_skipped,
        "events_emitted": events_total,
        "by_kind": by_kind,
        "by_marker": {},
        "dry_run": dry_run,
    }


def _emit_created(path: Path, m: handoff_parser.HandoffMetadata, session_id: str,
                  by_kind: dict, dry_run: bool) -> int:
    payload = {
        "file_path": str(path),
        "written_at": m.written_at,
        "written_by": m.written_by,
        "for_target": m.for_target,
    }
    anchor = f"{path}:header"
    if dry_run:
        print(f"  + handoff.created                written={m.written_at[:30]}  for={m.for_target[:40]}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="handoff.created",
                 session_id=session_id, payload=payload, audit_anchor=anchor)
        except Exception as exc:
            print(f"  ! handoff.created FAILED: {exc}")
            return 0
    by_kind["handoff.created"] += 1
    return 1


def _emit_intent_slot(path: Path, slot: handoff_parser.IntentSlot, session_id: str,
                      by_kind: dict, dry_run: bool) -> int:
    payload = {
        "file_path": str(path),
        "section": slot.section,
        "slot_path": slot.slot_path,
        "value": slot.value,
    }
    anchor = f"{path}:{slot.slot_path}"
    if dry_run:
        print(f"  + handoff.intent_slot_declared   {slot.slot_path[:50]:50s} → {slot.value[:50]}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="handoff.intent_slot_declared",
                 session_id=session_id, payload=payload, audit_anchor=anchor)
        except Exception as exc:
            print(f"  ! handoff.intent_slot_declared FAILED for {slot.slot_path}: {exc}")
            return 0
    by_kind["handoff.intent_slot_declared"] += 1
    return 1


def _emit_locked_decision(path: Path, ld: handoff_parser.LockedDecision, session_id: str,
                          by_kind: dict, dry_run: bool) -> int:
    payload = {
        "file_path": str(path),
        "section": ld.section,
        "locked_at": ld.locked_at,
        "decision_text": ld.decision_text,
    }
    anchor = f"{path}:{ld.section}:line_{ld.line}"
    if dry_run:
        print(f"  + handoff.locked_decision_declared  [{ld.locked_at}]  {ld.decision_text[:60]}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="handoff.locked_decision_declared",
                 session_id=session_id, payload=payload, audit_anchor=anchor)
        except Exception as exc:
            print(f"  ! handoff.locked_decision_declared FAILED: {exc}")
            return 0
    by_kind["handoff.locked_decision_declared"] += 1
    return 1
