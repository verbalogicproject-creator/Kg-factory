"""transcript studio orchestrator — walks ~/.claude/projects/, allowlist-gated,
parses JSONL transcripts, emits 3 declared event types.

Allowlist enforcement is the load-bearing safety property of this studio.
Any uncertainty → skip the file. Better miss than leak.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterator

import config
from core import state, allowlist
from core.emitter import emit

from . import parser as tparser
from .manifest import STUDIO_ID


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iter_allowed_transcripts() -> Iterator[Path]:
    root = config.TRANSCRIPT_ROOT
    for project_dir in allowlist.allowed_project_dirs(root):
        for jsonl in sorted(project_dir.glob("*.jsonl")):
            yield jsonl


def _session_id_for(jsonl: Path) -> str:
    return f"{config.EXTRACTOR_SESSION_PREFIX}-{STUDIO_ID}-{jsonl.stem[:12]}"


def run(dry_run: bool = False, limit_files: int | None = None) -> dict:
    state.init_state_db(config.EXTRACTOR_STATE_DB)

    files_total = 0
    files_processed = 0
    files_skipped = 0
    events_total = 0
    by_kind = {
        "transcript.askuserquestion_answered": 0,
        "transcript.command_invoked": 0,
        "transcript.tool_use_recorded": 0,
    }

    for path in _iter_allowed_transcripts():
        files_total += 1
        if limit_files is not None and files_processed >= limit_files:
            files_skipped += 1
            continue

        sha = _sha256_file(path)
        last = state.get_last_sha(config.EXTRACTOR_STATE_DB, str(path), STUDIO_ID)
        if last == sha and not dry_run:
            files_skipped += 1
            continue

        session_id = _session_id_for(path)
        fallback_sid = path.stem
        events_for_file = 0

        for ev in tparser.parse_transcript(str(path), fallback_sid):
            events_for_file += _emit_one(path, ev, session_id, by_kind, dry_run)

        if not dry_run:
            state.mark_processed(config.EXTRACTOR_STATE_DB, str(path), STUDIO_ID, sha, events_for_file)
        files_processed += 1
        events_total += events_for_file
        prefix = "[dry-run]" if dry_run else "[transcript]"
        print(f"{prefix} {path.parent.name[:40]:40s}/{path.stem[:12]}  events={events_for_file}")

    return {
        "files_total": files_total,
        "files_processed": files_processed,
        "files_skipped": files_skipped,
        "events_emitted": events_total,
        "by_kind": by_kind,
        "by_marker": {},
        "dry_run": dry_run,
    }


def _emit_one(path: Path, ev, session_id: str, by_kind: dict, dry_run: bool) -> int:
    """Dispatch on the event NamedTuple type."""
    if isinstance(ev, tparser.AskUserQuestionAnswered):
        return _emit_auq(path, ev, session_id, by_kind, dry_run)
    if isinstance(ev, tparser.CommandInvoked):
        return _emit_command(path, ev, session_id, by_kind, dry_run)
    if isinstance(ev, tparser.ToolUseRecorded):
        return _emit_tool_use(path, ev, session_id, by_kind, dry_run)
    return 0


def _emit_auq(path: Path, ev: 'tparser.AskUserQuestionAnswered',
              session_id: str, by_kind: dict, dry_run: bool) -> int:
    payload = {
        "session_id_source": ev.session_id_source,
        "question_text": ev.question_text,
        "answer_label": ev.answer_label,
        "answered_at": ev.answered_at,
    }
    anchor = f"{path}:line_{ev.line}:auq"
    if dry_run:
        print(f"  + transcript.askuserquestion_answered  {ev.question_text[:50]}... = {ev.answer_label[:30]}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="transcript.askuserquestion_answered",
                 session_id=session_id, payload=payload, audit_anchor=anchor)
        except Exception as exc:
            print(f"  ! transcript.askuserquestion_answered FAILED: {exc}")
            return 0
    by_kind["transcript.askuserquestion_answered"] += 1
    return 1


def _emit_command(path: Path, ev: 'tparser.CommandInvoked',
                  session_id: str, by_kind: dict, dry_run: bool) -> int:
    payload = {
        "session_id_source": ev.session_id_source,
        "command_name": ev.command_name,
        "invoked_at": ev.invoked_at,
    }
    if ev.args:
        payload["args"] = ev.args
    anchor = f"{path}:line_{ev.line}:command"
    if dry_run:
        args_s = f" {ev.args[:30]}" if ev.args else ""
        print(f"  + transcript.command_invoked        /{ev.command_name}{args_s}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="transcript.command_invoked",
                 session_id=session_id, payload=payload, audit_anchor=anchor)
        except Exception as exc:
            print(f"  ! transcript.command_invoked FAILED: {exc}")
            return 0
    by_kind["transcript.command_invoked"] += 1
    return 1


def _emit_tool_use(path: Path, ev: 'tparser.ToolUseRecorded',
                   session_id: str, by_kind: dict, dry_run: bool) -> int:
    payload = {
        "session_id_source": ev.session_id_source,
        "tool_name": ev.tool_name,
        "invoked_at": ev.invoked_at,
        "outcome": ev.outcome,
    }
    anchor = f"{path}:line_{ev.line}:tool"
    if dry_run:
        # Don't print every tool use — they're thousands
        pass
    else:
        try:
            emit(studio=STUDIO_ID, kind="transcript.tool_use_recorded",
                 session_id=session_id, payload=payload, audit_anchor=anchor)
        except Exception as exc:
            print(f"  ! transcript.tool_use_recorded FAILED: {exc}")
            return 0
    by_kind["transcript.tool_use_recorded"] += 1
    return 1
