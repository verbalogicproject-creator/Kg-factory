"""Transcript path allowlist — Stage 1 lock (merge-context §9.2).

A project is allowed iff its decoded path starts with any allowlisted prefix.
Used only by the transcript studio (Stage E). Other studios scan explicit roots.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import config


def is_project_allowed(project_path: str) -> bool:
    p = str(Path(project_path).resolve())
    return any(p.startswith(prefix) for prefix in config.TRANSCRIPT_ALLOWLIST)


def decode_claude_project_dirname(dirname: str) -> str:
    """Claude Code encodes project paths as -data-data-com-...-foo.

    Reverse the encoding by replacing '-' with '/'. Returns the decoded path.
    Not perfect for paths that legitimately contain '-' but good enough for
    allowlist matching against the 3 substrate-architecture roots.
    """
    return "/" + dirname.lstrip("-").replace("-", "/")


def allowed_project_dirs(root: Path) -> Iterable[Path]:
    if not root.exists():
        return
    for child in root.iterdir():
        if not child.is_dir():
            continue
        decoded = decode_claude_project_dirname(child.name)
        if is_project_allowed(decoded):
            yield child
