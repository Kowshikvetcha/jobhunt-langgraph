---
type: adr
tags: [jobhunt/adr, jobhunt/application, jobhunt/storage]
source: docs/decisions/ADR-019-applications-table-leases.md
milestone: M3
aliases: [ADR-019, "ADR 019", Applications table and leases]
---

# ADR-019: An `applications` table mirrors each thread; leases stop two processes advancing one thread

> **One domain row per attempt (stage, what it waits for, outcome, lease), updated by the driver after every run; a 15-minute lease taken with a conditional `UPDATE` before any run.**

## Status
Accepted · **M3** · 2026-11-29

## Context
- The CLI, a scheduled daily run and a web console all touch the same threads.
- "What is waiting for me?" must be cheap; two processes must never resume one thread at once (a double resume could be a double submit).

## Decision
- **`applications` table:** job, attempt, thread id, mode, stage (`running`/`waiting`/`done`/`rejected`/`failed`), what it waits for and since when, outcome, your note, last error, graph version, lease.
- A **partial unique index** allows one open attempt per job.
- After each run the driver copies the thread's position (`aget_state`: interrupts / next) into the row; the graph's `record` node writes the final outcome.
- **Lease:** `UPDATE ... SET lease_owner = me WHERE id = ? AND (lease_owner IS NULL OR lease_until < now OR lease_owner = me)`; 15 minutes; released in `finally`; a crashed holder's lease expires.
- This connection keeps SQLite's default `synchronous=FULL`.

## Alternatives considered
| Option | Verdict |
|---|---|
| Ask the checkpointer (`aget_state` on every thread) | correct but slow; checkpoints are prunable execution state |
| **Domain table + lease** (chosen) | one query to list, atomic claim to run |
| A queue/broker between processes | overkill for one user |

## Consequences / trade-offs
- `jobhunt pending` is one query; only `review`/`approve` open a thread.
- Your approve/reject decisions and notes accumulate as labelled data for evaluating triage.
- Deferred to M9 and since done: when the lease is held, the console queues the resume in `resume_requests` for the runner (see [[ADR-040-web-console]]); the CLI is told to try again.

## Where in the code
- [[core-applications]] — `take_lease`, `release_lease`, `LEASE_SECONDS`, stages
- [[core-db]] — migration 4
- [[apply-driver]] — `_run` syncs the row, takes the lease
- [[apply-nodes]] — `record`
- [[table-applications]]
- [[Test suite#test_application.py]] — `test_lease_blocks_a_second_runner`, `test_one_open_attempt_per_job_and_new_thread_per_attempt`

## Concepts
- [[Leases]] · [[Partial unique index]] · [[Application stages]]
- [[Threads]] — what each row mirrors
- [[Resume requests queue]] — what the loser does (M9)

## Related ADRs
- [[ADR-018-thread-per-attempt]] — the threads being mirrored
- [[ADR-009-sqlite]] — domain DB is the truth
- [[ADR-039-daily-runner]] · [[ADR-040-web-console]] — the other processes

## Related
- [[Decisions MOC]]
- [[Ch08-interrupts]]
- [[Ch16-serving-graphs]]
- [[CLI reference#jobhunt pending]]
