"""Domain-DB access for discovered jobs, the board registry and discover runs.

Methods are synchronous and guarded by a lock (one SQLite connection, used from
worker threads). Async graph nodes call them through `asyncio.to_thread`, e.g.
`await asyncio.to_thread(repo.upsert_postings, rows, run_id)` (ADR-005).

Writes are idempotent: saving the same posting twice (a retried fetch) updates
the row instead of duplicating it. That is what makes it safe for the graph to
retry a node that already wrote (docs/learn/04-reliability.md).
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import threading
from collections.abc import Callable, Iterable
from typing import Any

# Results that mean "the board answered": they reset a board's failure streak.
HEALTHY = ("ok", "empty")
# A discovered board that is missing this many runs in a row is retired.
RETIRE_AFTER_NOT_FOUND = 3


def utc_now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def token_norm(token: str) -> str:
    return token.strip().lower()


class JobsRepo:
    def __init__(self, conn: sqlite3.Connection, *, now: Callable[[], str] = utc_now) -> None:
        self._conn = conn
        self._now = now
        self._lock = threading.Lock()
        # WAL + synchronous=NORMAL: a commit no longer waits for the disk to
        # confirm the write (~0.1 s each on Windows). A power cut may lose the
        # last commits but cannot corrupt the file; everything this connection
        # writes can be fetched again. Records that must survive a power cut
        # (submit attempts, M6) use a connection with the default FULL.
        conn.execute("PRAGMA synchronous=NORMAL")

    @property
    def conn(self) -> sqlite3.Connection:
        return self._conn

    @property
    def lock(self) -> threading.Lock:
        """Other stores on this connection (TriageStore) must share this lock."""
        return self._lock

    # ------------------------------------------------------------------ runs
    def start_run(self, run_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO discover_runs (run_id, started_at) VALUES (?, ?)",
                (run_id, self._now()),
            )

    def finish_run(self, run_id: str, summary: dict[str, Any]) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE discover_runs SET finished_at = ?, summary = ? WHERE run_id = ?",
                (self._now(), json.dumps(summary, sort_keys=True), run_id),
            )

    def last_run(self) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM discover_runs ORDER BY started_at DESC LIMIT 1"
            ).fetchone()
        return dict(row) if row else None

    # ---------------------------------------------------------------- boards
    def sync_curated(self, boards: dict[str, list[str]]) -> int:
        """Make the curated rows match data/boards.json. Returns how many there are.

        A board listed in the file is curated and active, even if it was first
        discovered. A curated board removed from the file is deleted.
        """
        now = self._now()
        keep = {(ats, token_norm(t)) for ats, tokens in boards.items() for t in tokens if t}
        with self._lock, self._conn:
            for ats, tokens in boards.items():
                for token in tokens:
                    if not token:
                        continue
                    self._conn.execute(
                        "INSERT INTO boards (ats, token, token_norm, origin, status, added_at) "
                        "VALUES (?, ?, ?, 'curated', 'active', ?) "
                        "ON CONFLICT(ats, token_norm) DO UPDATE SET "
                        "token = excluded.token, origin = 'curated', status = 'active'",
                        (ats, token.strip(), token_norm(token), now),
                    )
            existing = self._conn.execute(
                "SELECT ats, token_norm FROM boards WHERE origin = 'curated'"
            ).fetchall()
            for row in existing:
                if (row["ats"], row["token_norm"]) not in keep:
                    self._conn.execute(
                        "DELETE FROM boards WHERE ats = ? AND token_norm = ?",
                        (row["ats"], row["token_norm"]),
                    )
        return len(keep)

    def active_boards(self) -> list[dict[str, str]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT ats, token, origin FROM boards WHERE status = 'active' "
                "ORDER BY origin, ats, token_norm"
            ).fetchall()
        return [dict(r) for r in rows]

    def known_board_keys(self, *, reject_retry_days: int) -> set[tuple[str, str]]:
        """(ats, token_norm) of boards that need no probe: active ones, and ones
        rejected less than `reject_retry_days` ago."""
        cutoff = (dt.datetime.now(dt.UTC) - dt.timedelta(days=reject_retry_days)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        with self._lock:
            rows = self._conn.execute(
                "SELECT ats, token_norm FROM boards WHERE status = 'active' "
                "OR (status = 'rejected' AND last_checked >= ?)",
                (cutoff,),
            ).fetchall()
        return {(r["ats"], r["token_norm"]) for r in rows}

    def boards_overview(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT ats, token, origin, status, last_status, fail_streak, last_checked "
                "FROM boards ORDER BY status, fail_streak DESC, ats, token_norm"
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ jobs
    def upsert_postings(self, postings: Iterable[dict[str, Any]], run_id: str) -> tuple[int, int]:
        """Insert new postings, refresh known ones. Returns (seen, new).

        A known posting keeps its first_seen/first_run_id, and never has its JD
        replaced by a shorter one (a list endpoint may carry only a snippet).
        A known posting is only rewritten if something changed or its
        last_seen is from an earlier day: a second run on the same day writes
        (almost) nothing.
        """
        now = self._now()
        unique = {p["id"]: p for p in postings}  # one row per id, even if listed twice
        seen = new = 0
        with self._lock, self._conn:
            for p in unique.values():
                row = self._conn.execute(
                    """
                    INSERT INTO jobs (id, source, external_id, company, title, location, url,
                                      ats, board_token, ats_job_id, posted_at,
                                      first_seen, last_seen, first_run_id)
                    VALUES (:id, :source, :external_id, :company, :title, :location, :url,
                            :ats, :board_token, :ats_job_id, :posted_at,
                            :now, :now, :run_id)
                    ON CONFLICT(id) DO UPDATE SET
                        company = excluded.company, title = excluded.title,
                        location = excluded.location, url = excluded.url,
                        ats = COALESCE(excluded.ats, jobs.ats),
                        board_token = COALESCE(excluded.board_token, jobs.board_token),
                        ats_job_id = COALESCE(excluded.ats_job_id, jobs.ats_job_id),
                        posted_at = excluded.posted_at,
                        last_seen = excluded.last_seen
                    WHERE substr(jobs.last_seen, 1, 10) < substr(excluded.last_seen, 1, 10)
                       OR jobs.title IS NOT excluded.title
                       OR jobs.company IS NOT excluded.company
                       OR jobs.location IS NOT excluded.location
                       OR jobs.url IS NOT excluded.url
                       OR jobs.posted_at IS NOT excluded.posted_at
                       OR (jobs.ats IS NULL AND excluded.ats IS NOT NULL)
                    RETURNING first_run_id
                    """,
                    {
                        "id": p["id"],
                        "source": p["source"],
                        "external_id": p["external_id"],
                        "company": p.get("company") or "",
                        "title": p.get("title") or "",
                        "location": p.get("location") or "",
                        "url": p.get("url") or "",
                        "ats": p.get("ats"),
                        "board_token": p.get("board_token"),
                        "ats_job_id": p.get("ats_job_id"),
                        "posted_at": p.get("posted_at") or "",
                        "now": now,
                        "run_id": run_id,
                    },
                ).fetchone()
                seen += 1
                # No row back = known posting, nothing changed today: skipped.
                new += row is not None and row["first_run_id"] == run_id
                if jd := p.get("jd"):
                    # The WHERE makes an unchanged (or shorter) JD a no-op: no write.
                    self._conn.execute(
                        "INSERT INTO job_texts (job_id, jd) VALUES (?, ?) "
                        "ON CONFLICT(job_id) DO UPDATE SET jd = excluded.jd "
                        "WHERE length(excluded.jd) > length(job_texts.jd)",
                        (p["id"], jd),
                    )
        return seen, new

    def job_text(self, job_id: str) -> str:
        with self._lock:
            row = self._conn.execute(
                "SELECT jd FROM job_texts WHERE job_id = ?", (job_id,)
            ).fetchone()
        return row["jd"] if row else ""

    def text_lengths(self, job_ids: Iterable[str]) -> dict[str, int]:
        """{job id: length of its saved description} for the ids already known
        (unknown ids are absent; a known job without a description has 0)."""
        ids = list(dict.fromkeys(job_ids))
        out: dict[str, int] = {}
        with self._lock:
            for i in range(0, len(ids), 500):
                chunk = ids[i : i + 500]
                marks = ",".join("?" * len(chunk))
                rows = self._conn.execute(
                    "SELECT j.id, COALESCE(length(t.jd), 0) AS n FROM jobs j "
                    f"LEFT JOIN job_texts t ON t.job_id = j.id WHERE j.id IN ({marks})",
                    chunk,
                ).fetchall()
                out.update({r["id"]: r["n"] for r in rows})
        return out

    def new_job_texts(self, run_id: str, hints: Iterable[str]) -> list[tuple[str, str]]:
        """(job id, url + JD text) for jobs first seen in this run whose text
        mentions any of `hints` (cheap SQL pre-filter for link extraction)."""
        hints = list(hints)
        where = " OR ".join("(j.url LIKE ? OR t.jd LIKE ?)" for _ in hints) or "1"
        params: list[str] = [run_id]
        for h in hints:
            params += [f"%{h}%", f"%{h}%"]
        with self._lock:
            rows = self._conn.execute(
                "SELECT j.id, j.url, COALESCE(t.jd, '') AS jd FROM jobs j "
                "LEFT JOIN job_texts t ON t.job_id = j.id "
                f"WHERE j.first_run_id = ? AND ({where})",
                params,
            ).fetchall()
        return [(r["id"], f"{r['url']}\n{r['jd']}") for r in rows]

    def recent_jobs(self, limit: int = 20, *, run_id: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT id, source, company, title, location, url, first_seen FROM jobs"
        params: list[Any] = []
        if run_id:
            sql += " WHERE first_run_id = ?"
            params.append(run_id)
        sql += " ORDER BY first_seen DESC, id LIMIT ?"
        params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def count_jobs(self) -> int:
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]

    # ---------------------------------------------------------- source health
    def record_round(self, run_id: str, round_no: int, results: list[dict[str, Any]]) -> None:
        """Store one round's source results and update the board registry.

        Known boards: refresh last status and the failure streak; a *discovered*
        board missing RETIRE_AFTER_NOT_FOUND runs in a row is retired.
        Candidates: >= 1 posting -> discovered + active; empty or not found ->
        rejected (probed again after reject_retry_days); error -> nothing, so
        it is simply probed again next run.
        """
        now = self._now()
        with self._lock, self._conn:
            for r in results:
                self._conn.execute(
                    "INSERT OR REPLACE INTO source_runs (run_id, source_id, round, status, "
                    "jobs_seen, jobs_new, error, duration_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        run_id,
                        r["source_id"],
                        round_no,
                        r["status"],
                        r.get("jobs_seen", 0),
                        r.get("jobs_new", 0),
                        r.get("error"),
                        r.get("duration_ms"),
                    ),
                )
                if r.get("kind") != "board":
                    continue
                ats, token, status = r["name"], r["token"], r["status"]
                key = (ats, token_norm(token))
                if r.get("origin") == "candidate":
                    if status == "ok" and r.get("jobs_seen", 0) > 0:
                        board_status = "active"
                    elif status in ("empty", "not_found"):
                        board_status = "rejected"
                    else:
                        continue
                    self._conn.execute(
                        "INSERT INTO boards (ats, token, token_norm, origin, status, found_in, "
                        "added_at, last_checked, last_status) "
                        "VALUES (?, ?, ?, 'discovered', ?, ?, ?, ?, ?) "
                        "ON CONFLICT(ats, token_norm) DO UPDATE SET status = excluded.status, "
                        "last_checked = excluded.last_checked, last_status = excluded.last_status",
                        (ats, token, key[1], board_status, r.get("found_in"), now, now, status),
                    )
                    continue
                self._conn.execute(
                    "UPDATE boards SET last_checked = ?, last_status = ?, "
                    "fail_streak = CASE WHEN ? IN ('ok', 'empty') THEN 0 ELSE fail_streak + 1 END "
                    "WHERE ats = ? AND token_norm = ?",
                    (now, status, status, *key),
                )
                if status == "not_found":
                    self._conn.execute(
                        "UPDATE boards SET status = 'rejected' WHERE ats = ? AND token_norm = ? "
                        "AND origin = 'discovered' AND fail_streak >= ?",
                        (*key, RETIRE_AFTER_NOT_FOUND),
                    )

    def source_runs(self, run_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM source_runs WHERE run_id = ? ORDER BY round, status, source_id",
                (run_id,),
            ).fetchall()
        return [dict(r) for r in rows]
