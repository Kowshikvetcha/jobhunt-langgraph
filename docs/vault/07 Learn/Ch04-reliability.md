---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/discover]
source: docs/learn/04-reliability.md
milestone: M1
aliases: ["Chapter 04", "04 — Reliability"]
---

# Ch04 — Reliability: retries, timeouts, error handlers, errors as data

> **Sort failures first: expected outcomes are data, transient ones are retried by `RetryPolicy`, hangs are cut by `TimeoutPolicy`, the rest land in an error handler — and every outcome is recorded. M7 adds an idle timeout with heartbeats for long nodes.**

## The problem
Out of 114 sources something fails every few days. The old `return []` dropped jobs on flaky days, kept moved boards forever and hid parsing bugs. Reliability = retry what may succeed later, never retry what won't, **record every outcome**.

| Failure | Example | Handled by | Recorded as |
|---|---|---|---|
| Expected | 404 | caught in node, returned | `not_found` |
| Transient | 429, 503, timeout | `RetryPolicy` | `ok` after retry, or `error` |
| Permanent / bug | 403, wrong JSON | error handler | `error` + exception text |
| Hang | never-ending request | `TimeoutPolicy` → retry → handler | `error` (`NodeTimeoutError`) |

## Concepts taught
- [[Errors as data]] — a 404 is an answer, not an accident.
- [[RetryPolicy]] — re-runs the whole node attempt with backoff (2 s, 6 s + jitter); `retry_on` lists what's worth retrying.
- [[TimeoutPolicy]] — `run_timeout` per attempt; cancellation is cooperative (blocking code can't be cancelled).
- [[Error handlers]] — receive the failed task's input and a `NodeError`; their update replaces the failed one; must be trivial.
- Idempotent writes — `ON CONFLICT DO UPDATE ... RETURNING` make retries safe.
- [[Source health]] — `source_runs` per source per run, failure streaks in `boards`.
- [[Idle timeout and heartbeat]] (M7) — `idle_timeout` + `refresh_on="heartbeat"` for the 10–40 minute Naukri scan.
- [[Custom stream]] (M7) — `runtime.stream_writer(...)`; CLI asks for `["updates", "custom"]`.

## In this repo
- [[discover-graph]] — `FETCH_RETRY`, `FETCH_TIMEOUT`, `error_handler=`, `site_timeout()`, `SITE_RETRY`
- [[discover-nodes]] — `fetch_source`, `fetch_failed`, `scan_site` (`heartbeat`, `stream_writer`)
- [[discover-sources-base]] — `BoardNotFound`, `SourceError`
- [[core-http]] — `TransientHTTPError`
- [[core-jobs]] — `upsert_postings`, `record_round`
- [[Spikes]] — `send_retry_error_handler.py` (7 questions answered by running them)
- [[Test suite#test_discover_graph.py]] · [[Test suite#test_naukri_source.py]]

## Gotchas we hit
- **An explicit `retry_on` replaces the default rule** — timeouts stopped being retried until `NodeTimeoutError` was listed.
- **The handler is a separate node with no edges:** when *every* fetch failed, nothing triggered `collect` and the run ended silently. Fix: `Command(goto="collect")` in the handler.
- **The time limit includes waiting in line for a host** — hence 180 s per attempt over a 30 s per-request timeout.
- **A long node needs its own clock:** 180 s would kill every scan; 40 min would let a hung page block discover. In a spike, a node writing to the custom stream but never calling `heartbeat()` was cancelled: reporting progress ≠ making it.
- **Commits, not requests, were slow:** refetchable data uses `synchronous=NORMAL`; submit records keep `FULL`.

## Try it
- `uv run python scripts/spikes/send_retry_error_handler.py`
- [[CLI reference#jobhunt boards]] — failure streaks
- [[CLI reference#jobhunt discover]] — add a fake board and run `--only` it (a `not_found` row, no retries); go offline and run `--fresh`
- Experiments: drop `NodeTimeoutError` from `retry_on`; remove `goto="collect"`; shrink the scan's `idle_timeout` in the test helper.

## ADRs
- [[ADR-010-http-client]] · [[ADR-011-postings-out-of-state]] · [[ADR-012-fan-out-failures]] · [[ADR-013-board-registry]] · [[ADR-035-naukri-scan-in-the-browser]]

## Next chapter
→ [[Ch05-llm-nodes]]

## Related
- [[Learn MOC]]
- [[Discover (graph)]]
- [[Runbook - troubleshooting]]
- [[table-source_runs]]
