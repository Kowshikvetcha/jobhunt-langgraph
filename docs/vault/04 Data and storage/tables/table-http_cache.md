---
type: table
tags: [jobhunt/table, jobhunt/core]
source: src/jobhunt/core/http.py
milestone: M1
aliases: [http_cache]
---

# table-http_cache

> **The only table of the HTTP cache file: one compressed response per URL.**

Not part of the domain migrations: created by `HttpCache.SCHEMA` in [[core-http]] inside `state/http_cache.db`
([[HTTP cache database]]). Schema version `HttpCache.VERSION = 2` in `PRAGMA user_version`; a different
version drops and recreates the table.

## Columns

| Column | Type | Meaning |
|---|---|---|
| `url` | TEXT PK | the requested URL |
| `status` | INTEGER NOT NULL | 200, 404 or 410 (only these are cached) |
| `body` | BLOB NOT NULL | zlib-compressed UTF-8 body (level 6) |
| `fetched_at` | REAL NOT NULL | Unix time of the fetch |

## Indexes

- `http_cache_age` on `(fetched_at)` — eviction `DELETE ... WHERE fetched_at < now - max_age` runs on every open.

## Who reads / writes

- **Writes:** `HttpCache.put()` — upsert (`ON CONFLICT(url) DO UPDATE`) after a cacheable response.
- **Reads:** `HttpCache.get(url, ttl)` — a hit only if younger than the TTL.
- Both called only from `HttpClient.get()` (in a worker thread). Users: [[discover-sources-boards]], [[discover-sources-feeds]], [[triage-nodes]] (`fetch_jd`).

## Related

- [[HTTP cache database]]
- [[core-http]]
- [[ADR-010-http-client]]
- [[lib-httpx]]
- [[Test suite#test_http.py]]
- [[Storage MOC]]
