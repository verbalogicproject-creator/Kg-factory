"""Extractor configuration — paths, allowlist, defaults.

All overrides via env vars; no config file in v0.1.
Constants here are the single source of truth — do not duplicate in studios/.
"""
from __future__ import annotations

import os
from pathlib import Path

# Substrate (where extracted events land)
DECLARUM_DB_PATH = Path(os.environ.get(
    "DECLARUM_DB_PATH",
    "/data/data/com.termux/files/home/glassbox-os/.glassbox/events.db",
))

# Extractor's own state DB (separate per merge-context §9.3)
EXTRACTOR_STATE_DB = Path(os.environ.get(
    "EXTRACTOR_STATE_DB",
    "/data/data/com.termux/files/home/glassbox-os/.glassbox/extractor-state.db",
))

# Transcript allowlist — Stage 1 locked decision (merge-context §9.2)
# Only transcripts from projects whose path is prefixed by one of these are extracted.
TRANSCRIPT_ALLOWLIST = (
    "/data/data/com.termux/files/home/kg-factory",
    "/data/data/com.termux/files/home/eyal-stack",
    "/data/data/com.termux/files/home/glassbox-os",
)

# Source roots scanned per studio (Stages B-E)
PLAN_SOURCE_ROOTS = (
    "/data/data/com.termux/files/home/kg-factory/docs/plans",
    "/data/data/com.termux/files/home/eyal-stack",
)
# Dirs that contain noise (node_modules, build outputs, sibling case-study apps
# whose handoffs are caught by the handoff studio's own globs anyway).
# Skipped during recursive scans.
PLAN_EXCLUDE_DIRS = (
    "node_modules", ".git", "dist", "build", ".next", "__pycache__",
    ".cache", ".cascade", "case-studies", "_pending", ".venv", "venv",
)
HANDOFF_SOURCE_GLOBS = (
    "/data/data/com.termux/files/home/eyal-stack/session-handoff-*.md",
    "/data/data/com.termux/files/home/eyal-stack/session-handoff-*.yaml",
    "/data/data/com.termux/files/home/eyal-stack/merge-context-*.md",
)
GIT_REPO_ROOTS = (
    "/data/data/com.termux/files/home/kg-factory",
    "/data/data/com.termux/files/home/glassbox-os",
)
TRANSCRIPT_ROOT = Path("/data/data/com.termux/files/home/.claude/projects")

# Substrate conventions
SCHEMA_VERSION = "1.0"
EXTRACTOR_VERSION = "0.1.0"

# session_id prefix for extractor-emitted events
EXTRACTOR_SESSION_PREFIX = "extractor"
