---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/storage]
source: src/jobhunt/core/db.py
milestone: M0
aliases: [core/db.py, jobhunt.core.db, MIGRATIONS, open_domain_db, migrate]
---

# core/db.py

> **The domain database `state/jobhunt.db`: plain `sqlite3`, the project's connection settings (WAL, busy timeout, foreign keys), and seven numbered migrations tracked in `PRAGMA user_version`.**

## Purpose

The **business record**: jobs, verdicts, attempts, outcomes, mail, LLM spend. It is deliberately not LangGraph's checkpoint database: checkpoints are *execution state* (where a thread paused, what each node wrote) and can be pruned; this file is what dashboards query and what decides whether something may be submitted ([[ADR-009-sqlite]]). Every schema change is one numbered migration that runs once.

## Where it sits

- **Called by:** [[core-services]] (`open_domain_db` once per store connection), tests (`connect`, `migrate`, `open_domain_db`).
- **Calls:** `sqlite3` only.
- **Tables used by:** [[core-budget]], [[core-jobs]], [[core-triage-store]], [[core-applications]], [[core-attempts]], [[core-mail-store]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `MIGRATIONS` | list of SQL scripts | migration *n* is `MIGRATIONS[n-1]`; never edited once shipped, only appended to |
| `connect(path)` | function | `sqlite3.connect(timeout=10, check_same_thread=False)`, `Row` factory, `journal_mode=WAL`, `busy_timeout=10000`, `foreign_keys=ON` |
| `migrate(conn)` | function | runs every migration above `user_version`, each in its own transaction with its version bump |
| `open_domain_db(path)` | function | `connect` + `migrate` |

### The migrations

| # | Milestone | Creates |
|---|---|---|
| 1 | M0 | [[table-llm_usage]] |
| 2 | M1 | [[table-jobs]], [[table-job_texts]], [[table-boards]], [[table-discover_runs]], [[table-source_runs]] |
| 3 | M2 | [[table-triage]], [[table-triage_runs]] |
| 4 | M3 | [[table-applications]] with the partial unique index `applications_one_open` (one running/waiting attempt per job) |
| 5 | M6b | [[table-attempts]] with `attempts_one_blocking` (one blocking attempt per job), [[table-otp_codes]] |
| 6 | M8 | [[table-mail]], [[table-mail_runs]], [[table-job_progress]] |
| 7 | M9 | [[table-resume_requests]] |

## How it works

`migrate` reads `PRAGMA user_version`, skips what is applied, and for each pending script runs `BEGIN; <sql>; PRAGMA user_version=n; COMMIT;` through `executescript`, so the schema change and the version bump commit together or not at all (rolled back on error). Details per table: [[Schema migrations]].

## Design decisions

- [[ADR-009-sqlite]] — SQLite for all local state; domain DB separate from checkpoints; migrations in `user_version`.
- [[ADR-011-postings-out-of-state]] — `job_texts` apart from `jobs` (the comment in migration 2 measures why).
- [[ADR-019-applications-table-leases]] — migration 4 and its partial unique index.
- [[ADR-030-live-submit-protocol]] — migration 5's blocking index.
- [[ADR-037-tracker-rules-batched-llm-code-match]] / [[ADR-038-mail-privacy]] — migration 6 stores no mail bodies.
- [[ADR-040-web-console]] — migration 7, the request queue.

## Concepts used

[[Partial unique index]] · [[Write-ahead record]] · [[Attempt lifecycle]] · [[Leases]] · [[Resume requests queue]] · [[Job progress stages]]

## Libraries

[[lib-sqlite]] · [[lib-python-stdlib]] (`sqlite3`)

## Config and data

Writes the [[Domain database]] (`state/jobhunt.db`, path from `Paths.domain_db` in [[core-settings]]).

## Tests

[[Test suite#test_core.py]] (`test_migrations_are_idempotent`), [[Test suite#test_jobs_repo.py]], [[Test suite#test_attempts.py]], [[Test suite#test_tracker.py]].

## Gotchas

- **Not the checkpoint database** (LEARN): deleting old checkpoints loses no history, because the record lives here.
- `check_same_thread=False`: async code hands DB work to worker threads; each store serialises its connection with its own lock.
- WAL means readers (the console) never block the writer (the runner), and vice versa.
- The SQL comment on `applications.waiting_kind` still says `'review' | 'approve'`; the code also writes `questions`, `handoff` and `check_sent`.
- `job_texts` was split out after measuring ~135 MB of row rewrites per run when the JD sat inside `jobs` ([[Ch04-reliability]]).

## Related

- [[Domain database]]
- [[Schema migrations]]
- [[core-services]]
- [[core-applications]]
- [[core-attempts]]
- [[ADR-009-sqlite]]
- [[Storage MOC]]
- [[pkg-core]]
