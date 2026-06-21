"""Extractor state DB — tracks which files have been processed at which sha.

Separate from the Declarum events.db per merge-context §9.3 lock.
Clean wipe (delete file) = re-run from scratch.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Optional


def init_state_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS files_processed (
                path TEXT NOT NULL,
                studio TEXT NOT NULL,
                sha TEXT NOT NULL,
                processed_at REAL NOT NULL,
                events_emitted INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (path, studio)
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_files_processed_studio "
            "ON files_processed (studio)"
        )


def get_last_sha(db_path: Path, path: str, studio: str) -> Optional[str]:
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT sha FROM files_processed WHERE path = ? AND studio = ?",
            (path, studio),
        ).fetchone()
    return row[0] if row else None


def mark_processed(
    db_path: Path,
    path: str,
    studio: str,
    sha: str,
    events_emitted: int,
) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO files_processed (path, studio, sha, processed_at, events_emitted)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(path, studio) DO UPDATE SET
                sha = excluded.sha,
                processed_at = excluded.processed_at,
                events_emitted = excluded.events_emitted
            """,
            (path, studio, sha, time.time(), events_emitted),
        )


def stats(db_path: Path) -> dict:
    if not db_path.exists():
        return {}
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT studio, COUNT(*), SUM(events_emitted) "
            "FROM files_processed GROUP BY studio"
        ).fetchall()
    return {
        studio: {"files": files, "events": events or 0}
        for studio, files, events in rows
    }
