---
type: storage
tags: [jobhunt/storage, jobhunt/core]
source: src/jobhunt/core/http.py
milestone: M1
aliases: [http_cache.db, state/http_cache.db, HttpCache]
---

# HTTP cache database

> **`state/http_cache.db` — a disposable, zlib-compressed SQLite cache of job-board and feed responses.**

## Owner

- Own code: class `HttpCache` in [[core-http]] (plain `sqlite3`, WAL). One table: [[table-http_cache]].
- Path: `Paths.http_cache_db` ([[core-settings]]).
- Created by `HttpClient.from_settings()` when `[discover] cache_hours` > 0, with `max_age_seconds = max(ttl, 1 day)`.

## Who uses it

- [[Discover (graph)]] — board and feed sweeps through [[discover-sources-boards]] and [[discover-sources-feeds]].
- [[Triage (graph)]] — `fetch_jd` for jobs whose description is missing.
- Anything else that receives the `HttpClient` through [[core-context]].

## Behaviour

| Rule | Detail |
|---|---|
| What is cached | statuses 200, 404, 410 (`CACHEABLE_STATUSES`): real content and "this board does not exist" |
| Freshness | a hit counts only if younger than the TTL (`[discover] cache_hours`, 6 h by default) |
| `--fresh` | ignore cached responses but still refresh them |
| Eviction | rows older than `max_age_seconds` are deleted every time the cache is opened |
| Versioning | `VERSION = 2` in `PRAGMA user_version`; a mismatch drops the table |
| Size | bodies zlib-compressed: a full sweep shrinks from ~240 MB to ~30 MB |
| Threading | blocking SQLite calls run in `asyncio.to_thread`, behind a `threading.Lock` ([[ADR-005-async-first]]) |

## Why a separate file

Deleting it only costs re-fetching, so it can grow, shrink and be deleted freely without touching the
[[Domain database]] ([[ADR-010-http-client]]). Retries are not in the cache layer: transient errors raise
`TransientHTTPError` and the graph's [[RetryPolicy]] decides.

## Related

- [[table-http_cache]]
- [[core-http]]
- [[lib-httpx]]
- [[ADR-010-http-client]]
- [[LLM cache database]]
- [[Storage MOC]]
- [[Test suite#test_http.py]]
