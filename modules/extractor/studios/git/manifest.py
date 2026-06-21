"""git.* studio — 2 kinds (pure-declared only; commit_intent would require inference).

Source: `git log` against allowlisted repo roots (config.GIT_REPO_ROOTS).
"""
from __future__ import annotations

STUDIO_ID = "git"

GIT_KINDS = [
    {
        "kind": "git.commit_authored",
        "schema_version": "1.0",
        "payload_schema": {
            "sha":          {"type": "string", "required": True},
            "author":       {"type": "string", "required": True},
            "subject":      {"type": "string", "required": True},
            "body":         {"type": "string", "required": False},
            "repo":         {"type": "string", "required": True},
            "committed_at": {"type": "string", "required": True},
        },
        "intent_user_schema": {
            "audit_anchor": {"type": "string", "required": True},
            "source_class": {"type": "string", "required": True},
        },
        "intent_ai_schema": {
            "goal":              {"type": "string", "required": True},
            "extractor_version": {"type": "string", "required": True},
        },
        "owner_studio": STUDIO_ID,
    },
    {
        "kind": "git.conventional_commit_marker",
        "schema_version": "1.0",
        "payload_schema": {
            "sha":     {"type": "string", "required": True},
            "type":    {
                "type": "enum",
                "values": ["feat", "fix", "chore", "docs", "refactor", "test",
                           "build", "ci", "perf", "style", "revert"],
                "required": True,
            },
            "scope":   {"type": "string", "required": False},
            "summary": {"type": "string", "required": True},
        },
        "intent_user_schema": {
            "audit_anchor": {"type": "string", "required": True},
            "source_class": {"type": "string", "required": True},
        },
        "intent_ai_schema": {
            "goal":              {"type": "string", "required": True},
            "extractor_version": {"type": "string", "required": True},
        },
        "owner_studio": STUDIO_ID,
    },
]
