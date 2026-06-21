"""Pure parser for git log — no I/O orchestration beyond the git subprocess.

Yields Commit records and detects Conventional Commit type/scope/summary.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Iterator, NamedTuple, Optional, Tuple

CONVENTIONAL_TYPES = (
    "feat", "fix", "chore", "docs", "refactor", "test",
    "build", "ci", "perf", "style", "revert",
)

CONVENTIONAL_COMMIT = re.compile(
    r"^(feat|fix|chore|docs|refactor|test|build|ci|perf|style|revert)"
    r"(?:\(([^)]+)\))?:\s*(.+?)\s*$",
)

BODY_MAX_CHARS = 2000
SUBJECT_MAX_CHARS = 500


class Commit(NamedTuple):
    sha: str
    author: str
    committed_at: str  # ISO 8601
    subject: str
    body: str


def head_sha(repo_root: Path) -> Optional[str]:
    """Return HEAD sha or None if not a git repo / git unavailable."""
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True,
        )
        return result.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def parse_git_log(repo_root: Path, since_sha: Optional[str] = None) -> Iterator[Commit]:
    """Yield Commit records via `git log`.

    since_sha=None → all commits (initial run).
    since_sha=<sha> → only commits after that sha (incremental).
    NUL-separated record + tab-separated fields prevents subject/body
    collisions with newlines.
    """
    rev_range = f"{since_sha}..HEAD" if since_sha else "HEAD"
    pretty = "%H%x09%an%x09%aI%x09%s%x09%b%x00"
    cmd = [
        "git", "-C", str(repo_root),
        "log", rev_range,
        f"--pretty=format:{pretty}",
        "--no-merges",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError:
        return

    for chunk in result.stdout.split("\0"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = chunk.split("\t", 4)
        if len(parts) != 5:
            continue
        sha, author, iso, subject, body = parts
        yield Commit(
            sha=sha,
            author=author.strip(),
            committed_at=iso.strip(),
            subject=subject.strip()[:SUBJECT_MAX_CHARS],
            body=body.strip()[:BODY_MAX_CHARS],
        )


def detect_conventional(subject: str) -> Optional[Tuple[str, Optional[str], str]]:
    """Return (type, scope, summary) if subject is a Conventional Commit; else None."""
    m = CONVENTIONAL_COMMIT.match(subject)
    if not m:
        return None
    return (m.group(1), m.group(2), m.group(3).strip())
