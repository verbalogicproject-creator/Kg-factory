"""transcript.* studio — 3 kinds (only explicit user/system declarations; never inferred).

Source: ~/.claude/projects/**/*.jsonl, allowlist-gated.
"""
from __future__ import annotations

STUDIO_ID = "transcript"

TRANSCRIPT_KINDS = [
    {
        "kind": "transcript.askuserquestion_answered",
        "schema_version": "1.0",
        "payload_schema": {
            "session_id_source": {"type": "string", "required": True},
            "question_text":     {"type": "string", "required": True},
            "answer_label":      {"type": "string", "required": True},
            "answered_at":       {"type": "string", "required": True},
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
        "kind": "transcript.command_invoked",
        "schema_version": "1.0",
        "payload_schema": {
            "session_id_source": {"type": "string", "required": True},
            "command_name":      {"type": "string", "required": True},
            "args":              {"type": "string", "required": False},
            "invoked_at":        {"type": "string", "required": True},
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
        "kind": "transcript.tool_use_recorded",
        "schema_version": "1.0",
        "payload_schema": {
            "session_id_source": {"type": "string", "required": True},
            "tool_name":         {"type": "string", "required": True},
            "invoked_at":        {"type": "string", "required": True},
            "outcome":           {"type": "enum", "values": ["ok", "error"], "required": True},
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
