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
import json
import os
import socket
import sqlite3
import threading
from typing import Any

from jobhunt.core.jobs import utc_now

OPEN_STAGES = ("running", "waiting")
TERMINAL_STAGES = ("done", "rejected", "failed")
LEASE_SECONDS = 15 * 60
# The daily cap a job counts against (config [caps]): Naukri, or every other site.
CHANNEL_SQL = "CASE WHEN j.ats = 'naukri' THEN 'naukri' ELSE 'portal' END"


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

    def get_with_job(self, app_id: int) -> dict[str, Any]:
        """The row with its job's title, company, location and URL (the console)."""
        with self._lock:
            row = self._conn.execute(
                "SELECT a.*, j.title, j.company, j.location, j.url FROM applications a "
                "JOIN jobs j ON j.id = a.job_id WHERE a.id = ?",
                (app_id,),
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

    def opened_today_by_channel(self) -> dict[str, int]:
        """Applications started today, per daily cap: {"naukri": n, "portal": m} (M9)."""
        today = utc_now()[:10]
        with self._lock:
            rows = self._conn.execute(
                f"SELECT {CHANNEL_SQL} AS ch, COUNT(*) AS n FROM applications a "
                "JOIN jobs j ON j.id = a.job_id WHERE substr(a.created_at, 1, 10) = ? "
                "GROUP BY ch",
                (today,),
            ).fetchall()
        out = {"naukri": 0, "portal": 0}
        out.update({r["ch"]: r["n"] for r in rows})
        return out

    def candidates(self, limit: int, channel: str | None = None) -> list[str]:
        """Qualified jobs with no application yet, best fit first; `channel`
        "naukri" or "portal" (everything else) narrows them to one daily cap."""
        sql = ("SELECT t.job_id FROM triage t JOIN jobs j ON j.id = t.job_id "
               "WHERE t.verdict = 'qualified' AND NOT EXISTS "
               "(SELECT 1 FROM applications a WHERE a.job_id = t.job_id)")  # fmt: skip
        params: list[Any] = []
        if channel:
            sql += f" AND {CHANNEL_SQL} = ?"
            params.append(channel)
        sql += " ORDER BY t.fit_score DESC, t.stack_score DESC, t.job_id LIMIT ?"
        params.append(limit)
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [r["job_id"] for r in rows]

    def job_status(self, job_id: str) -> dict[str, Any]:
        """Can the console offer "Apply" for this job? `sent`: an attempt reached
        the company (never offer it again); `open_id`: an attempt is running or
        waiting (go there instead)."""
        with self._lock:
            sent = self._conn.execute(
                "SELECT EXISTS (SELECT 1 FROM applications WHERE job_id = ? "
                "AND outcome IN ('submitted', 'applied_by_you')) OR EXISTS "
                "(SELECT 1 FROM attempts WHERE job_id = ? AND status = 'confirmed')",
                (job_id, job_id),
            ).fetchone()[0]
            row = self._conn.execute(
                f"SELECT id FROM applications WHERE job_id = ? AND stage IN {OPEN_STAGES} "
                "ORDER BY id DESC LIMIT 1",
                (job_id,),
            ).fetchone()
        return {"sent": bool(sent), "open_id": row["id"] if row else None}

    def not_applied(self, limit: int = 300) -> list[dict[str, Any]]:
        """Jobs triage kept (qualified, or needs_me: yours to decide) that have no
        application yet: the console's "not applied" list, best fit first."""
        sql = ("SELECT t.job_id, t.verdict, t.reason_code, t.fit_score, j.title, j.company, "
               "j.location, j.url, j.ats, j.first_seen, "
               f"{CHANNEL_SQL} AS channel FROM triage t JOIN jobs j ON j.id = t.job_id "
               "WHERE t.verdict IN ('qualified', 'needs_me') AND NOT EXISTS "
               "(SELECT 1 FROM applications a WHERE a.job_id = t.job_id) "
               "ORDER BY t.verdict = 'qualified' DESC, COALESCE(t.fit_score, -1) DESC, "
               "j.first_seen DESC LIMIT ?")  # fmt: skip
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, (limit,)).fetchall()]

    def overview(self) -> dict[str, Any]:
        """Counts for the console's dashboard, in one read: postings, triage
        verdicts, jobs kept but not applied to, JOBS by their latest attempt's
        (stage, outcome) (a job tried twice counts once), and how far the jobs
        you applied to got (from their mail)."""
        with self._lock:
            c = self._conn
            postings = c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
            verdicts = {r[0]: r[1] for r in c.execute(
                "SELECT verdict, COUNT(*) FROM triage GROUP BY verdict")}  # fmt: skip
            not_started = {r[0]: r[1] for r in c.execute(
                "SELECT t.verdict, COUNT(*) FROM triage t "
                "WHERE t.verdict IN ('qualified', 'needs_me') AND NOT EXISTS "
                "(SELECT 1 FROM applications a WHERE a.job_id = t.job_id) "
                "GROUP BY t.verdict")}  # fmt: skip
            outcomes = [dict(r) for r in c.execute(
                "SELECT stage, outcome, COUNT(*) AS n FROM applications a WHERE a.attempt = "
                "(SELECT MAX(b.attempt) FROM applications b WHERE b.job_id = a.job_id) "
                "GROUP BY stage, outcome")]  # fmt: skip
            progress = {r[0]: r[1] for r in c.execute(
                "SELECT stage, COUNT(*) FROM job_progress GROUP BY stage")}  # fmt: skip
        return {"postings": postings, "verdicts": verdicts, "not_started": not_started,
                "outcomes": outcomes, "progress": progress,
                "today": self.opened_today_by_channel()}  # fmt: skip

    def stuck(self) -> list[dict[str, Any]]:
        """Attempts that stopped on an error (not paused): `jobhunt continue` material."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM applications WHERE stage = 'running' AND last_error IS NOT NULL "
                "ORDER BY id"
            ).fetchall()
        return [dict(r) for r in rows]

    def waiting_counts(self) -> dict[str, int]:
        """What waits for you, by kind: {"approve": 3, "questions": 1, ...}."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT waiting_kind, COUNT(*) AS n FROM applications WHERE stage = 'waiting' "
                "GROUP BY waiting_kind"
            ).fetchall()
        return {r["waiting_kind"] or "unknown": r["n"] for r in rows}

    # ---------------------------------------------- queued decisions (M9, ADR-040)
    def queue_request(self, app_id: int, kind: str, payload: dict[str, Any]) -> int:
        """A decision made while another process held the thread's lease; the
        daily run (or the next console action) applies it."""
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO resume_requests (application_id, kind, payload, created_at) "
                "VALUES (?, ?, ?, ?)",
                (app_id, kind, json.dumps(payload), utc_now()),
            )
        return cur.lastrowid

    def open_requests(self, app_id: int | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM resume_requests WHERE done_at IS NULL"
        params: list[Any] = []
        if app_id is not None:
            sql += " AND application_id = ?"
            params.append(app_id)
        with self._lock:
            rows = self._conn.execute(sql + " ORDER BY id", params).fetchall()
        return [{**dict(r), "payload": json.loads(r["payload"])} for r in rows]

    def finish_request(self, request_id: int, result: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE resume_requests SET done_at = ?, result = ? WHERE id = ?",
                (utc_now(), result[:500], request_id),
            )

    def finished_before(self, cutoff_iso: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM applications WHERE stage IN {TERMINAL_STAGES} AND updated_at < ?",
                (cutoff_iso,),
            ).fetchall()
        return [dict(r) for r in rows]
