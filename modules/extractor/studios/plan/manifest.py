"""plan.* studio — 3 kinds.

Source: markdown files under config.PLAN_SOURCE_ROOTS.
Declaration markers detected: LOCKED, DECIDED, RECOMMENDED, AUTHORITY, STATUS.
"""
from __future__ import annotations

STUDIO_ID = "plan"

PLAN_KINDS = [
    {
        "kind": "plan.section_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":    {"type": "string", "required": True},
            "section_path": {"type": "string", "required": True},
            "heading":      {"type": "string", "required": True},
            "body_excerpt": {"type": "string", "required": True},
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
        "kind": "plan.decision_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":      {"type": "string", "required": True},
            "section_path":   {"type": "string", "required": True},
            "decision_text":  {"type": "string", "required": True},
            "marker_pattern": {
                "type": "enum",
                "values": ["LOCKED", "DECIDED", "RECOMMENDED", "AUTHORITY", "STATUS"],
                "required": True,
            },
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
        "kind": "plan.open_question_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":     {"type": "string", "required": True},
            "section_path":  {"type": "string", "required": True},
            "question_text": {"type": "string", "required": True},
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
