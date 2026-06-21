"""Transcript path allowlist — Stage 1 lock (merge-context §9.2).

Claude Code encodes project paths in `.claude/projects/` by replacing both
`/` AND `.` with `-`. The encoding is lossy (cannot distinguish original `.`
from original `-`), so the correct comparison is: ENCODE the allowlist paths
and check encoded-prefix match against the dirname.

Limitation accepted for v0.1: a sibling repo whose name happens to look like
"<allowlisted>-<suffix>" would false-positive-match. The architect's current
3 allowlisted roots have no such siblings, so this is acceptable.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator, Optional

import config


def encode_path(path: str) -> str:
    """Mirror Claude Code's path encoding: '/x/y.z/k-l' → '-x-y-z-k-l'."""
    return path.replace("/", "-").replace(".", "-")


def is_project_dirname_allowed(dirname: str) -> bool:
    """Check if an encoded Claude Code project dirname is allowlisted.

    Allowed iff the dirname equals some encoded(allowlist_path) OR starts
    with encoded(allowlist_path) + '-' (subpath).
    """
    for allow in config.TRANSCRIPT_ALLOWLIST:
        enc = encode_path(allow)
        if dirname == enc or dirname.startswith(enc + "-"):
            return True
    return False


def best_decoded_path(dirname: str) -> Optional[str]:
    """Return the allowlisted root whose encoding prefixes this dirname.

    None if dirname is not allowlisted. Used for audit_anchor + reporting.
    """
    for allow in config.TRANSCRIPT_ALLOWLIST:
        enc = encode_path(allow)
        if dirname == enc or dirname.startswith(enc + "-"):
            return allow
    return None


def allowed_project_dirs(root: Path) -> Iterator[Path]:
    """Yield project subdirectories under `root` that pass the allowlist."""
    if not root.exists():
        return
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        if is_project_dirname_allowed(child.name):
            yield child
