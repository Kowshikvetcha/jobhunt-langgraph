# ADR-010: One async HTTP client with per-host throttling and a response cache, and no retries of its own

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M1

## Context
The discover graph reads ~115 public job-board APIs and feeds every run. The
old `http_get` was synchronous urllib, so boards were read one after another.
It cached responses and retried 429s inside a loop of its own. The new graph
fetches in parallel on one asyncio event loop, which async Playwright will
share from M6 (ADR-005).

## Options considered
1. **Keep urllib, run it in threads** (`asyncio.to_thread` per request). This works, but it ties up a thread for each slow request and keeps the hidden retry loop.
2. **`aiohttp`**: mature and fast, but one more dependency. LangChain already brings in httpx.
3. **`httpx.AsyncClient`**: already installed (langchain-core and langgraph-sdk depend on it), has a sync/async-symmetric API, and `MockTransport` gives offline tests.

Where should retries live?
- **(a) inside the client**, as before;
- **(b) in the graph's `RetryPolicy`**.

## Decision
- **httpx**, wrapped in `core/http.py: HttpClient`. It is created per run by the CLI and passed in `AppContext.http`.
- **Per-host politeness** (`HostThrottle`): at most one request start per *gap* per host (default 1 s, 0.5 s for the large board APIs). Hosts never wait for each other.
- **Response cache** in its own SQLite file (`state/http_cache.db`), zlib-compressed, 6 h TTL by default. Only 200/404/410 responses are cached. `--fresh` bypasses it.
- **No retries in the client (b).** It raises `TransientHTTPError` for 429/5xx/timeouts/connection errors and returns every other status as data. The graph's `RetryPolicy(retry_on=...)` decides.

## Consequences
- Retry behaviour sits in one place per graph and is visible in traces and Studio.
- A retry re-runs the whole node, not just one request. That is fine because cached pages aren't re-fetched and writes are idempotent (ADR-011).
- The HTTP cache can be deleted at any time; the cost is one slower run.
- The User-Agent is an honest `jobhunt/0.1 (...)`, configurable in `[http]`. All the board APIs accept it (checked on the first real run).

## Links
- https://www.python-httpx.org/async/
- https://docs.langchain.com/oss/python/langgraph/use-graph-api (retry policies)
- `src/jobhunt/core/http.py`, `tests/test_http.py`
