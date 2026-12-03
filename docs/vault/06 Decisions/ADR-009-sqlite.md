---
type: adr
tags: [jobhunt/adr, jobhunt/foundations, jobhunt/storage]
source: docs/decisions/ADR-009-sqlite.md
milestone: M0
aliases: [ADR-009, "ADR 009", SQLite decision]
---

# ADR-009: SQLite for all local state; domain DB separate from checkpoints

> **Separate SQLite files under `state/` — domain record, checkpoints, Store, HTTP cache — all in WAL mode with `busy_timeout`; the domain DB is the source of truth, checkpoints are execution state.**

## Status
Accepted · **M0** (domain DB); checkpointer in M3, Store in M4 · 2026-11-29

## Context
- Needed: a business record (jobs, attempts, outcomes, spend), LangGraph checkpoints (threads paused for days), and a long-term Store with vector search (the answer bank).
- One user, one machine, Windows.

## Decision
- SQLite, separate files under `state/`: `jobhunt.db` (domain), `checkpoints.db` (M3), `store.db` (M4), `http_cache.db` (M1).
- Every connection uses WAL and `busy_timeout`.
- The domain DB uses plain `sqlite3` with numbered migrations tracked in `PRAGMA user_version`.
- **Domain DB = truth.** Dashboards and "may this be submitted?" read the domain DB, so old checkpoints can be pruned without losing history.

## Alternatives considered
| Option | Verdict |
|---|---|
| Postgres (Docker) for everything | the docs' production path, but async psycopg cannot run on the Windows Proactor loop async Playwright needs, and it adds a service |
| **SQLite for everything** (chosen) | `AsyncSqliteSaver`, `AsyncSqliteStore` (sqlite-vec) from `langgraph-checkpoint-sqlite`; zero services; one folder to back up |
| One file for all vs **separate files** (chosen) | separate files keep execution state prunable and the domain record clean |

## Consequences / trade-offs
- M0 verified `sqlite-vec` loads in the project's Python (`jobhunt doctor`).
- Single-writer SQLite is fine for one user; runner and console coordinate with leases (M3).
- Postgres stays the documented upgrade path if this ever runs as a service.

## Where in the code
- [[core-db]] — connections, pragmas, migrations
- [[Domain database]] · [[Checkpoints database]] · [[Store database]] · [[HTTP cache database]]
- [[Schema migrations]] — `user_version`
- [[apply-driver]] — opens the checkpointer and Store

## Concepts
- [[Checkpointer]] — execution state
- [[Store]] — long-term memory
- [[Leases]] — coordination over one SQLite file

## Related ADRs
- [[ADR-011-postings-out-of-state]] — `synchronous=NORMAL` for refetchable data
- [[ADR-018-thread-per-attempt]] — the checkpointer in use
- [[ADR-019-applications-table-leases]] — the domain mirror of each thread
- [[ADR-021-answer-bank-store]] — the Store in use

## Related
- [[Decisions MOC]]
- [[Storage MOC]]
- [[lib-sqlite]]
- [[lib-langgraph-checkpoint-sqlite]]
- [[Ch07-checkpoints-threads]]
