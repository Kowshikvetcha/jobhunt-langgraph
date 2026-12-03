---
type: adr
tags: [jobhunt/adr, jobhunt/discover, jobhunt/storage]
source: docs/decisions/ADR-011-postings-out-of-state.md
milestone: M1
aliases: [ADR-011, "ADR 011", Postings out of state]
---

# ADR-011: Postings go straight to the database; graph state carries only counts

> **Each `fetch_source` task upserts its own postings idempotently and returns `{status, jobs_seen, jobs_new}`; job descriptions live in their own `job_texts` table.**

## Status
Accepted · **M1** · 2026-11-29

## Context
- One discover run sees ~19,000 postings, ~135 MB of JD text.
- Textbook map-reduce returns items to the graph and persists them in the reduce step — that would put 135 MB into graph state, every LangSmith trace, and (from M3) every checkpoint.

## Decision
- **Persist in the map step:** `fetch_source` writes with `INSERT ... ON CONFLICT DO UPDATE ... RETURNING`, so a retried task never duplicates anything. State holds source ids, statuses and counts only.
- The same measurement-driven review shaped the schema:
  - JD text lives in **`job_texts`**, apart from `jobs` (SQLite rewrites the whole row on update; every run touches every job's `last_seen`).
  - An unchanged job is touched **at most once a day**.
  - The jobs connection uses **`PRAGMA synchronous=NORMAL`** with WAL (a power cut can lose the last commits but never corrupts the file; the data can be refetched).

| Measured (115 sources, ~19,000 postings) | before | after |
|---|---|---|
| network run (`--fresh`) | 52 s | 37 s |
| same-day re-run (cached) | 46 s | 12 s |
| HTTP cache file | 243 MB | 25 MB |

## Alternatives considered
| Option | Verdict |
|---|---|
| Textbook map-reduce (`collect` writes) | clean but heavy in state, traces and checkpoints |
| **Persist in the map step** (chosen) | small state, idempotent side effect |
| Stage to files, pass paths | cleanup work, nothing gained over the above |

## Consequences / trade-offs
- The map step has a side effect, so it **must stay idempotent** — a test re-runs discover and asserts zero new jobs.
- Records that must survive a power cut (submit attempts, M6) keep `synchronous=FULL`.
- Later graphs (triage) read JD text from the DB by id, never from state.

## Where in the code
- [[core-jobs]] — `upsert_postings`, `record_round`
- [[core-db]] — migration 2
- [[discover-nodes]] — `fetch_source` writes, returns counts
- [[discover-state]] — the `results` reducer holds records, not postings
- [[table-jobs]] · [[table-job_texts]]
- [[Test suite#test_discover_graph.py]]

## Concepts
- [[Send fan-out]] — the map step
- [[State and reducers]] — what goes through the reducer
- [[RetryPolicy]] — why the write must be idempotent
- [[Checkpointer]] — the cost this avoids from M3

## Related ADRs
- [[ADR-010-http-client]] — node retries re-run the whole fetch
- [[ADR-007-tracing]] — small state keeps traces small
- [[ADR-038-mail-privacy]] — same rule for mail bodies
- [[ADR-030-live-submit-protocol]] — the `FULL` connection for attempts

## Related
- [[Decisions MOC]]
- [[Ch03-parallelism]]
- [[Ch04-reliability]]
- [[Discover (graph)]]
- [[Domain database]]
