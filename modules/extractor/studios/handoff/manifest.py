"""handoff.* studio — 3 kinds.

Source: markdown + YAML files matching config.HANDOFF_SOURCE_GLOBS.
The YAML handoffs carry the highest signal density — every leaf string is a
declared intent slot.
"""
from __future__ import annotations

STUDIO_ID = "handoff"

HANDOFF_KINDS = [
    {
        "kind": "handoff.created",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":  {"type": "string", "required": True},
            "written_at": {"type": "string", "required": True},
            "written_by": {"type": "string", "required": True},
            "for_target": {"type": "string", "required": True},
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
        "kind": "handoff.intent_slot_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path": {"type": "string", "required": True},
            "section":   {"type": "string", "required": True},
            "slot_path": {"type": "string", "required": True},
            "value":     {"type": "string", "required": True},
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
        "kind": "handoff.locked_decision_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":     {"type": "string", "required": True},
            "section":       {"type": "string", "required": True},
            "locked_at":     {"type": "string", "required": True},
            "decision_text": {"type": "string", "required": True},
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
