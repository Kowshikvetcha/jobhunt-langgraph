"""Domain-DB access for application attempts (the `applications` table).

One row per attempt; each attempt is one LangGraph thread ("job:<id>:<n>").
The row is what you list and search; the thread (state/checkpoints.db) is what
runs. This connection keeps SQLite's default synchronous=FULL: these rows will
record submits (M6b) and must survive a power cut (contrast core/jobs.py).

Leases: whoever runs a thread first takes its lease with a conditional UPDATE,
so two processes (a scheduled run and your CLI) never advance the same thread
at once. A lease expires on its own if its holder crashes.
"""

from __future__ import annotations

import datetime as dt
import os
import socket
import sqlite3
import threading
from typing import Any

from jobhunt.core.jobs import utc_now

OPEN_STAGES = ("running", "waiting")
TERMINAL_STAGES = ("done", "rejected", "failed")
LEASE_SECONDS = 15 * 60


class AlreadyOpen(Exception):
    """The job already has an attempt that is running or waiting."""


class Busy(Exception):
    """Another process holds this attempt's lease."""


def lease_owner() -> str:
    return f"{socket.gethostname()}:{os.getpid()}"


def _in(seconds: int) -> str:
    return (dt.datetime.now(dt.UTC) + dt.timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


class ApplicationStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._lock = threading.Lock()

    # ------------------------------------------------------------- lifecycle
    def create(self, job_id: str, mode: str, graph_version: str) -> dict[str, Any]:
        now = utc_now()
        with self._lock, self._conn:
            attempt = self._conn.execute(
                "SELECT COALESCE(MAX(attempt), 0) + 1 FROM applications WHERE job_id = ?",
                (job_id,),
            ).fetchone()[0]
            thread_id = f"job:{job_id}:{attempt}"
            try:
                cur = self._conn.execute(
                    "INSERT INTO applications (job_id, attempt, thread_id, mode, stage, "
                    "graph_version, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, 'running', ?, ?, ?)",
                    (job_id, attempt, thread_id, mode, graph_version, now, now),
                )
            except sqlite3.IntegrityError as exc:
                raise AlreadyOpen(f"{job_id} already has an open application") from exc
        return self.get(cur.lastrowid)

    def take_lease(self, app_id: int, owner: str, seconds: int = LEASE_SECONDS) -> bool:
        """True if `owner` now holds the lease. Atomic: the WHERE decides."""
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE applications SET lease_owner = ?, lease_until = ? WHERE id = ? "
                "AND (lease_owner IS NULL OR lease_until < ? OR lease_owner = ?)",
                (owner, _in(seconds), app_id, utc_now(), owner),
            )
        return cur.rowcount == 1

    def release_lease(self, app_id: int, owner: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE applications SET lease_owner = NULL, lease_until = NULL "
                "WHERE id = ? AND lease_owner = ?",
                (app_id, owner),
            )

    def update(self, app_id: int, **fields: Any) -> None:
        allowed = {"stage", "waiting_kind", "waiting_since", "outcome", "decision_note",
                   "last_error"}  # fmt: skip
        if bad := set(fields) - allowed:
            raise ValueError(f"cannot update {bad}")
        sets = ", ".join(f"{k} = :{k}" for k in fields)
        with self._lock, self._conn:
            self._conn.execute(
                f"UPDATE applications SET {sets}, updated_at = :now WHERE id = :id",
                {**fields, "now": utc_now(), "id": app_id},
            )

    # --------------------------------------------------------------- queries
    def get(self, app_id: int) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM applications WHERE id = ?", (app_id,)
            ).fetchone()
        if row is None:
            raise KeyError(f"no application #{app_id}")
        return dict(row)

    def listing(self, *, stages: tuple[str, ...] | None = None, limit: int = 50) -> list[dict]:
        sql = (
            "SELECT a.*, j.title, j.company, j.location, t.verdict, t.fit_score "
            "FROM applications a JOIN jobs j ON j.id = a.job_id "
            "LEFT JOIN triage t ON t.job_id = a.job_id"
        )
        params: list[Any] = []
        if stages:
            sql += f" WHERE a.stage IN ({','.join('?' * len(stages))})"
            params += stages
        sql += " ORDER BY a.updated_at DESC, a.id DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def opened_today(self) -> int:
        today = utc_now()[:10]
        with self._lock:
            return self._conn.execute(
                "SELECT COUNT(*) FROM applications WHERE substr(created_at, 1, 10) = ?",
                (today,),
            ).fetchone()[0]

    def candidates(self, limit: int) -> list[str]:
        """Qualified jobs with no application yet, best fit first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT t.job_id FROM triage t "
                "WHERE t.verdict = 'qualified' AND NOT EXISTS "
                "(SELECT 1 FROM applications a WHERE a.job_id = t.job_id) "
                "ORDER BY t.fit_score DESC, t.stack_score DESC, t.job_id LIMIT ?",
                (limit,),
            ).fetchall()
        return [r["job_id"] for r in rows]

    def finished_before(self, cutoff_iso: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM applications WHERE stage IN {TERMINAL_STAGES} AND updated_at < ?",
                (cutoff_iso,),
            ).fetchall()
        return [dict(r) for r in rows]
