---
type: adr
tags: [jobhunt/adr, jobhunt/discover, jobhunt/reliability]
source: docs/decisions/ADR-012-fan-out-failures.md
milestone: M1
aliases: [ADR-012, "ADR 012", Fan-out failures]
---

# ADR-012: Failures in a fan-out — expected as data, transient retried, the rest to an error handler

> **Expected outcomes (404) are caught and returned as data; transient errors raise and are retried by `RetryPolicy`; anything still failing goes to a node `error_handler` that records it and jumps to `collect`.**

## Status
Accepted · **M1** (pattern reused by every later fan-out) · 2026-11-29

## Context
- In a `Send` fan-out, an exception that escapes one task fails the whole super-step — and the run.
- The old system swallowed every error and returned `[]`, so "board down" and "no jobs" looked the same.

## Decision
Split failures by kind and use langgraph 1.2's node-level `error_handler`. Each detail verified in `scripts/spikes/send_retry_error_handler.py`:
- `retry_on=(TransientHTTPError, NodeTimeoutError)` — an explicit list **replaces** the default rule, so timeouts must be listed to be retried.
- `TimeoutPolicy(run_timeout=180)` per attempt, on top of a 30 s timeout per HTTP request.
- The handler returns `Command(update=..., goto="collect")`: it runs as a hidden node with no edges, and without the `goto` a run where every task failed would never reach `collect`.
- Every outcome goes to `source_runs`; per-board failure streaks to `boards` ([[ADR-013-board-registry]]).

## Alternatives considered
| Option | Verdict |
|---|---|
| `try/except` in every node | hides exceptions from `RetryPolicy`; the node would have to retry by itself |
| Let exceptions fail the run | one bad board would block every other board |
| **Split by kind + `error_handler`** (chosen) | each failure handled by the right layer |

## Consequences / trade-offs
- A run always ends with a complete health record, even with no network.
- Error handlers must be trivial: if a handler raises, the run fails.
- M2's per-job LLM fan-out reuses it: budget exhaustion is data, provider 429/5xx retried, the rest recorded per job. M7's `scan_site` and M8's `classify` reuse the handler pattern too.

## Where in the code
- [[discover-graph]] — `FETCH_RETRY`, `FETCH_TIMEOUT`, `error_handler=`
- [[discover-nodes]] — `fetch_source` (catches `BoardNotFound`), `fetch_failed`
- [[discover-sources-base]] — `BoardNotFound`, `SourceError`
- [[table-source_runs]] · [[table-boards]]
- [[triage-nodes]] — `assess_failed` (same pattern for LLM tasks)
- [[Test suite#test_discover_graph.py]]

## Concepts
- [[Errors as data]] · [[Source health]]
- [[RetryPolicy]] · [[TimeoutPolicy]] · [[Error handlers]]
- [[Send fan-out]] · [[Super-step]] — why one exception would sink every sibling

## Related ADRs
- [[ADR-010-http-client]] — the client raises, the graph retries
- [[ADR-015-llm-cache]] — failures raised so they are never cached
- [[ADR-035-naukri-scan-in-the-browser]] — the long site node with the same handler

## Related
- [[Decisions MOC]]
- [[Ch04-reliability]]
- [[Discover (graph)]]
- [[Spikes]]
- [[Runbook - troubleshooting]]
