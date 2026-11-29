# ADR-019: An `applications` table mirrors each thread; leases stop two processes advancing one thread

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M3

## Context
The CLI now, a scheduled daily run and a web console later all touch the same
threads. "What is waiting for me?" must be cheap, and two processes must never
resume the same thread at once (a double resume could mean a double submit).

## Options considered
1. **Ask the checkpointer**: open every thread with `aget_state` to find pending interrupts. Correct but slow, and checkpoints are execution state, prunable.
2. **A domain table** with one row per attempt, updated by the driver after every run, plus a **lease** taken with a conditional UPDATE before any run.
3. **A queue/broker** between processes. Overkill for one user.

## Decision
Option 2.
- `applications`: job, attempt, thread id, mode, stage (`running`/`waiting`/`done`/`rejected`/`failed`), what it waits for and since when, outcome, your note, last error, graph version, lease.
- A partial unique index allows one open attempt per job.
- After each run the driver copies the thread's position (`aget_state`: interrupts / next) into the row; the graph's `record` node writes the final outcome.
- Lease: `UPDATE ... SET lease_owner = me WHERE id = ? AND (lease_owner IS NULL OR lease_until < now OR lease_owner = me)`; 15 minutes; released in `finally`; a crashed holder's lease expires.
- This connection keeps SQLite's default `synchronous=FULL` (these rows will record submits).

## Consequences
- `jobhunt pending` is one query; only `review`/`approve` open a thread.
- Your approve/reject decisions and notes accumulate as labelled data for evaluating triage (M10).
- Deferred to M9 (with the runner): when the lease is held, queue the resume in a `resume_requests` table for the runner to apply; today the second process is told to try again.

## Links
- `src/jobhunt/core/applications.py`, `src/jobhunt/core/db.py` (migration 4)
- `tests/test_application.py` (`test_lease_blocks_a_second_runner`, `test_one_open_attempt_per_job_and_new_thread_per_attempt`)
