"""Pure parser for Claude Code transcript JSONL — no I/O orchestration.

Yields three event types per session:
- AskUserQuestionAnswered: one per (question, answer) pair
- CommandInvoked: one per <command-name>X</command-name> in user text
- ToolUseRecorded: one per tool_use block, outcome correlated via tool_use_id

All emissions skip-on-parse-error rather than raise — transcripts are
externally produced and can have malformed entries.
"""
from __future__ import annotations

import json
import re
from typing import Iterator, NamedTuple, Optional, Tuple


# Matches '<command-name>Xxx</command-name>' in user-message text bodies.
COMMAND_NAME_PATTERN = re.compile(r"<command-name>([^<]+)</command-name>")
COMMAND_ARGS_PATTERN = re.compile(r"<command-args>([^<]*)</command-args>")

# Matches the AUQ tool-result preamble that AskUserQuestion produces.
AUQ_PREAMBLE = "User has answered your questions:"
# Inside the AUQ string: 'Question text'='Answer label'
AUQ_PAIR = re.compile(r"\"([^\"]+)\"=\"([^\"]+)\"")

VALUE_MAX_CHARS = 2000


class AskUserQuestionAnswered(NamedTuple):
    session_id_source: str
    question_text: str
    answer_label: str
    answered_at: str
    line: int


class CommandInvoked(NamedTuple):
    session_id_source: str
    command_name: str
    args: Optional[str]
    invoked_at: str
    line: int


class ToolUseRecorded(NamedTuple):
    session_id_source: str
    tool_name: str
    invoked_at: str
    outcome: str  # "ok" or "error"
    line: int


def _text_from_content(content) -> str:
    """Flatten a message content (string OR list of blocks) into plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        chunks = []
        for b in content:
            if isinstance(b, dict) and b.get("type") == "text":
                chunks.append(b.get("text", ""))
        return "\n".join(chunks)
    return ""


def _iter_entries(jsonl_path: str) -> Iterator[Tuple[int, dict]]:
    """Yield (line_number_1_indexed, parsed_entry) — skip malformed lines."""
    try:
        with open(jsonl_path, "r", encoding="utf-8", errors="replace") as fh:
            for i, raw in enumerate(fh, start=1):
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    yield i, json.loads(raw)
                except json.JSONDecodeError:
                    continue
    except (OSError, IOError):
        return


def _session_id_from_entry(entry: dict, fallback: str) -> str:
    return entry.get("sessionId") or entry.get("session_id") or fallback


def _outcome_map(jsonl_path: str) -> dict:
    """First pass — build {tool_use_id: 'ok' | 'error'} from tool_results."""
    out: dict[str, str] = {}
    for _, entry in _iter_entries(jsonl_path):
        msg = entry.get("message") or {}
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for b in content:
            if isinstance(b, dict) and b.get("type") == "tool_result":
                tid = b.get("tool_use_id")
                if tid:
                    out[tid] = "error" if b.get("is_error") else "ok"
    return out


def parse_transcript(jsonl_path: str, fallback_session_id: str) -> Iterator[object]:
    """Yield NamedTuple events from one transcript JSONL."""
    outcomes = _outcome_map(jsonl_path)

    for line_no, entry in _iter_entries(jsonl_path):
        timestamp = entry.get("timestamp") or ""
        msg = entry.get("message") or {}
        role = msg.get("role")
        sid = _session_id_from_entry(entry, fallback_session_id)

        if role == "user":
            yield from _emit_from_user(msg, sid, timestamp, line_no)
        elif role == "assistant":
            yield from _emit_from_assistant(msg, sid, timestamp, line_no, outcomes)


def _emit_from_user(msg: dict, sid: str, ts: str, line_no: int) -> Iterator[object]:
    content = msg.get("content")
    # Detect slash commands inside user-typed text
    text = _text_from_content(content)
    for cmd_match in COMMAND_NAME_PATTERN.finditer(text):
        # Find optional <command-args> after this command-name on the same block
        rest = text[cmd_match.end():]
        args_m = COMMAND_ARGS_PATTERN.search(rest)
        args = args_m.group(1).strip() if args_m else None
        yield CommandInvoked(
            session_id_source=sid,
            command_name=cmd_match.group(1).strip()[:200],
            args=args[:VALUE_MAX_CHARS] if args else None,
            invoked_at=ts,
            line=line_no,
        )

    # Detect AskUserQuestion answers inside tool_result blocks
    if isinstance(content, list):
        for b in content:
            if not (isinstance(b, dict) and b.get("type") == "tool_result"):
                continue
            tool_content = b.get("content")
            if isinstance(tool_content, list):
                # AUQ result is usually a single text block
                for sub in tool_content:
                    if isinstance(sub, dict) and sub.get("type") == "text":
                        yield from _emit_auq_pairs(sub.get("text", ""), sid, ts, line_no)
            elif isinstance(tool_content, str):
                yield from _emit_auq_pairs(tool_content, sid, ts, line_no)


def _emit_auq_pairs(text: str, sid: str, ts: str, line_no: int) -> Iterator[object]:
    if AUQ_PREAMBLE not in text:
        return
    # Capture all "question"="answer" pairs in the AUQ result text
    for q, a in AUQ_PAIR.findall(text):
        yield AskUserQuestionAnswered(
            session_id_source=sid,
            question_text=q[:VALUE_MAX_CHARS],
            answer_label=a[:VALUE_MAX_CHARS],
            answered_at=ts,
            line=line_no,
        )


def _emit_from_assistant(
    msg: dict, sid: str, ts: str, line_no: int, outcomes: dict
) -> Iterator[object]:
    content = msg.get("content")
    if not isinstance(content, list):
        return
    for b in content:
        if isinstance(b, dict) and b.get("type") == "tool_use":
            tid = b.get("id", "")
            yield ToolUseRecorded(
                session_id_source=sid,
                tool_name=b.get("name", "?")[:200],
                invoked_at=ts,
                outcome=outcomes.get(tid, "ok"),
                line=line_no,
            )
