"""Live submit attempts: the fail-closed protocol (ported from jh/store.py, ADR-030).

    claim()        -> 'started'           before anything else; SQLite refuses a
                                          second BLOCKING attempt for the same job
    mark_clicked() -> 'submit_clicked'    written (synchronous=FULL) BEFORE the click
    finish()       -> 'confirmed'         the site said "thank you"
                   -> 'submit_unconfirmed' clicked, but no confirmation seen
                   -> 'not_sent'          refused before the click (nothing sent)
    resolve()      -> 'confirmed' / 'not_sent'   your answer to "did it go through?"
    withdrawn()    -> 'not_sent'          Naukri only (M7, ADR-036): the question
                                          drawer was closed before its last Save AND
                                          the job page shows "Apply" again

Rules:
* A clicked attempt is never "failed": after the click, every error means
  "unconfirmed", and only you can turn that into confirmed or not_sent. The
  one exception is withdrawn(), which needs the site's own evidence: the job
  page offering "Apply" again, read after the drawer was closed.
* 'not_sent' is the only end state that does not block the job: a refused or
  never-clicked try may be retried; a confirmed job is never applied to again.
* A 'started' attempt older than `stale_started_minutes` never clicked (the
  click is recorded first), so it is closed as 'not_sent'.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
import threading
from typing import Any

from jobhunt.core.jobs import utc_now

BLOCKING = ("started", "submit_clicked", "submit_unconfirmed", "confirmed")
HUMAN_ONLY = ("submit_clicked", "submit_unconfirmed")
LEGAL_SUFFIXES = {"inc", "incorporated", "llc", "ltd", "limited", "pvt", "private", "plc",
                  "gmbh", "corp", "corporation", "co", "company", "sa", "ag", "bv", "group",
                  "technologies", "technology", "labs"}  # fmt: skip


class AttemptBlocked(Exception):
    """The job already has an attempt that blocks another one."""

    def __init__(self, existing: dict[str, Any]) -> None:
        self.existing = existing
        super().__init__(
            f"attempt #{existing['id']} on {existing['job_id']} is {existing['status']}"
        )


def normalize_company(name: str) -> str:
    words = re.findall(r"[a-z0-9]+", (name or "").lower())
    while words and words[-1] in LEGAL_SUFFIXES:
        words.pop()
    return " ".join(words)


def normalize_title(title: str) -> str:
    t = re.sub(r"\([^)]*\)", " ", (title or "").lower())  # requisition codes "(R14369)"
    return " ".join(re.findall(r"[a-z0-9+#]+", t))


class AttemptStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn  # default synchronous=FULL: a recorded click survives a crash
        self._lock = threading.Lock()

    # ------------------------------------------------------------- protocol
    def expire_stale(self, job_id: str, minutes: int) -> int:
        cutoff = (dt.datetime.now(dt.UTC) - dt.timedelta(minutes=minutes)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE attempts SET status = 'not_sent', finished_at = ?, "
                "detail = 'stale: the process stopped before any click' "
                "WHERE job_id = ? AND status = 'started' AND started_at < ?",
                (utc_now(), job_id, cutoff),
            )
        return cur.rowcount

    def claim(self, application_id: int, job_id: str, packet_hash: str,
              resume_sha: str = "") -> dict[str, Any]:  # fmt: skip
        """A new 'started' attempt, or AttemptBlocked with the attempt in the way."""
        with self._lock, self._conn:
            try:
                cur = self._conn.execute(
                    "INSERT INTO attempts (application_id, job_id, status, packet_hash, "
                    "resume_sha, started_at) VALUES (?, ?, 'started', ?, ?, ?)",
                    (application_id, job_id, packet_hash, resume_sha, utc_now()),
                )
            except sqlite3.IntegrityError:
                existing = None
            else:
                existing = cur.lastrowid
        if existing is None:
            blocker = self.blocking_for_job(job_id)
            raise AttemptBlocked(blocker or {"id": "?", "job_id": job_id, "status": "blocking"})
        return self.get(existing)

    def record_manual(self, application_id: int, job_id: str, packet_hash: str,
                      resume_sha: str = "", note: str = "") -> dict[str, Any]:  # fmt: skip
        """You applied by hand (M6c handoff): a 'confirmed' attempt, so the job
        is never applied to again. Safe to repeat: the application's own
        record is returned; another blocking attempt raises AttemptBlocked."""
        mine = self.latest_for_application(application_id)
        if mine and mine["status"] == "confirmed":
            return mine
        now = utc_now()
        detail = "applied by hand" + (f": {note}" if note else "")
        with self._lock, self._conn:
            try:
                cur = self._conn.execute(
                    "INSERT INTO attempts (application_id, job_id, status, packet_hash, "
                    "resume_sha, started_at, clicked_at, finished_at, detail) "
                    "VALUES (?, ?, 'confirmed', ?, ?, ?, ?, ?, ?)",
                    (application_id, job_id, packet_hash, resume_sha, now, now, now, detail),
                )
            except sqlite3.IntegrityError:
                new_id = None
            else:
                new_id = cur.lastrowid
        if new_id is None:
            blocker = self.blocking_for_job(job_id)
            raise AttemptBlocked(blocker or {"id": "?", "job_id": job_id, "status": "blocking"})
        return self.get(new_id)

    def mark_clicked(self, attempt_id: int) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE attempts SET status = 'submit_clicked', clicked_at = ? "
                "WHERE id = ? AND status = 'started'",
                (utc_now(), attempt_id),
            )

    def finish(self, attempt_id: int, status: str, **fields: Any) -> None:
        if status not in ("not_sent", "submit_unconfirmed", "confirmed"):
            raise ValueError(f"cannot finish an attempt as {status}")
        allowed = {"confirmation_url", "confirmation_text", "otp", "detail"}
        if bad := set(fields) - allowed:
            raise ValueError(f"cannot set {bad}")
        if status == "not_sent":  # never after a click
            guard = "status = 'started'"
        else:
            guard = "status IN ('submit_clicked', 'submit_unconfirmed')"
        sets = "".join(f", {k} = :{k}" for k in fields)
        with self._lock, self._conn:
            cur = self._conn.execute(
                f"UPDATE attempts SET status = :status, finished_at = :now{sets} "
                f"WHERE id = :id AND {guard}",
                {**fields, "status": status, "now": utc_now(), "id": attempt_id},
            )
        if cur.rowcount != 1:
            raise ValueError(f"attempt #{attempt_id} cannot become {status} from its status")

    def withdrawn(self, attempt_id: int, evidence: str) -> None:
        """A Naukri drawer closed before its last Save, and the job page offers
        "Apply" again: Naukri itself says nothing was sent (ADR-036). Only from
        'submit_clicked', and only with that evidence written down."""
        if not evidence.strip():
            raise ValueError("withdrawn() needs the page's evidence")
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE attempts SET status = 'not_sent', finished_at = ?, detail = ? "
                "WHERE id = ? AND status = 'submit_clicked'",
                (utc_now(), f"withdrawn before the last Save: {evidence}"[:900], attempt_id),
            )
        if cur.rowcount != 1:
            raise ValueError(f"attempt #{attempt_id} is not a recorded click to withdraw")

    def resolve(self, attempt_id: int, status: str, note: str = "") -> None:
        """Your answer to "did it go through?" — only for clicked, unconfirmed attempts."""
        if status not in ("confirmed", "not_sent"):
            raise ValueError("an attempt resolves to confirmed or not_sent")
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE attempts SET status = ?, finished_at = ?, "
                "detail = COALESCE(detail || ' | ', '') || ? "
                f"WHERE id = ? AND status IN {HUMAN_ONLY}",
                (status, utc_now(), f"resolved by you: {status} {note}".strip(), attempt_id),
            )
        if cur.rowcount != 1:
            raise ValueError(f"attempt #{attempt_id} is not waiting for your answer")

    # --------------------------------------------------------------- queries
    def get(self, attempt_id: int) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM attempts WHERE id = ?",
                                     (attempt_id,)).fetchone()  # fmt: skip
        if row is None:
            raise KeyError(f"no attempt #{attempt_id}")
        return dict(row)

    def latest_for_application(self, application_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM attempts WHERE application_id = ? ORDER BY id DESC LIMIT 1",
                (application_id,),
            ).fetchone()
        return dict(row) if row else None

    def blocking_for_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                f"SELECT * FROM attempts WHERE job_id = ? AND status IN {BLOCKING} "
                "ORDER BY id DESC LIMIT 1",
                (job_id,),
            ).fetchone()
        return dict(row) if row else None

    def open_blockers(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM attempts WHERE status IN {HUMAN_ONLY} ORDER BY id"
            ).fetchall()
        return [dict(r) for r in rows]

    def already_applied(self, job_id: str, company: str, title: str) -> dict[str, Any] | None:
        """A confirmed attempt for the same company and title under ANOTHER job id
        (the same posting listed twice). Same job id: the unique index handles it."""
        want = (normalize_company(company), normalize_title(title))
        with self._lock:
            rows = self._conn.execute(
                "SELECT a.*, j.company, j.title FROM attempts a JOIN jobs j ON j.id = a.job_id "
                "WHERE a.status = 'confirmed' AND a.job_id <> ?",
                (job_id,),
            ).fetchall()
        for r in rows:
            if (normalize_company(r["company"]), normalize_title(r["title"])) == want:
                return dict(r)
        return None

    def listing(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT a.*, j.company, j.title FROM attempts a JOIN jobs j ON j.id = a.job_id "
                "ORDER BY a.id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------- security codes
    def otp_used(self) -> set[str]:
        with self._lock:
            return {r[0] for r in self._conn.execute("SELECT code FROM otp_codes").fetchall()}

    def record_otp(self, code: str, attempt_id: int) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO otp_codes (code, attempt_id, used_at) VALUES (?, ?, ?)",
                (code, attempt_id, utc_now()),
            )
