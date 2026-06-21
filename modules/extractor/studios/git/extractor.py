"""git studio orchestrator — walks GIT_REPO_ROOTS, runs git log,
emits commit_authored + conventional_commit_marker per commit.
Idempotent via per-repo HEAD-sha tracking + incremental git log range.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

import config
from core import state
from core.emitter import emit

from . import parser as git_parser
from .manifest import STUDIO_ID


def _iter_repo_roots() -> Iterator[Path]:
    for root in config.GIT_REPO_ROOTS:
        p = Path(root)
        if not p.exists():
            continue
        if not (p / ".git").exists():
            continue
        yield p


def _session_id_for(repo: Path) -> str:
    return f"{config.EXTRACTOR_SESSION_PREFIX}-{STUDIO_ID}-{repo.name}"


def run(dry_run: bool = False, limit_files: int | None = None) -> dict:
    state.init_state_db(config.EXTRACTOR_STATE_DB)

    repos_total = 0
    repos_processed = 0
    repos_skipped = 0
    events_total = 0
    by_kind = {"git.commit_authored": 0, "git.conventional_commit_marker": 0}
    by_marker: dict[str, int] = {}

    for repo in _iter_repo_roots():
        repos_total += 1
        if limit_files is not None and repos_processed >= limit_files:
            repos_skipped += 1
            continue

        current_head = git_parser.head_sha(repo)
        if current_head is None:
            print(f"  ! could not read HEAD for {repo}; skipping")
            repos_skipped += 1
            continue

        last_sha = state.get_last_sha(config.EXTRACTOR_STATE_DB, str(repo), STUDIO_ID)
        if last_sha == current_head and not dry_run:
            repos_skipped += 1
            continue

        # For incremental runs: only emit commits after last_sha.
        # For dry-run: ignore last_sha so the preview shows everything (clean state).
        since = None if (dry_run or last_sha is None) else last_sha
        commits = list(git_parser.parse_git_log(repo, since_sha=since))

        session_id = _session_id_for(repo)
        events_for_repo = 0

        for commit in commits:
            events_for_repo += _emit_commit(repo, commit, session_id, by_kind, dry_run)
            conv = git_parser.detect_conventional(commit.subject)
            if conv:
                events_for_repo += _emit_conventional(
                    repo, commit, conv, session_id, by_kind, by_marker, dry_run,
                )

        if not dry_run:
            state.mark_processed(
                config.EXTRACTOR_STATE_DB, str(repo), STUDIO_ID, current_head, events_for_repo,
            )
        repos_processed += 1
        events_total += events_for_repo
        prefix = "[dry-run]" if dry_run else "[git]"
        print(f"{prefix} {repo.name:30s} commits={len(commits):4d}  events={events_for_repo}")

    return {
        "files_total": repos_total,
        "files_processed": repos_processed,
        "files_skipped": repos_skipped,
        "events_emitted": events_total,
        "by_kind": by_kind,
        "by_marker": by_marker,
        "dry_run": dry_run,
    }


def _emit_commit(repo: Path, commit, session_id: str, by_kind: dict, dry_run: bool) -> int:
    payload = {
        "sha": commit.sha,
        "author": commit.author,
        "subject": commit.subject,
        "body": commit.body,
        "repo": repo.name,
        "committed_at": commit.committed_at,
    }
    # body is optional per schema; if empty, omit so payload validator is happy
    if not payload["body"]:
        payload.pop("body")
    anchor = f"{repo}:sha:{commit.sha[:12]}"
    if dry_run:
        print(f"  + git.commit_authored             {commit.sha[:8]}  {commit.subject[:70]}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="git.commit_authored",
                 session_id=session_id, payload=payload, audit_anchor=anchor,
                 target_node=f"git:{repo.name}:sha:{commit.sha}")
        except Exception as exc:
            print(f"  ! git.commit_authored FAILED for {commit.sha[:8]}: {exc}")
            return 0
    by_kind["git.commit_authored"] += 1
    return 1


def _emit_conventional(repo: Path, commit, conv, session_id: str,
                       by_kind: dict, by_marker: dict, dry_run: bool) -> int:
    ctype, scope, summary = conv
    payload = {
        "sha": commit.sha,
        "type": ctype,
        "summary": summary,
    }
    if scope:
        payload["scope"] = scope
    anchor = f"{repo}:sha:{commit.sha[:12]}:conventional"
    if dry_run:
        scope_s = f"({scope})" if scope else ""
        print(f"  + git.conventional_commit_marker  {commit.sha[:8]}  [{ctype}{scope_s}] {summary[:50]}")
    else:
        try:
            emit(studio=STUDIO_ID, kind="git.conventional_commit_marker",
                 session_id=session_id, payload=payload, audit_anchor=anchor,
                 target_node=f"git:{repo.name}:sha:{commit.sha}")
        except Exception as exc:
            print(f"  ! git.conventional_commit_marker FAILED for {commit.sha[:8]}: {exc}")
            return 0
    by_kind["git.conventional_commit_marker"] += 1
    by_marker[ctype] = by_marker.get(ctype, 0) + 1
    return 1
