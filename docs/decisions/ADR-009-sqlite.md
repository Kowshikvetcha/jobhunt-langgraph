# ADR-009: SQLite for all local state; domain DB separate from checkpoints

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M0 (domain DB); checkpointer in M3, Store in M4

## Context
The system needs: a business record (jobs, attempts, outcomes, spend), LangGraph
checkpoints (paused threads that can wait days), and a long-term Store with
vector search (the answer bank). One user, one machine, Windows.

## Options considered
1. **Postgres (Docker) for everything** — the docs' production path (`PostgresSaver`, `PostgresStore` + pgvector). But async psycopg cannot run on the Windows Proactor loop that async Playwright needs, and it adds a service to keep running.
2. **SQLite for everything** — `AsyncSqliteSaver`, `AsyncSqliteStore` (sqlite-vec) from `langgraph-checkpoint-sqlite`; zero services; one folder to back up.
3. **One database file for all three** vs **separate files**.

## Decision
SQLite, in separate files under `state/`:
`jobhunt.db` (domain record), `checkpoints.db` (M3), `store.db` (M4),
`http_cache.db` (M1). Every connection uses WAL and `busy_timeout`.
The domain DB uses plain `sqlite3` with numbered migrations tracked in
`PRAGMA user_version`.

The **domain DB is the source of truth**; checkpoints are execution state.
Dashboards and "may this be submitted?" decisions read the domain DB, so old
checkpoints can be pruned without losing history.

## Consequences
- M0 verified `sqlite-vec` loads in the project's Python (`jobhunt doctor`).
- Single-writer SQLite is fine for one user; the runner and the console coordinate with leases (M3).
- Postgres remains the documented upgrade path if this ever runs as a service.

## Links
- https://docs.langchain.com/oss/python/langgraph/checkpointers
- https://docs.langchain.com/oss/python/langgraph/stores
- `src/jobhunt/core/db.py`
