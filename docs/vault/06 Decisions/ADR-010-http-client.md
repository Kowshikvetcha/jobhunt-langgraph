---
type: adr
tags: [jobhunt/adr, jobhunt/discover]
source: docs/decisions/ADR-010-http-client.md
milestone: M1
aliases: [ADR-010, "ADR 010", HTTP client decision]
---

# ADR-010: One async HTTP client — per-host throttle, response cache, no retries of its own

> **`core/http.py: HttpClient` wraps `httpx.AsyncClient`, spaces requests per host, caches 200/404/410 responses compressed in SQLite, and raises `TransientHTTPError` instead of retrying — the graph's `RetryPolicy` decides.**

## Status
Accepted · **M1** · 2026-11-29

## Context
- Discover reads ~115 public job-board APIs and feeds every run.
- The old `http_get` was synchronous urllib (boards read one after another), with caching and a hidden 429-retry loop.
- The new graph fetches in parallel on one asyncio loop, later shared with async Playwright ([[ADR-005-async-first]]).

## Decision
- **httpx**, wrapped in `HttpClient`, created per run by the CLI and passed in `AppContext.http`.
- **`HostThrottle`:** at most one request start per *gap* per host (default 1 s; 0.5 s for the large board APIs). Hosts never wait for each other.
- **Response cache** in `state/http_cache.db`, zlib-compressed, 6 h TTL by default; only 200/404/410 cached; `--fresh` bypasses it.
- **No retries in the client:** 429/5xx/timeouts/connection errors raise `TransientHTTPError`; every other status is returned as data.

## Alternatives considered
| Option | Verdict |
|---|---|
| urllib in threads (`to_thread` per request) | works, ties up a thread per slow request, keeps the hidden retry loop |
| `aiohttp` | mature and fast, but one more dependency |
| **`httpx.AsyncClient`** (chosen) | already installed via langchain-core / langgraph-sdk; sync/async-symmetric; `MockTransport` for offline tests |
| Retries in the client | hidden from traces and Studio |
| **Retries in the graph's `RetryPolicy`** (chosen) | one visible place per graph |

## Consequences / trade-offs
- Retry behaviour lives in one place per graph and shows in traces and Studio.
- A retry re-runs the whole node — fine because cached pages aren't refetched and writes are idempotent ([[ADR-011-postings-out-of-state]]).
- The HTTP cache can be deleted any time (cost: one slower run).
- An honest User-Agent (`jobhunt/0.1 (...)`, configurable in `[http]`) is accepted by every board API.

## Where in the code
- [[core-http]] — `HttpClient`, `HostThrottle`, `TransientHTTPError`
- [[HTTP cache database]] · [[table-http_cache]]
- [[discover-graph]] — `FETCH_RETRY` uses `retry_on=(TransientHTTPError, ...)`
- [[discover-registry]] — `interleave()` so one host does not hog the slots
- [[Test suite#test_http.py]]

## Concepts
- [[RetryPolicy]] — where retries live
- [[Errors as data]] — non-transient statuses returned as data
- [[max_concurrency]] — works with the per-host throttle

## Related ADRs
- [[ADR-012-fan-out-failures]] — what happens when retries run out
- [[ADR-011-postings-out-of-state]] — idempotent writes make node retries safe

## Related
- [[Decisions MOC]]
- [[Ch03-parallelism]]
- [[Ch04-reliability]]
- [[lib-httpx]]
- [[Discover (graph)]]
