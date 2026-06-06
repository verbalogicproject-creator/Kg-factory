"""Alembic environment script for KG Factory.

Reads DATABASE_URL via backend.db_postgres.resolve_database_url, so the
4-file load_dotenv chain (backend/.env, ...) governs which database the
migrations run against — same precedence main.py uses.

`alembic upgrade head` requires either DATABASE_URL set or the default
Ubuntu (proot-distro) cluster reachable on 127.0.0.1:5433.

Autogenerate is intentionally disabled — Commit 3 ships a hand-written
baseline. Future migrations should be hand-written too, since pgvector
column types don't autogenerate cleanly under SQLAlchemy 2.0 yet.
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# Add the backend dir to sys.path so we can import db_postgres etc.
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from db_postgres import resolve_database_url  # noqa: E402

config = context.config

# Resolve the URL via our helper so behaviour matches main.py.
config.set_main_option("sqlalchemy.url", resolve_database_url())

# Standard logging config from alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# No declarative metadata for now — baseline migration is hand-written.
target_metadata = None


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emit SQL, no DB connection)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (real connection)."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
