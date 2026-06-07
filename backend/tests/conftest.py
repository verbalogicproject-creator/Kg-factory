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


# ════════════════════════════════════════════════════════════════════
# Commit 2 additions — Postgres + embedding + backend_mode scaffold
# (kept additive so the 139 SAG tests above remain green)
# ════════════════════════════════════════════════════════════════════

import hashlib  # noqa: E402
import json  # noqa: E402

_PG_HOST = os.getenv("PG_TEST_HOST", "127.0.0.1")
_PG_PORT = int(os.getenv("PG_TEST_PORT", "5433"))
_PG_USER = os.getenv("PG_TEST_USER", "postgres")
_PG_ADMIN_DB = "postgres"
_PG_ADMIN_URL = f"postgresql://{_PG_USER}@{_PG_HOST}:{_PG_PORT}/{_PG_ADMIN_DB}"


@pytest.fixture(scope="session")
def monkeysession():
    """Session-scoped MonkeyPatch. The built-in `monkeypatch` is function-
    scoped which would tear down our patches before downstream fixtures
    finish using them.
    """
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


@pytest.fixture(scope="session", autouse=True)
def _pin_backend_to_sqlite_for_tests(monkeysession):
    """Commit 14: production default flipped to 'postgres', but the test
    suite is overwhelmingly written against the SQLite tmp DB. Pin the
    backend explicitly so a missing KG_PERSISTENCE_BACKEND env doesn't
    silently route tests at a Postgres DB that may have a different
    schema state.

    The parametrized `backend_mode` fixture still overrides this for
    tests that opt into postgres/dual via its parametrize.
    """
    monkeysession.setenv("KG_PERSISTENCE_BACKEND", "sqlite")
    yield


def _postgres_available() -> tuple[bool, str]:
    """Return (ok, diagnostic). Does NOT raise — call from skip checks."""
    try:
        import psycopg  # type: ignore
    except ImportError as e:
        return False, f"psycopg not installed: {e}"
    try:
        conn = psycopg.connect(_PG_ADMIN_URL, connect_timeout=2)
        conn.close()
        return True, "ok"
    except Exception as e:
        return False, (
            f"Postgres unreachable at {_PG_HOST}:{_PG_PORT} ({e.__class__.__name__}). "
            f"Start the Ubuntu chroot cluster — see docs/plans/termux-postgres-install.md."
        )


