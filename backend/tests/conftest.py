"""Pytest fixtures for the SAG backend test suite.

The order of operations here matters: DATABASE_PATH must be set in the
environment BEFORE any backend module is imported, because database.py
reads os.getenv('DATABASE_PATH') at module import time (database.py:14).
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

_TMP_DIR = tempfile.mkdtemp(prefix="sag-test-")
_TMP_DB_PATH = Path(_TMP_DIR) / "test-kg.db"

# IMPORTANT: set DATABASE_PATH and sys.path BEFORE any backend module is
# imported, because database.py reads os.getenv('DATABASE_PATH') at
# module import time and caches it for the lifetime of the process.
os.environ["DATABASE_PATH"] = str(_TMP_DB_PATH)
sys.path.insert(0, str(BACKEND_DIR))

_SEED_DB = BACKEND_DIR / "master-kg.db"
if _SEED_DB.exists():
    shutil.copy(_SEED_DB, _TMP_DB_PATH)
else:
    _TMP_DB_PATH.touch()
    # SAG removed the tracked master-kg.db seed; bootstrap the graph
    # schema directly so /api/stats and friends don't 500 on a fresh DB.
    from database import init_graph_schema  # noqa: E402
    init_graph_schema(str(_TMP_DB_PATH))

# The seed DB may have been written-to by a real backend session (Stage 1
# bootstrap leaves a claude-legacy row in agent_registry on first launch).
# Clear that table on the test copy so the conftest startup hook re-runs
# the bootstrap path and a fresh key file lands at the redirected
# BACKEND_DIR. Without this, every test that depends on the bootstrap
# key fixture would skip.
import sqlite3 as _sq

_seed_conn = _sq.connect(str(_TMP_DB_PATH))
_seed_cur = _seed_conn.cursor()
_seed_cur.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name='agent_registry'"
)
if _seed_cur.fetchone():
    _seed_cur.execute("DELETE FROM agent_registry")
    _seed_conn.commit()
_seed_conn.close()

# Redirect the SAG bootstrap key file out of the real backend dir BEFORE
# main is imported (the startup hook may write a key file on first launch
# against the seeded temp DB).
import collaboration  # noqa: E402

collaboration.BACKEND_DIR = Path(_TMP_DIR)

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    """Session-scoped TestClient wrapping the FastAPI app against a temp DB."""
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def tmp_db_path():
    """Path to the seeded temp DB used for the session."""
    return _TMP_DB_PATH


@pytest.fixture(scope="session")
def bootstrap_key(client):
    """Plaintext bootstrap key created by the startup hook against the
    redirected temp BACKEND_DIR. Depends on `client` so the startup
    hook has definitely run before this fixture is consumed.
    """
    key_path = Path(_TMP_DIR) / collaboration.BOOTSTRAP_KEY_FILENAME
    if not key_path.exists():
        pytest.skip(f"bootstrap key not present at {key_path}")
    return key_path.read_text(encoding="utf-8").strip()


@pytest.fixture
def agent_headers(bootstrap_key):
    """Request headers carrying the bootstrap agent key."""
    return {"X-Agent-Key": bootstrap_key}
