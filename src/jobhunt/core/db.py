"""The domain database (state/jobhunt.db): plain sqlite3 + numbered migrations.

LEARN: this is NOT LangGraph's checkpoint database. Checkpoints (M3) record
*graph execution state* — where a thread is paused, what each node wrote.
This file is the *business record* — jobs, attempts, outcomes, LLM spend —
that dashboards query and that decides what may be submitted. Keeping them
apart means you can delete old checkpoints without losing history.
See docs/decisions/ADR-009-sqlite.md.

Migrations: each entry in MIGRATIONS runs once, in order; the schema version is
stored in SQLite's built-in `PRAGMA user_version`.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

MIGRATIONS: list[str] = [
    # 1 — M0: LLM spend ledger for the daily budget (core/budget.py)
    """
    CREATE TABLE llm_usage (
        id            INTEGER PRIMARY KEY,
        day           TEXT NOT NULL,          -- local date, YYYY-MM-DD
        at            TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
        role          TEXT NOT NULL,          -- fast / smart / judge / embeddings
        model         TEXT NOT NULL,
        input_tokens  INTEGER NOT NULL,
        output_tokens INTEGER NOT NULL,
        cost_usd      REAL NOT NULL
    );
    CREATE INDEX llm_usage_day ON llm_usage(day);
    """,
]


def connect(path: Path | str) -> sqlite3.Connection:
    """Open a connection with the settings every connection in this project uses.

    - WAL: readers (web console) don't block the writer (runner) and vice versa.
    - busy_timeout: wait up to 10 s for a lock instead of failing immediately.
    """
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False: async code hands DB work to worker threads via
    # asyncio.to_thread; callers serialise access with their own lock.
    conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def migrate(conn: sqlite3.Connection) -> int:
    """Apply pending migrations; return the resulting schema version."""
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for number, sql in enumerate(MIGRATIONS, start=1):
        if number <= version:
            continue
        # One explicit transaction per migration: the schema change and the
        # version bump commit together or not at all.
        try:
            conn.executescript(f"BEGIN;\n{sql}\nPRAGMA user_version={number};\nCOMMIT;")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        version = number
    return version


def open_domain_db(path: Path | str) -> sqlite3.Connection:
    conn = connect(path)
    migrate(conn)
    return conn
