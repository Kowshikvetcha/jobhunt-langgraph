---
type: storage
tags: [jobhunt/storage, jobhunt/core]
source: src/jobhunt/core/db.py
milestone: M0
aliases: [MIGRATIONS, user_version, migrate()]
---

# Schema migrations

> **How the domain database grows: an append-only list of SQL scripts, each run once, the version kept in `PRAGMA user_version`.**

## Mechanism (`core/db.py`)

- `MIGRATIONS: list[str]` — entry *n* (counting from 1) is migration *n*.
- `migrate(conn)` reads `PRAGMA user_version` and runs every later entry as
  `BEGIN; <sql>; PRAGMA user_version=<n>; COMMIT;` through `executescript`, rolling back on error.
- The schema change and the version bump commit **together or not at all**.
- `open_domain_db()` calls it on every open, so any command upgrades an old file in place.
- No ORM, no Alembic: a dozen tables, one file, one process family ([[ADR-009-sqlite]]).

## The seven migrations

| # | Milestone | Adds | Why then |
|---|---|---|---|
| 1 | M0 | [[table-llm_usage]] + index `llm_usage_day` | daily budget from the first LLM call ([[ADR-008-llm-budget]]) |
| 2 | M1 | [[table-jobs]], [[table-job_texts]], [[table-boards]], [[table-discover_runs]], [[table-source_runs]] | discover graph, board registry, source health ([[ADR-013-board-registry]]) |
| 3 | M2 | [[table-triage]], [[table-triage_runs]] | verdicts kept apart from job facts ([[ADR-014-rules-first-llm-facts]]) |
| 4 | M3 | [[table-applications]] + partial unique `applications_one_open` | thread per attempt, leases ([[ADR-018-thread-per-attempt]], [[ADR-019-applications-table-leases]]) |
| 5 | M6b | [[table-attempts]] + partial unique `attempts_one_blocking`, [[table-otp_codes]] | live submit protocol ([[ADR-030-live-submit-protocol]], [[ADR-031-gmail-security-codes]]) |
| 6 | M8 | [[table-mail]], [[table-mail_runs]], [[table-job_progress]] | tracker ([[ADR-037-tracker-rules-batched-llm-code-match]], [[ADR-038-mail-privacy]]) |
| 7 | M9 | [[table-resume_requests]] | console decisions while a thread is leased ([[ADR-040-web-console]]) |

## Rules for adding one

1. Append a new string; **never edit** a migration that has shipped — existing files would not re-run it.
2. Keep one logical change per entry; SQL comments document each column.
3. Any test that opens a fresh DB under `tmp_path` runs every migration — see [[Test suite#test_core.py]].

## The other SQLite files don't use this

- [[HTTP cache database]] — its own `VERSION` constant in `user_version`; a mismatch drops the table (the cache is disposable).
- [[Checkpoints database]], [[Store database]], [[LLM cache database]] — schemas owned by LangGraph libraries.

## Related

- [[Domain database]]
- [[core-db]]
- [[Storage MOC]]
- [[lib-sqlite]]
- [[ADR-009-sqlite]]
- [[Milestones and timeline]]
