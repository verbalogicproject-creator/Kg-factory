"""SAG authentication primitives.

Stage 3 of SAG implementation. Provides FastAPI dependencies that gate
agent-facing endpoints (and the admin audit endpoint added in Stage 8).

Design notes
------------
* Dependencies read `CollaborationManager` from `request.app.state.collab`.
  main.py wires `app.state.collab = collab` at startup. This keeps
  collaboration.py and main.py decoupled — auth.py never imports either.
* `verify_agent_key` consumes the `X-Agent-Key` request header, looks up
  the matching agent via scrypt verification, touches `last_seen`, and
  returns the resolved `agent_id` (string). 401 on missing or unknown key.
* `verify_admin_key` consumes `X-Admin-Key` and compares against the
  `SAG_ADMIN_KEY` env var. The variable is *required* before any admin
  endpoint can succeed; an empty or unset env var means "admin endpoints
  are locked entirely" — they all 503. Stage 8 wires this dependency.

All paths and identifiers used here are derived from environment / state
so the module is testable and relocatable.
"""

import os
import secrets
from typing import Optional

from fastapi import Header, HTTPException, Request, status

AGENT_KEY_HEADER = "X-Agent-Key"
ADMIN_KEY_HEADER = "X-Admin-Key"

_ADMIN_KEY_ENV_VAR = "SAG_ADMIN_KEY"


def _get_admin_key() -> Optional[str]:
    """Read the configured admin key. Re-read on every call so tests can
    monkeypatch the env var between requests."""
    value = os.getenv(_ADMIN_KEY_ENV_VAR, "")
    return value or None


async def verify_agent_key(
    request: Request,
    x_agent_key: Optional[str] = Header(default=None, alias=AGENT_KEY_HEADER),
) -> str:
    """FastAPI dependency. Resolves X-Agent-Key to an agent_id or raises 401.

    On success, touches the agent's last_seen timestamp and returns the
    agent_id. Endpoints can declare the return type as `str` and receive
    the id via `agent_id: str = Depends(verify_agent_key)`.
    """
    collab = getattr(request.app.state, "collab", None)
    if not x_agent_key:
        if collab is not None:
            collab.write_audit(
                agent_id=None,
                action="auth",
                target=str(request.url.path),
                result="auth_failed",
                result_detail="missing X-Agent-Key header",
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"missing {AGENT_KEY_HEADER} header",
        )
    if collab is None:
        # Defensive: should never happen in a wired app.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="collaboration manager not initialised",
        )
    agent = collab.find_agent_by_api_key(x_agent_key)
    if agent is None:
        collab.write_audit(
            agent_id=None,
            action="auth",
            target=str(request.url.path),
            result="auth_failed",
            result_detail="invalid agent key",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid agent key",
        )
    try:
        collab.update_agent_last_seen(agent["agent_id"])
    except Exception:
        # A failing last_seen update must not 500 the actual request.
        pass
    return agent["agent_id"]


async def verify_admin_key(
    x_admin_key: Optional[str] = Header(default=None, alias=ADMIN_KEY_HEADER),
) -> None:
    """FastAPI dependency for admin-only endpoints (Stage 8 audit). 503 if
    no admin key is configured in the environment; 401 on mismatch."""
    expected = _get_admin_key()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{_ADMIN_KEY_ENV_VAR} not configured",
        )
    if not x_admin_key or not secrets.compare_digest(x_admin_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid admin key",
        )
