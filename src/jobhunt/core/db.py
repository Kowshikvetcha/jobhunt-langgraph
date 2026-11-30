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
    # 2 — M1: discovered jobs, the board registry, and per-source health
    """
    -- One row per posting. Facts only: triage results get their own table (M2),
    -- so this schema does not change when the triage rules do.
    CREATE TABLE jobs (
        id           TEXT PRIMARY KEY,   -- "<ats>:<token>:<job id>" or "<feed>:<id>"
        source       TEXT NOT NULL,      -- greenhouse, lever, ..., remotive, remoteok, jobicy
        external_id  TEXT NOT NULL,
        company      TEXT NOT NULL DEFAULT '',
        title        TEXT NOT NULL DEFAULT '',
        location     TEXT NOT NULL DEFAULT '',
        url          TEXT NOT NULL DEFAULT '',
        ats          TEXT,               -- ATS that hosts the application form, if known
        board_token  TEXT,
        ats_job_id   TEXT,
        posted_at    TEXT NOT NULL DEFAULT '',
        first_seen   TEXT NOT NULL,
        last_seen    TEXT NOT NULL,      -- refreshed at most once a day (see core/jobs.py)
        first_run_id TEXT NOT NULL
    );
    CREATE INDEX jobs_first_run ON jobs(first_run_id);
    CREATE INDEX jobs_first_seen ON jobs(first_seen);

    -- Job descriptions live apart from `jobs`: every run touches every job row
    -- (last_seen), and SQLite rewrites a whole row on update. With ~7 KB of JD
    -- text inside each row, that was ~135 MB of writes per run; this way a
    -- re-seen job is a ~300-byte update, and a JD is written only when new or
    -- longer. (Measured in M1: 30 s of commits per run -> see chapter 04.)
    CREATE TABLE job_texts (
        job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
        jd     TEXT NOT NULL         -- plain text
    );

    -- ATS boards to sweep: curated (data/boards.json) or discovered (found as
    -- links in job descriptions and verified by a probe).
    CREATE TABLE boards (
        ats          TEXT NOT NULL,
        token        TEXT NOT NULL,      -- as used in URLs (SmartRecruiters keeps case)
        token_norm   TEXT NOT NULL,      -- lower-case, for de-duplication
        origin       TEXT NOT NULL CHECK (origin IN ('curated', 'discovered')),
        status       TEXT NOT NULL CHECK (status IN ('active', 'rejected')),
        found_in     TEXT,               -- job id whose text linked to it (discovered)
        added_at     TEXT NOT NULL,
        last_checked TEXT,
        last_status  TEXT,
        fail_streak  INTEGER NOT NULL DEFAULT 0,  -- consecutive not_found / error results
        PRIMARY KEY (ats, token_norm)
    );

    CREATE TABLE discover_runs (
        run_id      TEXT PRIMARY KEY,
        started_at  TEXT NOT NULL,
        finished_at TEXT,
        summary     TEXT                 -- JSON
    );

    -- Source health: one row per source per run. A failed fetch is a row with
    -- status 'error', never silently "no jobs".
    CREATE TABLE source_runs (
        run_id      TEXT NOT NULL REFERENCES discover_runs(run_id),
        source_id   TEXT NOT NULL,       -- "greenhouse:acme" or "feed:remotive"
        round       INTEGER NOT NULL,    -- 0 = known sources, 1 = probes of new boards
        status      TEXT NOT NULL CHECK (status IN ('ok', 'empty', 'not_found', 'error')),
        jobs_seen   INTEGER NOT NULL DEFAULT 0,
        jobs_new    INTEGER NOT NULL DEFAULT 0,
        error       TEXT,
        duration_ms INTEGER,
        PRIMARY KEY (run_id, source_id)
    );
    """,
    # 3 — M2: triage verdicts (one row per job: the latest decision and its evidence)
    """
    CREATE TABLE triage (
        job_id        TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
        run_id        TEXT NOT NULL,
        rules_version TEXT NOT NULL,      -- hash of the [triage] settings used
        stage         TEXT NOT NULL CHECK (stage IN ('rules', 'llm', 'judge')),
        verdict       TEXT NOT NULL
                      CHECK (verdict IN ('qualified', 'needs_me', 'skipped', 'pending')),
        reason_code   TEXT NOT NULL,
        reasons       TEXT NOT NULL DEFAULT '[]',  -- JSON list of evidence strings
        work_mode     TEXT,
        work_evidence TEXT,
        years_min     INTEGER,
        years_max     INTEGER,
        year_evidence TEXT,
        stack_score   REAL,
        stack_terms   TEXT,               -- JSON {term: weight}
        fit_score     INTEGER,            -- 0..100, computed from the LLM assessment
        fit           TEXT,               -- JSON FitAssessment
        judge         TEXT,               -- JSON JudgeVerdict (borderline jobs only)
        models        TEXT,               -- JSON {"fit": "...", "judge": "..."}
        updated_at    TEXT NOT NULL
    );
    CREATE INDEX triage_verdict ON triage(verdict, fit_score);
    CREATE INDEX triage_version ON triage(rules_version);

    CREATE TABLE triage_runs (
        run_id      TEXT PRIMARY KEY,
        started_at  TEXT NOT NULL,
        finished_at TEXT,
        summary     TEXT
    );
    """,
    # 4 — M3: one row per application attempt (= one LangGraph thread)
    """
    -- The domain record of each attempt. The graph's own execution state lives in
    -- state/checkpoints.db; this table mirrors what a person needs to see
    -- (stage, what it waits for) so listing pending work never opens a thread.
    CREATE TABLE applications (
        id            INTEGER PRIMARY KEY,
        job_id        TEXT NOT NULL REFERENCES jobs(id),
        attempt       INTEGER NOT NULL,
        thread_id     TEXT NOT NULL UNIQUE,     -- "job:<job id>:<attempt>"
        mode          TEXT NOT NULL CHECK (mode IN ('dry_run', 'live')),
        stage         TEXT NOT NULL
                      CHECK (stage IN ('running', 'waiting', 'done', 'rejected', 'failed')),
        waiting_kind  TEXT,                     -- 'review' | 'approve' while waiting
        waiting_since TEXT,
        outcome       TEXT,                     -- final status, e.g. 'approved_dry_run'
        decision_note TEXT,
        last_error    TEXT,                     -- set when a run stopped on an error
        graph_version TEXT NOT NULL,
        lease_owner   TEXT,                     -- who is running it right now
        lease_until   TEXT,
        created_at    TEXT NOT NULL,
        updated_at    TEXT NOT NULL,
        UNIQUE (job_id, attempt)
    );
    -- At most one open attempt per job: a second `apply` for the same job fails.
    CREATE UNIQUE INDEX applications_one_open ON applications(job_id)
        WHERE stage IN ('running', 'waiting');
    CREATE INDEX applications_stage ON applications(stage);
    """,
    # 5 — M6b: live submit attempts and the security codes already used
    """
    -- One row per live submit attempt (ADR-030). The click is recorded BEFORE it
    -- happens; after it, the attempt is never "failed", only confirmed or
    -- unconfirmed until you say whether it went through.
    CREATE TABLE attempts (
        id                INTEGER PRIMARY KEY,
        application_id    INTEGER NOT NULL REFERENCES applications(id),
        job_id            TEXT NOT NULL REFERENCES jobs(id),
        status            TEXT NOT NULL CHECK (status IN
                          ('started', 'not_sent', 'submit_clicked', 'submit_unconfirmed',
                           'confirmed')),
        packet_hash       TEXT NOT NULL,
        resume_sha        TEXT,
        started_at        TEXT NOT NULL,
        clicked_at        TEXT,
        finished_at       TEXT,
        confirmation_url  TEXT,
        confirmation_text TEXT,
        otp               TEXT,
        detail            TEXT
    );
    -- At most one BLOCKING attempt per job, enforced by SQLite: a job being
    -- submitted, possibly submitted, or confirmed cannot get another attempt.
    -- 'not_sent' does not block, so a refused or never-clicked try can be retried.
    CREATE UNIQUE INDEX attempts_one_blocking ON attempts(job_id)
        WHERE status IN ('started', 'submit_clicked', 'submit_unconfirmed', 'confirmed');
    CREATE INDEX attempts_application ON attempts(application_id);

    CREATE TABLE otp_codes (
        code       TEXT PRIMARY KEY,
        attempt_id INTEGER REFERENCES attempts(id),
        used_at    TEXT NOT NULL
    );
    """,
    # 6 — M8: mail about your applications, and where each job stands
    """
    -- One row per Gmail message the tracker has seen (ADR-037/038). Bodies are
    -- never stored: only the sender, subject, Gmail's snippet and a short quote.
    CREATE TABLE mail (
        id             TEXT PRIMARY KEY,         -- Gmail's message id
        thread_id      TEXT,
        received_at    TEXT NOT NULL,            -- ISO UTC
        sender         TEXT NOT NULL DEFAULT '', -- "Name <address>"
        subject        TEXT NOT NULL DEFAULT '',
        snippet        TEXT NOT NULL DEFAULT '',
        status         TEXT NOT NULL CHECK (status IN
                       ('new', 'ignored', 'pending', 'classified', 'unclassified')),
        reason         TEXT,                     -- why ignored / unclassified / unmatched
        category       TEXT CHECK (category IN ('confirmation', 'rejection', 'interview',
                       'assessment', 'offer', 'recruiter', 'other')),
        company        TEXT,                     -- as the mail names it
        role           TEXT,
        evidence       TEXT,                     -- a short quote from the mail
        job_id         TEXT REFERENCES jobs(id), -- matched (by code, or by you)
        application_id INTEGER REFERENCES applications(id),
        matched_by     TEXT,                     -- how: 'company', 'company+title', 'you'
        run_id         TEXT NOT NULL,
        classified_at  TEXT
    );
    CREATE INDEX mail_status ON mail(status);
    CREATE INDEX mail_job ON mail(job_id);

    CREATE TABLE mail_runs (
        run_id      TEXT PRIMARY KEY,
        started_at  TEXT NOT NULL,
        finished_at TEXT,
        since_epoch INTEGER NOT NULL,            -- read mail received after this
        until_epoch INTEGER,                     -- the newest mail read: the next run's start
        summary     TEXT
    );

    -- Where each job you applied to stands, from its mail. Moves forward only
    -- (applied < confirmation < assessment < interview < offer); a rejection ends it.
    CREATE TABLE job_progress (
        job_id     TEXT PRIMARY KEY REFERENCES jobs(id),
        stage      TEXT NOT NULL,
        stage_at   TEXT NOT NULL,                -- when the mail that set it arrived
        mail_id    TEXT REFERENCES mail(id),
        updated_at TEXT NOT NULL
    );
    """,
    # 7 — M9: decisions made while another process held the thread's lease
    """
    -- The console queues a decision here when the daily run is advancing that
    -- very thread; the run applies it when it is done (ADR-040). A live
    -- approval is never queued: permission to submit belongs to a run you start.
    CREATE TABLE resume_requests (
        id             INTEGER PRIMARY KEY,
        application_id INTEGER NOT NULL REFERENCES applications(id),
        kind           TEXT NOT NULL CHECK (kind IN ('decide', 'answer', 'handoff', 'sent')),
        payload        TEXT NOT NULL,           -- JSON: the decision and its fields
        created_at     TEXT NOT NULL,
        done_at        TEXT,
        result         TEXT                     -- what applying it did
    );
    CREATE INDEX resume_requests_open ON resume_requests(done_at);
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