@pytest.fixture(scope="session")
def tmp_postgres():
    """Provision a fresh per-session Postgres database with the pgvector
    extension preloaded. Skips the test if Postgres isn't reachable on
    127.0.0.1:5433 (Ubuntu proot-distro target from PREREQ-B).

    Yields a `postgresql://...` URL safe to pass into psycopg/SQLAlchemy.

    Cleanup: drops the test database on session teardown.
    """
    ok, diag = _postgres_available()
    if not ok:
        pytest.skip(diag)

    import psycopg  # noqa: E402

    # Per-session unique DB name (avoid collision with concurrent pytest
    # sessions on the same cluster — e.g. CI matrix or watch-mode reruns).
    test_dbname = f"kgf_test_pytest_{os.getpid()}"

    admin = psycopg.connect(_PG_ADMIN_URL, autocommit=True)
    try:
        with admin.cursor() as cur:
            # Defensive: drop if a previous session leaked it.
            cur.execute(f'DROP DATABASE IF EXISTS "{test_dbname}";')
            cur.execute(f'CREATE DATABASE "{test_dbname}";')
    finally:
        admin.close()

    test_url = f"postgresql://{_PG_USER}@{_PG_HOST}:{_PG_PORT}/{test_dbname}"

    # Load pgvector on the fresh DB. CREATE EXTENSION must run in the
    # target database; not in postgres-admin.
    conn = psycopg.connect(test_url, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    finally:
        conn.close()

    yield test_url

    # Teardown — drop the test DB. Skip on failure (a leftover DB is
    # less harmful than masking a real teardown bug).
    try:
        admin = psycopg.connect(_PG_ADMIN_URL, autocommit=True)
        with admin.cursor() as cur:
            cur.execute(f'DROP DATABASE IF EXISTS "{test_dbname}";')
        admin.close()
    except Exception:
        pass


# Disk cache for the embed_provider_stub — shared across pytest sessions.
# Keyed by sha256(text); ONNX MiniLM is deterministic so cross-session hits
# are bit-exact reusable.
_EMBED_CACHE_DIR = Path.home() / ".cache" / "kg-factory"
_EMBED_CACHE_FILE = _EMBED_CACHE_DIR / "minilm-embed-cache.json"


@pytest.fixture(scope="session")
def embed_provider_stub(monkeysession):
    """Real ONNX MiniLM with session-scoped model load + disk-backed cache.

    - First time a text is embedded this session: ONNX inference, ~50ms.
    - Repeat in same session: dict lookup, microseconds.
    - Across sessions: disk cache hits, no inference needed.

    Skips if the ONNX MiniLM model files aren't on disk (no fallback to
    HashEmbeddingProvider — tests that opt into this fixture want real
    embedding semantics; if you want noise, use a different fixture).

    Monkeypatches `provider_router.get_embedding_provider()` to return
    a thin wrapper that intercepts `embed()` for caching.
    """
    try:
        import provider_router  # noqa: E402
    except ImportError as e:
        pytest.skip(f"provider_router import failed: {e}")

    # Find an OnnxEmbeddingProvider already in the registry (built by
    # provider_router.build_embedding_providers() at module load).
    providers = provider_router.embedding_providers()
    onnx_provider = next(
        (
            p for p in providers.values()
            if isinstance(p, provider_router.OnnxEmbeddingProvider)
        ),
        None,
    )
    if onnx_provider is None:
        pytest.skip(
            "No OnnxEmbeddingProvider available — install ONNX model files "
            "or remove the embed_provider_stub dependency from this test."
        )

    # Disk cache load
    _EMBED_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache: dict[str, list[float]] = {}
    if _EMBED_CACHE_FILE.exists():
        try:
            cache = json.loads(_EMBED_CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    def cached_embed(texts, purpose: str = "document"):
        out = []
        misses = []
        miss_idx = []
        for i, t in enumerate(texts):
            h = hashlib.sha256(t.encode("utf-8")).hexdigest()
            if h in cache:
                out.append(cache[h])
            else:
                out.append(None)
                misses.append(t)
                miss_idx.append((i, h))
        if misses:
            fresh = onnx_provider.embed(misses, purpose=purpose)
            for (i, h), vec in zip(miss_idx, fresh):
                vec_list = list(vec) if not isinstance(vec, list) else vec
                cache[h] = vec_list
                out[i] = vec_list
        return out

    # Wrap the existing provider so .embed() routes through our cache,
    # but everything else (dim, name, etc.) is unchanged.
    class _CachedProvider:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            return getattr(self._inner, name)

        def embed(self, texts, purpose: str = "document"):
            return cached_embed(texts, purpose=purpose)

        def embed_one(self, text, purpose: str = "document"):
            return cached_embed([text], purpose=purpose)[0]

    wrapped = _CachedProvider(onnx_provider)

    # Patch the getter to return our wrapper regardless of provider_id.
    monkeysession.setattr(
        provider_router, "get_embedding_provider", lambda provider_id=None: wrapped
    )

    yield wrapped

    # Persist cache for next session.
    try:
        _EMBED_CACHE_FILE.write_text(json.dumps(cache), encoding="utf-8")
    except Exception:
        pass


@pytest.fixture(params=["sqlite", "postgres", "dual"])
def backend_mode(request, monkeypatch, tmp_postgres):
    """Parametrized fixture: a test that consumes this runs 3x — once
    per persistence backend mode. Most tests should NOT consume this;
    only the parity / dual-read tests in Commits 4–6 will.

    Sets KG_PERSISTENCE_BACKEND for the test scope. For postgres/dual
    modes, also points DATABASE_URL at the session test DB.
    """
    mode = request.param
    monkeypatch.setenv("KG_PERSISTENCE_BACKEND", mode)
    if mode in ("postgres", "dual"):
        monkeypatch.setenv("DATABASE_URL", tmp_postgres)
    return mode


# ════════════════════════════════════════════════════════════════════
# Commit 4 additions — session-scoped migration + per-test graph seed
# ════════════════════════════════════════════════════════════════════


@pytest.fixture(scope="session")
def migrated_postgres(tmp_postgres):
    """Apply 0001_baseline against the tmp_postgres DB via the real
    `alembic upgrade head` subprocess (not an in-process import).

    Session-scoped — one migration per pytest invocation, shared across
    every test file that needs a Postgres schema. Saves ~2s per file vs
    re-migrating. Module-scoped here would be wasteful since the schema
    is immutable for the session.

    Returns the same connection URL as tmp_postgres, but the database
    now has 22 tables (21 schema + alembic_version) and the HNSW index
    on embeddings.vector.
    """
    import subprocess
    env = dict(os.environ)
    env["DATABASE_URL"] = tmp_postgres
    result = subprocess.run(
        ["python3", "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, (
        f"alembic upgrade head failed:\nSTDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )
    # Reset db_postgres module-level engine so each test session opens
    # connections against the freshly-migrated URL, not a stale cached one
    # from a prior session.
    try:
        import db_postgres  # noqa: E402
        db_postgres.dispose_engine()
        os.environ["DATABASE_URL"] = tmp_postgres
    except ImportError:
        pass
    return tmp_postgres


def _seed_graph_data(graph_url: str) -> str:
    """Insert one graph row + a small node/edge fixture, return the
    graph's `slug` (which is also resolvable to its UUID).

    Keeps the data shape minimal but realistic: each node has both
    `scalars` (complexity, safety, token_cost) and `attrs` (behaviors,
    examples) populated so the JSONB unpacker in repository_pg has
    something to exercise.
    """
    import uuid
    import psycopg
    slug = f"test-{uuid.uuid4().hex[:12]}"
    conn = psycopg.connect(graph_url, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO graphs (slug, display_name, source_schema) "
                "VALUES (%s, 'Test Fixture', 'standard') RETURNING id;",
                (slug,),
            )
            gid = cur.fetchone()[0]

            # 5 nodes — different types, complexity, name ordering on insert
            # deliberately NOT alphabetical (the repo orders by name).
            cur.execute(
                """
                INSERT INTO nodes (graph_id, id, type, name, description,
                                   attrs, scalars)
                VALUES
                  (%s, 'n1', 'pattern', 'Zebra Pattern', 'last alphabetically',
                   '{"behaviors": ["b1"], "examples": ["ex1"]}'::jsonb,
                   '{"complexity": "high", "safety": "medium", "token_cost": 100}'::jsonb),
                  (%s, 'n2', 'pattern', 'Alpha Pattern', 'first alphabetically',
                   '{"behaviors": ["b2"]}'::jsonb,
                   '{"complexity": "low",  "safety": "high"}'::jsonb),
                  (%s, 'n3', 'tool',    'Bravo Tool', 'middle alphabetically',
                   '{"examples": ["ex3"]}'::jsonb,
                   '{"complexity": "medium", "token_cost": 50}'::jsonb),
                  (%s, 'n4', 'tool',    'Charlie Tool', 'description with KEYWORD',
                   '{}'::jsonb, '{"complexity": "low"}'::jsonb),
                  (%s, 'n5', 'concept', 'Delta Concept', 'a concept',
                   '{}'::jsonb, '{}'::jsonb);
                """,
                (gid, gid, gid, gid, gid),
            )

            # 4 edges with distinct weights — repo orders DESC.
            cur.execute(
                """
                INSERT INTO edges (graph_id, id, from_node, to_node, type,
                                   weight, confidence, description, attrs)
                VALUES
                  (%s, 'e1', 'n1', 'n2', 'depends_on', 0.9, 0.8,
                   'highest weight', '{"synergy": "high"}'::jsonb),
                  (%s, 'e2', 'n2', 'n3', 'depends_on', 0.7, 0.6,
                   'second', '{}'::jsonb),
                  (%s, 'e3', 'n3', 'n4', 'uses', 0.5, NULL, 'third', '{}'::jsonb),
                  (%s, 'e4', 'n4', 'n5', 'uses', 0.3, 0.4, 'lowest', '{}'::jsonb);
                """,
                (gid, gid, gid, gid),
            )
    finally:
        conn.close()
    return slug


@pytest.fixture
def seeded_graph(migrated_postgres):
    """Per-test isolated graph + 5 nodes + 4 edges.

    Yields the graph slug (also usable as the `graph` arg to repository_pg
    functions). On teardown, DELETE FROM graphs WHERE slug = ... — the
    ON DELETE CASCADE FKs from 0001_baseline take care of nodes, edges,
    embeddings, sources, etc.
    """
    import psycopg
    slug = _seed_graph_data(migrated_postgres)
    # Make sure repository_pg.get_engine() points at the migrated DB.
    os.environ["DATABASE_URL"] = migrated_postgres
    try:
        import db_postgres  # noqa: E402
        db_postgres.dispose_engine()
    except ImportError:
        pass
    yield slug
    # Teardown
    try:
        conn = psycopg.connect(migrated_postgres, autocommit=True)
        with conn.cursor() as cur:
            cur.execute("DELETE FROM graphs WHERE slug = %s;", (slug,))
        conn.close()
    except Exception:
        pass
