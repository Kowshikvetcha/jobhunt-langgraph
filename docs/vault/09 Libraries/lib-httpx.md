---
type: library
tags: [jobhunt/library, jobhunt/http]
source: pyproject.toml, uv.lock, src/jobhunt/core/http.py
milestone: M1
aliases: [httpx, AsyncClient, MockTransport]
---

# lib-httpx

> **The async HTTP client behind `core.http.HttpClient`, the single way jobhunt reads job-board APIs, feeds and posting pages.**

## Version
- `httpx>=0.28` (runtime); locked **0.29.0**. langchain-core already depended on it.

## Why it was chosen
- [[ADR-010-http-client]]: parallel fetches on one event loop. It was already installed, and `MockTransport` makes offline tests possible. aiohttp was rejected as an extra dependency, and urllib-in-threads for tying up a thread per request.

## Where it is used
- [[core-http]]: `httpx.AsyncClient(headers=User-Agent/Accept, timeout=httpx.Timeout(...), follow_redirects=True, transport=...)`. `httpx.TimeoutException` / `TransportError` become `TransientHTTPError`, and so do 429 and 5xx responses. Per-host throttling and the zlib-compressed response cache sit around it ([[HTTP cache database]]).
- Callers receive the client through the run context ([[core-context]]): [[discover-sources-base]], [[discover-sources-boards]], [[answers-questions]], plus [[cli]] / [[runner]], which open and close it.
- `tests/http_fakes.py`: `httpx.MockTransport` answering from a URL table ([[Test fakes and fixtures]]).

## Gotchas
- The client has **no retries**. The graph's `RetryPolicy(retry_on=TransientHTTPError, ...)` decides, so a retry re-runs the whole node, and cached pages make that cheap.
- Only 200/404/410 responses are cached. `--fresh` bypasses the cache.

## Tests
[[Test suite#test_http.py]], [[Test suite#test_discover_graph.py]], [[Test suite#test_sources.py]].

## Related
- [[RetryPolicy]]
- [[Errors as data]]
- [[ADR-012-fan-out-failures]]
- [[Ch04-reliability]]
- [[table-http_cache]]
