---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/discover]
source: src/jobhunt/core/http.py
milestone: M1
aliases: [core/http.py, jobhunt.core.http, HttpClient, HttpCache, HostThrottle, TransientHTTPError]
---

# core/http.py

> **Async HTTP for every network source: a per-host politeness gap, a compressed SQLite response cache, and errors that say whether retrying could help. It never retries by itself.**

## Purpose

One client for all job-board and feed fetches. It is async (httpx), so dozens of boards on different hosts are fetched at the same time on one event loop. It spaces requests to the same host, caches useful responses in the [[HTTP cache database]], and turns 429, 5xx, timeouts and connection failures into `TransientHTTPError`. The graph's [[RetryPolicy]] then decides whether to try again, so retries are configured in one place and show up in traces.

## Where it sits

- **Built by:** [[core-context]] / the discover entry points via `HttpClient.from_settings`.
- **Used by:** [[discover-sources-boards]], [[discover-sources-feeds]], [[discover-sources-links]], [[discover-nodes]], and the triage step that fetches missing descriptions ([[triage-nodes]]).
- **Calls:** [[core-settings]] (`[http]`, `[discover] cache_hours`, `paths.http_cache_db`).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `CACHEABLE_STATUSES` | const | 200, 404, 410: real content and "this board does not exist" |
| `TransientHTTPError(url, reason, status)` | exception | a failure that may succeed later; listed in `retry_on` |
| `HttpResponse` | frozen dataclass | url, status, text, `from_cache` |
| `HttpCache(path, max_age_seconds)` | class | own SQLite file, WAL, zlib bodies; `VERSION = 2` drops an old table; evicts old rows on open |
| `HttpCache.get(url, ttl)` / `.put(...)` / `.close()` | methods | read if younger than `ttl`; upsert |
| `HostThrottle(default_gap, host_gaps, clock, sleep)` | class | at most one request start per gap per host; clock and sleep injectable for tests |
| `HttpClient(...)` | class | httpx `AsyncClient` with user agent, timeout, redirects, optional mock transport |
| `HttpClient.from_settings(settings, fresh, transport, cache)` | classmethod | TTL = `cache_hours`; no cache when it is 0 |
| `HttpClient.get(url, ttl)` | method | cache (in a thread) → throttle → fetch → classify → cache |
| `aclose` / `async with` | methods | closes the client and the cache |

## How it works

```mermaid
flowchart LR
    A[get url] --> B{cache hit and not fresh?}
    B -- yes --> R[HttpResponse from_cache]
    B -- no --> T[HostThrottle.wait host]
    T --> F[httpx GET]
    F -- timeout / transport error --> X[TransientHTTPError]
    F -- 429 or 5xx --> X
    F -- other status --> C{200/404/410?}
    C -- yes --> P[cache put] --> R2[HttpResponse]
    C -- no --> R2
```

Other statuses such as 403 come back as data, and the caller decides what they mean. `fresh=True` ignores cached answers but still refreshes the cache.

## Design decisions

- [[ADR-010-http-client]] — async, no retries inside, a cache in its own file.
- [[ADR-005-async-first]] — SQLite calls go through `asyncio.to_thread`.
- [[ADR-012-fan-out-failures]] — transient errors are retried by the graph, the rest become data.

## Concepts used

[[RetryPolicy]] · [[Errors as data]] · [[Send fan-out]] · [[Dependency injection]] · [[Source health]]

## Libraries

[[lib-httpx]] · [[lib-sqlite]] · [[lib-python-stdlib]] (`zlib`, `asyncio`, `urllib.parse`)

## Config and data

`[http]` (`user_agent`, `timeout_seconds`, `min_gap_seconds`, `host_gap_seconds`) and `[discover] cache_hours` in [[config-settings]]; writes [[table-http_cache]] in the [[HTTP cache database]].

## Tests

[[Test suite#test_http.py]] (cache hits, TTL, eviction, throttle timing with a fake clock, error mapping via `httpx.MockTransport`).

## Gotchas

- The throttle spaces request **starts**, not completions. Different hosts never wait for each other, so a sweep over 7 ATS hosts runs about 7 requests at a time.
- The cache is disposable: deleting the file only costs re-fetching. Eviction happens on open, with a minimum age of one day.
- Bodies are zlib-compressed; job-board JSON shrinks about 8 times.

## Related

- [[HTTP cache database]]
- [[table-http_cache]]
- [[discover-sources-base]]
- [[Discover (graph)]]
- [[RetryPolicy]]
- [[lib-httpx]]
- [[pkg-core]]
