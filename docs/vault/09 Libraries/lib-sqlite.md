---
type: library
tags: [jobhunt/library, jobhunt/storage]
source: src/jobhunt/core/db.py, src/jobhunt/core/http.py
milestone: M0
aliases: [SQLite, sqlite-vec, WAL]
---

# lib-sqlite

> **SQLite, the only database. It holds five separate files under `state/`, all opened with WAL. The domain DB uses plain `sqlite3` with numbered migrations.**

## Version
- The engine ships with Python's `sqlite3` module (`jobhunt doctor` reported 3.50.4 at M0). The `sqlite-vec` extension (locked 0.1.9) comes with [[lib-langgraph-checkpoint-sqlite]].

## Why
- [[ADR-009-sqlite]]: one user and no services to run. Separate files mean old checkpoints can be pruned without touching history. Postgres stays the upgrade path.

## The files
| File | Opened by | Note |
|---|---|---|
| `jobhunt.db` | [[core-db]] `open_domain_db` | [[Domain database]] |
| `checkpoints.db` | `AsyncSqliteSaver` ([[apply-driver]]) | [[Checkpoints database]] |
| `store.db` | `AsyncSqliteStore` + sqlite-vec | [[Store database]] |
| `http_cache.db` | [[core-http]] `HttpCache` | [[HTTP cache database]] |
| `llm_cache.db` | LangGraph `SqliteCache` ([[cli]], [[runner]]) | [[LLM cache database]] |

## Features relied on
- `PRAGMA journal_mode=WAL` (the console reads while the runner writes), `busy_timeout=10000` and `foreign_keys=ON` on every domain connection. `check_same_thread=False` lets work move to `asyncio.to_thread`, with a lock in each store.
- `PRAGMA user_version` holds the migration number. Each migration and its version bump run in one transaction ([[Schema migrations]]).
- **Partial unique indexes**: `applications_one_open ... WHERE stage IN ('running','waiting')` and `attempts_one_blocking ... WHERE status IN (...)`. Even raw SQL can't insert a second open attempt.
- `jobhunt doctor` loads sqlite-vec with `enable_load_extension` and runs `vec_version()`.

## Gotchas
- `SqliteCache` has no `close()`, so on Windows its file stays locked until garbage collection.
- Single-writer: the runner and the console coordinate with leases ([[Leases]]).

## Related
- [[Storage MOC]]
- [[Partial unique index]]
- [[lib-python-stdlib]]
- [[Test suite#test_attempts.py]]
- [[Test suite#test_core.py]]
