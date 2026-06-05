"""SAG Context Visibility Profiles — runtime loader, active-profile
tracking, payload filtering, and command-allowlist evaluation.

Profiles live in backend/sag_profiles.yaml and are loaded at backend
startup. The "default" profile is mandatory; load_profiles() raises if
it is absent.

Profile semantics:
  - visible_fields: allowlist applied to context_updated event payloads.
    Other event types (user_message, claude_response, database_updated,
    profile_changed) pass through unfiltered. "*" disables filtering.
  - allowed_command_types: consulted by Stage 8's command-review flow;
    intersected with the agent's per-tier allowlist. "*" allows all.

Module-level state:
  - _profiles: dict loaded from YAML
  - _active_profile: name of the currently-active profile (defaults to
    "default" at startup; changed via set_active_profile)
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml

DEFAULT_PROFILE_NAME = "default"

_profiles: Dict[str, Dict[str, Any]] = {}
_active_profile: str = DEFAULT_PROFILE_NAME


def load_profiles(yaml_path: Path) -> None:
    """Load profile definitions from the given YAML file. Raises
    FileNotFoundError if the file is missing or RuntimeError if the
    'default' profile is not defined."""
    global _profiles, _active_profile
    if not yaml_path.exists():
        raise FileNotFoundError(f"SAG profiles file not found: {yaml_path}")

    with open(yaml_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    raw = data.get("profiles", {})
    if not isinstance(raw, dict) or DEFAULT_PROFILE_NAME not in raw:
        raise RuntimeError(
            f"SAG profiles file {yaml_path} is missing the mandatory "
            f"'{DEFAULT_PROFILE_NAME}' profile under top-level 'profiles' key"
        )

    _profiles = raw
    # Reset active profile to default on (re)load
    _active_profile = DEFAULT_PROFILE_NAME


def get_active_profile() -> str:
    return _active_profile


def set_active_profile(name: str) -> None:
    """Set the currently-active profile. Raises KeyError if unknown."""
    global _active_profile
    if name not in _profiles:
        raise KeyError(f"unknown profile: {name!r}")
    _active_profile = name


def has_profile(name: str) -> bool:
    return name in _profiles


def list_profiles() -> List[Dict[str, str]]:
    """Return a JSON-serializable list of {name, description} for the UI."""
    return [
        {"name": k, "description": v.get("description", "")}
        for k, v in _profiles.items()
    ]


def get_profile(name: Optional[str]) -> Dict[str, Any]:
    """Resolve a profile by name, falling back to the default. Never raises."""
    key = name or DEFAULT_PROFILE_NAME
    return _profiles.get(key) or _profiles.get(DEFAULT_PROFILE_NAME, {})


def filter_payload(
    profile_name: Optional[str],
    event_type: str,
    payload: Any,
) -> Any:
    """Apply the profile's visible_fields allowlist to an envelope payload.

    Only `context_updated` events have their inner `context` dict filtered;
    every other event_type passes through unchanged. Returns a new dict;
    does not mutate the input. Wildcard '*' visibility is a no-op.
    """
    if event_type != "context_updated":
        return payload
    if not isinstance(payload, dict):
        return payload

    context = payload.get("context")
    if not isinstance(context, dict):
        return payload

    profile = get_profile(profile_name)
    visible: Union[str, List[str]] = profile.get("visible_fields", "*")

    if visible == "*":
        return payload

    visible_set = set(visible)
    filtered_context = {k: v for k, v in context.items() if k in visible_set}
    return {**payload, "context": filtered_context}


def is_command_allowed(
    profile_name: Optional[str],
    command_type: str,
) -> bool:
    """Stage 8 will call this to gate command_proposed events. The active
    profile's allowlist is intersected with the agent's per-tier allowlist
    in the route handler; this function only checks the profile side.

    Wildcard '*' allows everything; missing/empty list denies everything.
    """
    profile = get_profile(profile_name)
    allowed: Union[str, List[str]] = profile.get("allowed_command_types", [])
    if allowed == "*":
        return True
    return command_type in allowed


def is_directive_allowed(
    profile_name: Optional[str],
    directive_type: str,
) -> bool:
    """Stage 10a — blanket gate for /api/agent/ui directives.

    Same semantics as `is_command_allowed`: wildcard '*' allows everything,
    missing/empty list denies everything. The route handler additionally
    consults the runtime tier policy (auto/approve/block) which Stage 10b
    makes user-mutable via the Claude Controls panel.
    """
    profile = get_profile(profile_name)
    allowed: Union[str, List[str]] = profile.get("allowed_ui_directives", [])
    if allowed == "*":
        return True
    return directive_type in allowed
