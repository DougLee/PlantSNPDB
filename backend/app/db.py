"""Database connection management.

Uses FastAPI Depends yield so connections are always closed (fixes the
leak in the old main.py where exception paths skipped conn.close()).
WAL + busy_timeout enable read/write concurrency.
"""
import sqlite3
from .config import DB_PATH


def get_db():
    """FastAPI dependency: yields a sqlite connection, always closes it.

    check_same_thread=False: FastAPI resolves sync dependencies and runs
    sync endpoints on different anyio threadpool workers, so a per-request
    connection would otherwise trip SQLite's same-thread guard
    (sqlite3.ProgrammingError) and the leaked exceptions exhaust the
    threadpool until every sync endpoint times out. Safe here because each
    request owns and closes its own connection — no connection is shared
    across requests, so the same-connection-concurrent-use risk that
    check_same_thread guards against does not apply."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    """Set WAL mode once at startup (persists across connections).
    Skipped on readonly mounts (docker-compose mounts sqlite :ro) —
    read-only queries don't need WAL anyway."""
    try:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.close()
    except sqlite3.OperationalError:
        # readonly mount — WAL is a write, skip it; reads still work
        pass
