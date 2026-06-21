"""Declarum emitter — wraps declarum.record_event with extractor metadata defaults.

Every extractor emission carries the same provenance shape:
- source_class = "extracted_declared" (merge-context §9.2 lock — pure-declared only)
- caller_id    = "extractor.<studio>"
- intent_user.audit_anchor = <file:section> or <repo:sha> — provenance pointer
- intent_user.source_class = "extracted_declared" (duplicated for query convenience)
- intent_ai.goal = re-recording declared event for substrate enrichment
- intent_ai.extractor_version = pinned per config

Returns the event dict from record_event.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from declarum import record_event

import config


def emit(
    *,
    studio: str,
    kind: str,
    session_id: str,
    payload: Dict[str, Any],
    audit_anchor: str,
    trace_id: Optional[str] = None,
    target_node: Optional[str] = None,
) -> Dict[str, Any]:
    return record_event(
        str(config.DECLARUM_DB_PATH),
        kind=kind,
        session_id=session_id,
        caller_id=f"extractor.{studio}",
        payload=payload,
        intent_user={
            "audit_anchor": audit_anchor,
            "source_class": "extracted_declared",
        },
        intent_ai={
            "goal": "re-record declared event for substrate enrichment",
            "extractor_version": config.EXTRACTOR_VERSION,
        },
        trace_id=trace_id,
        target_node=target_node,
        source_class="extracted_declared",
    )
