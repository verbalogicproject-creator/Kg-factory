#!/usr/bin/env python3
"""Register a new SAG agent.

Usage:
    python backend/admin_register_agent.py \\
        --name "Claude Sonnet 4.6" \\
        --tier propose_only \\
        --commands add_node,add_edge,update_node

Optional:
    --agent-id   Explicit agent id. If omitted, derived from --name by
                 lowercasing, replacing whitespace with hyphens, and
                 stripping anything that is not alphanumeric or hyphen.
    --db-path    Override DATABASE_PATH for this invocation.

The plaintext API key is printed ONCE to stdout. Only its scrypt hash is
stored in the agent_registry table. The key cannot be retrieved later —
re-run this script to rotate.

All paths and identifiers resolve from the current process environment
and module constants (see collaboration.py) so this script can be moved
or re-rooted without edits.
"""

import argparse
import os
import re
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from collaboration import (  # noqa: E402
    CollaborationManager,
    SAG_PERMISSION_TIERS,
)


_SLUG_STRIP_RE = re.compile(r"[^a-z0-9-]+")
_SLUG_WHITESPACE_RE = re.compile(r"\s+")


def slugify(name: str) -> str:
    """Derive an agent_id from a human display name.

    'Claude Sonnet 4.6' -> 'claude-sonnet-46'
    'gemini  2.5 Pro' -> 'gemini-25-pro'
    '   '   -> '' (caller must validate non-empty)
    """
    lowered = name.strip().lower()
    hyphenated = _SLUG_WHITESPACE_RE.sub("-", lowered)
    return _SLUG_STRIP_RE.sub("", hyphenated)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Register a SAG agent and print its API key.",
    )
    parser.add_argument(
        "--name",
        required=True,
        help="Human display name. Used to derive --agent-id if absent.",
    )
    parser.add_argument(
        "--tier",
        required=True,
        choices=SAG_PERMISSION_TIERS,
        help=f"Permission tier. One of {SAG_PERMISSION_TIERS}.",
    )
    parser.add_argument(
        "--commands",
        default="",
        help=(
            "Comma-separated list of allowed command_type values. "
            "Empty string means 'no command mutations permitted'."
        ),
    )
    parser.add_argument(
        "--agent-id",
        default=None,
        help="Explicit agent id. Defaults to a slug derived from --name.",
    )
    parser.add_argument(
        "--db-path",
        default=os.getenv("DATABASE_PATH"),
        help="SQLite DB path. Defaults to $DATABASE_PATH.",
    )

    args = parser.parse_args(argv)

    if not args.db_path:
        print(
            "error: --db-path or $DATABASE_PATH must be set",
            file=sys.stderr,
        )
        return 2

    agent_id = args.agent_id or slugify(args.name)
    if not agent_id:
        print(
            "error: agent_id derived from --name is empty; pass --agent-id",
            file=sys.stderr,
        )
        return 2

    commands = [c.strip() for c in args.commands.split(",") if c.strip()]

    collab = CollaborationManager(args.db_path)
    # Defensive: ensure SAG tables exist even if the backend has never run.
    collab._ensure_sag_tables()

    try:
        plaintext_key = collab.register_agent(
            agent_id=agent_id,
            display_name=args.name,
            permission_tier=args.tier,
            allowed_command_types=commands,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print()
    print(f"Registered agent: {agent_id}")
    print(f"  Display name:  {args.name}")
    print(f"  Tier:          {args.tier}")
    print(f"  Allowed cmds:  {commands or '(none)'}")
    print()
    print("API key (shown once — store securely, set as X-Agent-Key header):")
    print(plaintext_key)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
