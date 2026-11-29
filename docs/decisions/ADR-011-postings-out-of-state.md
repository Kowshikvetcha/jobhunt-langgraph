# ADR-011: Postings go straight to the database; graph state carries only counts

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M1

## Context
One discover run sees ~19,000 postings, about 135 MB of job-description text.
The textbook map-reduce returns each item's data to the graph, merges it with a
reducer, and persists it in the reduce step. Here that would put 135 MB into:
- the graph state;
- every LangSmith trace (inputs and outputs of each node);
- every checkpoint, once graphs are checkpointed (M3).

## Options considered
1. **Textbook map-reduce:** fetch tasks return postings, `collect` writes them. Clean, but heavy.
2. **Persist in the map step:** each fetch task upserts its own postings and returns `{status, jobs_seen, jobs_new}`.
3. **Stage to files** and pass paths through state. Adds cleanup work and gains nothing over option 2.

## Decision
**Option 2.** `fetch_source` writes postings with an **idempotent** upsert
(`ON CONFLICT DO UPDATE ... RETURNING`), so a retried task can't duplicate
anything. Graph state holds source ids, statuses and counts only.

The same measurement-driven review shaped the schema:
- **Job descriptions live in `job_texts`, apart from `jobs`.** SQLite rewrites
  the whole row on update, and every run touches every job (`last_seen`).
- **An unchanged job is touched at most once a day.**
- **The jobs connection uses `PRAGMA synchronous=NORMAL`** (with WAL). A power
  cut can lose the last commits but never corrupts the file, and this data can
  be fetched again.

Measured on the first real runs (115 sources, ~19,000 postings):

| | before | after |
|---|---|---|
| network run (`--fresh`) | 52 s | 37 s |
| re-run, same day (cached) | 46 s | 12 s |
| HTTP cache file | 243 MB | 25 MB |

## Consequences
- The map step has a side effect, so it **must stay idempotent**. A test re-runs discover and asserts zero new jobs.
- Records that must survive a power cut (submit attempts, M6) use a connection with the default `synchronous=FULL`.
- Later graphs (triage, M2) read job text from the database by id, never from state.

## Links
- https://www.sqlite.org/pragma.html#pragma_synchronous
- https://www.sqlite.org/lang_upsert.html, https://www.sqlite.org/lang_returning.html
- `src/jobhunt/core/jobs.py`, `src/jobhunt/core/db.py` (migration 2)
