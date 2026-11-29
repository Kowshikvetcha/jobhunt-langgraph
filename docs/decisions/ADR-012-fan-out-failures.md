# ADR-012: Failures in a fan-out: expected ones as data, transient ones retried, the rest to an error handler

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M1 (pattern reused by every later fan-out)

## Context
In a `Send` fan-out, an exception that escapes a task fails the whole
super-step, and with it the run. The old system went the other way: it
swallowed every error and returned `[]`, so "board down" and "no jobs" looked
the same.

## Options considered
1. **`try/except` in every node**, returning an error record. Simple, but the node then hides exceptions from `RetryPolicy`, so it would also have to retry by itself.
2. **Let exceptions escape and fail the run.** Unacceptable: one bad board would block every other board.
3. **Split by kind, and use langgraph 1.2's node-level `error_handler`:**
   - expected outcomes (404) are caught in the node and returned as data;
   - transient errors are raised and retried by `RetryPolicy(retry_on=...)`;
   - anything still failing goes to the error handler, which records it.

## Decision
Option 3, with these specifics, each verified in
`scripts/spikes/send_retry_error_handler.py`:
- `retry_on=(TransientHTTPError, NodeTimeoutError)`. An explicit list replaces the default rule, so timeouts must be listed to be retried.
- `TimeoutPolicy(run_timeout=180)` per attempt, on top of a 30 s timeout per HTTP request.
- The handler returns `Command(update=..., goto="collect")`. It runs as a hidden node with no edges, and without the `goto` a run in which every task failed would never reach `collect`.
- Every outcome is stored in `source_runs`, and per-board failure streaks in `boards` (ADR-013).

## Consequences
- One run always ends with a complete health record, even with no network.
- Error handlers must be trivial. If a handler raises, the run fails.
- M2's per-job LLM fan-out reuses this pattern: budget exhaustion is data, provider 429/5xx are retried, and the rest are recorded per job.

## Links
- https://docs.langchain.com/oss/python/langgraph/use-graph-api (retry policies)
- `langgraph.types.RetryPolicy`, `langgraph.types.TimeoutPolicy`, `langgraph.errors.NodeError`
- `docs/learn/04-reliability.md`, `tests/test_discover_graph.py`
