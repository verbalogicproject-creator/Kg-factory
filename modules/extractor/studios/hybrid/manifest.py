"""hybrid.* studio — 5 kinds for substrate-native mining of hybrid-md-yaml docs.

Per methodology at docs/methodology/hybrid-md-yaml-documentation-methodology.md.
Files with frontmatter `doc_format: hybrid-md-yaml/1.0` become substrate-addressable
via these kinds. Parser implementation deferred to extractor v0.2; manifest
registration ships in v0.1.2 so the catalog contract is live.
"""
from __future__ import annotations

STUDIO_ID = "hybrid"

HYBRID_KINDS = [
    {
        "kind": "hybrid.doc_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":  {"type": "string", "required": True},
            "doc_format": {"type": "string", "required": True},
            "doc_kind":   {"type": "string", "required": False},
            "title":      {"type": "string", "required": True},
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
        "kind": "hybrid.task_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":      {"type": "string", "required": True},
            "task_id":        {"type": "string", "required": True},
            "title":          {"type": "string", "required": True},
            "priority":       {"type": "string", "required": False},
            "status":         {"type": "string", "required": False},
            "votes":          {"type": "number", "required": False},
            "estimated_loc":  {"type": "string", "required": False},
            "estimated_time": {"type": "string", "required": False},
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
        "kind": "hybrid.lock_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":  {"type": "string", "required": True},
            "section":    {"type": "string", "required": True},
            "lock_key":   {"type": "string", "required": True},
            "lock_value": {"type": "string", "required": True},
            "locked_at":  {"type": "string", "required": False},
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
        "kind": "hybrid.sequence_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":   {"type": "string", "required": True},
            "stage_name":  {"type": "string", "required": True},
            "stage_order": {"type": "number", "required": True},
            "items":       {"type": "list",   "required": True},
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
        "kind": "hybrid.stop_condition_declared",
        "schema_version": "1.0",
        "payload_schema": {
            "file_path":      {"type": "string", "required": True},
            "condition_text": {"type": "string", "required": True},
            "verifiable_by":  {"type": "string", "required": False},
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
