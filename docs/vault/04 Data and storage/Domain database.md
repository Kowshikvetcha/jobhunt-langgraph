---
type: storage
tags: [jobhunt/storage, jobhunt/core]
source: src/jobhunt/core/db.py
milestone: M0
aliases: [jobhunt.db, state/jobhunt.db, domain DB]
---

# Domain database

> **`state/jobhunt.db` — the business record: jobs, verdicts, attempts, mail, LLM spend. Plain `sqlite3`, 15 tables, 7 numbered migrations.**

## What it is

The domain DB answers "what happened, and what may be submitted". It is deliberately **not** LangGraph's
checkpoint file: checkpoints record *where a thread is paused*; this file records *outcomes*. Keeping them
apart means old checkpoints can be pruned (`jobhunt prune-threads`) without losing history ([[ADR-009-sqlite]]).

- Path: `Paths.domain_db` → `state/jobhunt.db` ([[core-settings]]).
- Opened by `open_domain_db()` in [[core-db]] = `connect()` + `migrate()`.
- Schema: the `MIGRATIONS` list, version kept in `PRAGMA user_version` → [[Schema migrations]].

## Connection settings (`core/db.py: connect`)

| Setting | Why |
|---|---|
| `PRAGMA journal_mode=WAL` | the console (reader) and the daily run (writer) don't block each other |
| `PRAGMA busy_timeout=10000` | wait 10 s for a lock instead of failing |
| `PRAGMA foreign_keys=ON` | `ON DELETE CASCADE` on `job_texts` / `triage` works |
| `check_same_thread=False` | async nodes hand DB work to `asyncio.to_thread`; each store serialises with its own `threading.Lock` |
| `row_factory = sqlite3.Row` | rows read like dicts |

## Several connections, different durability

`build_services()` in [[core-services]] opens one connection per store, all to the same file:

| Store class | Module | Tables | `synchronous` |
|---|---|---|---|
| `BudgetTracker` | [[core-budget]] | [[table-llm_usage]] | FULL (default) |
| `JobsRepo` (+ `TriageStore` on the same connection) | [[core-jobs]], [[core-triage-store]] | jobs, job_texts, boards, discover_runs, source_runs, triage, triage_runs | **NORMAL** — commits don't wait for the disk; a lost row is re-fetched next run |
| `ApplicationStore` | [[core-applications]] | applications, resume_requests (reads jobs, triage, attempts, job_progress) | FULL |
| `AttemptStore` | [[core-attempts]] | attempts, otp_codes | FULL — a recorded click must survive a power cut |
| `MailStore` | [[core-mail-store]] | mail, mail_runs, job_progress | FULL |

All store methods are synchronous; async nodes call them via `asyncio.to_thread` ([[ADR-005-async-first]]).

## Tables

| Area | Tables |
|---|---|
| Budget (M0) | [[table-llm_usage]] |
| Discover (M1) | [[table-jobs]], [[table-job_texts]], [[table-boards]], [[table-discover_runs]], [[table-source_runs]] |
| Triage (M2) | [[table-triage]], [[table-triage_runs]] |
| Apply (M3) | [[table-applications]] |
| Live submit (M6b) | [[table-attempts]], [[table-otp_codes]] |
| Tracker (M8) | [[table-mail]], [[table-mail_runs]], [[table-job_progress]] |
| Console (M9) | [[table-resume_requests]] |

## Safety rules enforced by the schema

- `applications_one_open` — at most one open attempt per job ([[Partial unique index]], [[ADR-019-applications-table-leases]]).
- `attempts_one_blocking` — at most one blocking submit attempt per job ([[At most once]], [[ADR-030-live-submit-protocol]]).
- `CHECK` constraints on every status / stage / verdict column: a typo in code fails loudly instead of writing junk.

## Gotchas

- JD text lives in [[table-job_texts]], not in `jobs`: SQLite rewrites whole rows, and refreshing `last_seen` on rows carrying ~7 KB of text cost ~135 MB of writes per run ([[Ch04-reliability]]).
- Never share one connection across stores; each has its own lock.

## Related

- [[Storage MOC]]
- [[Schema migrations]]
- [[core-db]]
- [[core-services]]
- [[Checkpoints database]]
- [[lib-sqlite]]
- [[ADR-009-sqlite]]
- [[Test suite#test_core.py]]
