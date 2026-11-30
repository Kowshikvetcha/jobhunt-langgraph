"""The tracker's record (M8): mail it has seen, its runs, and where each job stands.

    mail          one row per Gmail message: new -> ignored | pending -> classified | unclassified
                  (+ the job it is about, once matched)
    mail_runs     one row per `jobhunt track`, with where the next run starts
    job_progress  one row per job you applied to: its furthest stage, from its mail

Plain SQL, no LangGraph: the tracker's nodes (tracker/nodes.py) call it through
asyncio.to_thread. Bodies are never stored (ADR-038): sender, subject, Gmail's
snippet, and a short quote the classifier pointed at.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import threading
from collections.abc import Iterable
from typing import Any

from jobhunt.core.jobs import utc_now

# The stages a job moves through, in order. A rejection ends it, whatever came before.
STAGES = ("applied", "confirmation", "assessment", "interview", "offer", "rejection")
RANK = {s: i for i, s in enumerate(STAGES)}


def epoch_iso(epoch: float) -> str:
    return dt.datetime.fromtimestamp(epoch, dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class MailStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ runs
    def start_run(self, run_id: str, since_epoch: int) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO mail_runs (run_id, started_at, since_epoch) VALUES (?, ?, ?)",
                (run_id, utc_now(), int(since_epoch)),
            )

    def finish_run(self, run_id: str, until_epoch: int | None, summary: dict[str, Any]) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE mail_runs SET finished_at = ?, until_epoch = ?, summary = ? "
                "WHERE run_id = ?",
                (utc_now(), until_epoch, json.dumps(summary), run_id),
            )

    def cursor(self) -> int | None:
        """Where the next run starts: the newest mail any finished run read."""
        with self._lock:
            row = self._conn.execute(
                "SELECT MAX(until_epoch) FROM mail_runs WHERE finished_at IS NOT NULL"
            ).fetchone()
        return row[0]

    def last_run(self) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM mail_runs WHERE finished_at IS NOT NULL "
                "ORDER BY finished_at DESC LIMIT 1"
            ).fetchone()
        return dict(row) if row else None

    # -------------------------------------------------------------- messages
    def known(self, ids: Iterable[str]) -> set[str]:
        ids = list(ids)
        out: set[str] = set()
        with self._lock:
            for i in range(0, len(ids), 500):
                chunk = ids[i : i + 500]
                marks = ",".join("?" * len(chunk))
                rows = self._conn.execute(f"SELECT id FROM mail WHERE id IN ({marks})", chunk)
                out.update(r[0] for r in rows)
        return out

    def add(self, metas: list[dict[str, Any]], run_id: str) -> int:
        """New messages (status 'new'); a message seen before is left as it is."""
        n = 0
        with self._lock, self._conn:
            for m in metas:
                cur = self._conn.execute(
                    "INSERT OR IGNORE INTO mail (id, thread_id, received_at, sender, subject, "
                    "snippet, status, run_id) VALUES (?, ?, ?, ?, ?, ?, 'new', ?)",
                    (m["id"], m.get("thread_id"), epoch_iso(m["received_epoch"]),
                     m.get("sender", ""), m.get("subject", ""), m.get("snippet", ""), run_id),
                )  # fmt: skip
                n += cur.rowcount
        return n

    def get(self, mail_id: str) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM mail WHERE id = ?", (mail_id,)).fetchone()
        if row is None:
            raise KeyError(f"no mail {mail_id}")
        return dict(row)

    def with_status(self, *statuses: str, limit: int = 0) -> list[dict[str, Any]]:
        sql = (f"SELECT * FROM mail WHERE status IN ({','.join('?' * len(statuses))}) "
               "ORDER BY received_at, id")  # fmt: skip
        params: list[Any] = list(statuses)
        if limit:
            sql += " LIMIT ?"
            params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def set_status(self, mail_id: str, status: str, reason: str | None = None) -> None:
        with self._lock, self._conn:
            self._conn.execute("UPDATE mail SET status = ?, reason = ? WHERE id = ?",
                               (status, reason, mail_id))  # fmt: skip

    def classified(self, mail_id: str, category: str, company: str, role: str,
                   evidence: str) -> None:  # fmt: skip
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE mail SET status = 'classified', reason = NULL, category = ?, company = ?, "
                "role = ?, evidence = ?, classified_at = ? WHERE id = ?",
                (category, company, role, evidence, utc_now(), mail_id),
            )

    def to_match(self) -> list[dict[str, Any]]:
        """Sorted mail not tied to a job yet (tried again every run: an
        application started later may match it)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM mail WHERE status = 'classified' AND job_id IS NULL "
                "AND category != 'recruiter' ORDER BY received_at, id"
            ).fetchall()
        return [dict(r) for r in rows]

    def matched(self, mail_id: str, job_id: str, application_id: int | None,
                matched_by: str) -> None:  # fmt: skip
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE mail SET job_id = ?, application_id = ?, matched_by = ?, reason = NULL "
                "WHERE id = ?",
                (job_id, application_id, matched_by, mail_id),
            )

    def unmatched(self, mail_id: str, reason: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("UPDATE mail SET reason = ? WHERE id = ?", (reason, mail_id))

    def listing(self, *, statuses: tuple[str, ...] = ("classified",), unmatched: bool = False,
                category: str | None = None, limit: int = 50) -> list[dict[str, Any]]:  # fmt: skip
        sql = (f"SELECT m.*, j.title AS job_title, j.company AS job_company FROM mail m "
               f"LEFT JOIN jobs j ON j.id = m.job_id "
               f"WHERE m.status IN ({','.join('?' * len(statuses))})")  # fmt: skip
        params: list[Any] = list(statuses)
        if unmatched:
            sql += " AND m.job_id IS NULL AND m.category != 'recruiter'"
        if category:
            sql += " AND m.category = ?"
            params.append(category)
        sql += " ORDER BY m.received_at DESC, m.id LIMIT ?"
        params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def counts(self) -> dict[str, int]:
        with self._lock:
            rows = self._conn.execute("SELECT status, COUNT(*) FROM mail GROUP BY status")
            return {r[0]: r[1] for r in rows}

    # -------------------------------------------------------------- matching
    def candidates(self) -> list[dict[str, Any]]:
        """The jobs you have an application for (latest per job), with whether
        it was sent (a confirmed attempt: submitted, or applied by hand)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT a.id AS application_id, a.job_id, a.created_at, j.company, j.title, "
                "EXISTS (SELECT 1 FROM attempts t WHERE t.job_id = a.job_id "
                "        AND t.status = 'confirmed') AS sent "
                "FROM applications a JOIN jobs j ON j.id = a.job_id "
                "WHERE a.id = (SELECT MAX(b.id) FROM applications b WHERE b.job_id = a.job_id)"
            ).fetchall()
        return [dict(r) for r in rows]

    def job_exists(self, job_id: str) -> bool:
        with self._lock:
            return self._conn.execute("SELECT 1 FROM jobs WHERE id = ?", (job_id,)).fetchone() \
                is not None  # fmt: skip

    # -------------------------------------------------------------- progress
    def advance(self, job_id: str, stage: str, stage_at: str, mail_id: str) -> bool:
        """Move the job to `stage` if that is further on (a rejection ends it).
        Returns whether anything changed. Safe to repeat."""
        if stage not in RANK:
            return False
        with self._lock, self._conn:
            row = self._conn.execute("SELECT stage FROM job_progress WHERE job_id = ?",
                                     (job_id,)).fetchone()  # fmt: skip
            if row is not None and RANK[row["stage"]] >= RANK[stage]:
                return False
            self._conn.execute(
                "INSERT INTO job_progress (job_id, stage, stage_at, mail_id, updated_at) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(job_id) DO UPDATE SET stage = excluded.stage, "
                "stage_at = excluded.stage_at, mail_id = excluded.mail_id, "
                "updated_at = excluded.updated_at",
                (job_id, stage, stage_at, mail_id, utc_now()),
            )
        return True

    def progress(self, limit: int = 100) -> list[dict[str, Any]]:
        """Every job you applied to (a confirmed attempt) or have mail about,
        with its stage ("applied" until a mail says more)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT j.id AS job_id, j.company, j.title, "
                "COALESCE(p.stage, 'applied') AS stage, p.stage_at, "
                "(SELECT MAX(t.finished_at) FROM attempts t WHERE t.job_id = j.id "
                " AND t.status = 'confirmed') AS applied_at, "
                "(SELECT COUNT(*) FROM mail m WHERE m.job_id = j.id) AS mails "
                "FROM jobs j LEFT JOIN job_progress p ON p.job_id = j.id "
                "WHERE p.job_id IS NOT NULL OR EXISTS (SELECT 1 FROM attempts t "
                "WHERE t.job_id = j.id AND t.status = 'confirmed') "
                "ORDER BY COALESCE(p.stage_at, '') DESC, j.id LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
