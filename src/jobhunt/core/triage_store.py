"""Domain-DB access for triage: which jobs to look at, and their verdicts.

Shares JobsRepo's connection and lock (one connection, serialised), so job
reads and verdict writes never interleave inside a transaction.
Sync methods; async nodes call them through `asyncio.to_thread`.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterable
from typing import Any

from jobhunt.core.jobs import JobsRepo, utc_now

JSON_COLUMNS = ("reasons", "stack_terms", "fit", "judge", "models")
ROW_COLUMNS = (
    "job_id", "run_id", "rules_version", "stage", "verdict", "reason_code", "reasons",
    "work_mode", "work_evidence", "years_min", "years_max", "year_evidence",
    "stack_score", "stack_terms", "fit_score", "fit", "judge", "models",
)  # fmt: skip


class TriageStore:
    def __init__(self, jobs: JobsRepo) -> None:
        self._conn: sqlite3.Connection = jobs.conn
        self._lock: threading.Lock = jobs.lock

    # ------------------------------------------------------------------ runs
    def start_run(self, run_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO triage_runs (run_id, started_at) VALUES (?, ?)",
                (run_id, utc_now()),
            )

    def finish_run(self, run_id: str, summary: dict[str, Any]) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE triage_runs SET finished_at = ?, summary = ? WHERE run_id = ?",
                (utc_now(), json.dumps(summary, sort_keys=True), run_id),
            )

    # ------------------------------------------------------------- selection
    def candidates(
        self,
        rules_version: str,
        *,
        limit: int = 0,
        job_ids: list[str] | None = None,
        retriage: bool = False,
    ) -> list[dict[str, Any]]:
        """Jobs to triage (title/company/location only, no JD): never triaged,
        still pending, or decided under different settings."""
        sql = (
            "SELECT j.id, j.title, j.company, j.location, j.source, j.ats, j.board_token, "
            "j.ats_job_id FROM jobs j LEFT JOIN triage t ON t.job_id = j.id"
        )
        params: list[Any] = []
        if job_ids:
            sql += f" WHERE j.id IN ({','.join('?' * len(job_ids))})"
            params += job_ids
        elif not retriage:
            sql += " WHERE t.job_id IS NULL OR t.verdict = 'pending' OR t.rules_version != ?"
            params.append(rules_version)
        sql += " ORDER BY j.first_seen DESC, j.id"
        if limit:
            sql += " LIMIT ?"
            params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def jobs_with_text(self, job_ids: Iterable[str]) -> list[dict[str, Any]]:
        ids = list(job_ids)
        out: list[dict[str, Any]] = []
        with self._lock:
            for start in range(0, len(ids), 500):  # SQLite's variable limit
                chunk = ids[start : start + 500]
                rows = self._conn.execute(
                    "SELECT j.id, j.title, j.company, j.location, j.source, j.url, "
                    "COALESCE(t.jd, '') AS jd FROM jobs j "
                    "LEFT JOIN job_texts t ON t.job_id = j.id "
                    f"WHERE j.id IN ({','.join('?' * len(chunk))})",
                    chunk,
                ).fetchall()
                out += [dict(r) for r in rows]
        return out

    def ids_without_text(self, job_ids: Iterable[str]) -> set[str]:
        ids = list(job_ids)
        missing: set[str] = set()
        with self._lock:
            for start in range(0, len(ids), 500):
                chunk = ids[start : start + 500]
                rows = self._conn.execute(
                    "SELECT j.id FROM jobs j LEFT JOIN job_texts t ON t.job_id = j.id "
                    f"WHERE t.job_id IS NULL AND j.id IN ({','.join('?' * len(chunk))})",
                    chunk,
                ).fetchall()
                missing |= {r["id"] for r in rows}
        return missing

    def set_job_text(self, job_id: str, jd: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO job_texts (job_id, jd) VALUES (?, ?) "
                "ON CONFLICT(job_id) DO UPDATE SET jd = excluded.jd "
                "WHERE length(excluded.jd) > length(job_texts.jd)",
                (job_id, jd),
            )

    # --------------------------------------------------------------- verdicts
    def save(self, rows: Iterable[dict[str, Any]]) -> int:
        """Upsert full verdict rows (one transaction). JSON columns are encoded here."""
        now = utc_now()
        cols = ", ".join(ROW_COLUMNS)
        marks = ", ".join(f":{c}" for c in ROW_COLUMNS)
        updates = ", ".join(f"{c} = excluded.{c}" for c in ROW_COLUMNS if c != "job_id")
        sql = (
            f"INSERT INTO triage ({cols}, updated_at) VALUES ({marks}, :updated_at) "
            f"ON CONFLICT(job_id) DO UPDATE SET {updates}, updated_at = excluded.updated_at"
        )
        n = 0
        with self._lock, self._conn:
            for row in rows:
                values = {c: row.get(c) for c in ROW_COLUMNS}
                for c in JSON_COLUMNS:
                    if values[c] is not None and not isinstance(values[c], str):
                        values[c] = json.dumps(values[c], ensure_ascii=False)
                values["reasons"] = values["reasons"] or "[]"
                self._conn.execute(sql, {**values, "updated_at": now})
                n += 1
        return n

    def update_llm(self, rows: Iterable[dict[str, Any]]) -> int:
        """Set the LLM-stage columns on rows the rules stage already wrote."""
        now = utc_now()
        n = 0
        with self._lock, self._conn:
            for r in rows:
                reasons = r.get("reasons")
                self._conn.execute(
                    "UPDATE triage SET stage = ?, verdict = ?, reason_code = ?, "
                    "reasons = COALESCE(?, reasons), fit_score = ?, fit = COALESCE(?, fit), "
                    "judge = COALESCE(?, judge), models = COALESCE(?, models), updated_at = ? "
                    "WHERE job_id = ?",
                    (
                        r["stage"],
                        r["verdict"],
                        r["reason_code"],
                        json.dumps(reasons, ensure_ascii=False) if reasons is not None else None,
                        r.get("fit_score"),
                        json.dumps(r["fit"], ensure_ascii=False) if r.get("fit") else None,
                        json.dumps(r["judge"], ensure_ascii=False) if r.get("judge") else None,
                        json.dumps(r["models"]) if r.get("models") else None,
                        now,
                        r["job_id"],
                    ),
                )
                n += 1
        return n

    # ---------------------------------------------------------------- queries
    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT t.*, j.title, j.company, j.location, j.url, j.source "
                "FROM triage t JOIN jobs j ON j.id = t.job_id WHERE t.job_id = ?",
                (job_id,),
            ).fetchone()
        if not row:
            return None
        out = dict(row)
        for c in JSON_COLUMNS:
            if out.get(c):
                out[c] = json.loads(out[c])
        return out

    def listing(self, verdict: str | None, limit: int) -> list[dict[str, Any]]:
        sql = (
            "SELECT t.job_id, t.verdict, t.reason_code, t.fit_score, t.stack_score, "
            "t.work_mode, j.title, j.company, j.location, j.source, j.first_seen "
            "FROM triage t JOIN jobs j ON j.id = t.job_id"
        )
        params: list[Any] = []
        if verdict:
            sql += " WHERE t.verdict = ?"
            params.append(verdict)
        sql += " ORDER BY (t.fit_score IS NULL), t.fit_score DESC, t.stack_score DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def counts(self) -> dict[str, int]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT verdict, COUNT(*) AS n FROM triage GROUP BY verdict"
            ).fetchall()
            untriaged = self._conn.execute(
                "SELECT COUNT(*) FROM jobs j LEFT JOIN triage t ON t.job_id = j.id "
                "WHERE t.job_id IS NULL"
            ).fetchone()[0]
        return {**{r["verdict"]: r["n"] for r in rows}, "untriaged": untriaged}
