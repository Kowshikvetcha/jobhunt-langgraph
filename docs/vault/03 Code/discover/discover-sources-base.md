---
type: module
tags: [jobhunt/module, jobhunt/discover]
source: src/jobhunt/discover/sources/base.py
milestone: M1
aliases: [discover/sources/base.py, jobhunt.discover.sources.base, Posting, BoardNotFound, SourceError, get_json]
---
# discover-sources-base

> The contract every job source shares: the normalised `Posting` shape, per-run `SourceOptions`, and the two exceptions a source raises on purpose, plus `get_json`, which maps every HTTP outcome to the right one.

## Purpose
Gives all fetchers ([[discover-sources-boards]], [[discover-sources-feeds]], [[discover-sources-naukri]])
one output shape and one failure vocabulary. The vocabulary is what lets [[discover-nodes]] sort
failures into *expected*, *transient* and *anything else* ([[ADR-012-fan-out-failures]]); the old
system returned `[]` on every failure, so "board down" and "no jobs" looked the same.

## Where it sits
- Re-exported by [[pkg-discover-sources]].
- Uses `HttpClient` from [[core-http]].
- Also used outside discover: [[answers-questions]] (`get_json`, `BoardNotFound` to read a posting's questions), [[triage-nodes]] (`BoardNotFound` from JD fetchers).

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `Posting` | TypedDict | one job posting, same shape for every source |
| `SourceOptions` | frozen dataclass | per-run options; today only `large_board_country` (from `[discover]`) |
| `BoardNotFound` | exception | the board or feed answered 404/410: an expected outcome |
| `SourceError` | exception | an unexpected answer retrying will not fix (401/403, wrong shape, not JSON) |
| `loc(*parts)` | function | joins non-empty location parts with ", " |
| `get_json(http, url, expect=dict, ttl=None)` | async function | GET + parse JSON, raising the right exception type |

### `Posting` fields
| Field | Type | Meaning |
|---|---|---|
| `id` | `str` | `"<ats>:<token>:<job id>"` for boards, `"<feed>:<id>"` for feeds, `"naukri:<id>"` |
| `source` | `str` | ATS, feed or site name |
| `external_id` | `str` | the source's own id |
| `company`, `title`, `location`, `url`, `posted_at` | `str` | normalised strings |
| `jd` | `str` | plain text; `""` when the list endpoint has none (fetched later by triage) |
| `ats` | `NotRequired[str \| None]` | ATS hosting the application form, if known |
| `board_token` | `NotRequired[str \| None]` | the ATS tenant |
| `ats_job_id` | `NotRequired[str \| None]` | the ATS job id (used to apply, M6) |

## How it works
`get_json` maps outcomes:

| HTTP outcome | Raised | Handled by |
|---|---|---|
| 429 / 5xx / timeout / connection error | `TransientHTTPError` (from [[core-http]]) | graph [[RetryPolicy]] |
| 404 / 410 | `BoardNotFound` | caught in `fetch_source` → `not_found` record |
| any other non-200 | `SourceError` | error handler → `error` record |
| body not JSON, or not of type `expect` | `SourceError` | error handler |

`ttl` passes through to the HTTP response cache (used by the JD fetchers, 24 h).

## Design decisions
- [[ADR-012-fan-out-failures]] — failure kinds decide who handles what.
- [[ADR-010-http-client]] — the client never retries; it raises `TransientHTTPError`.

## Concepts used
[[Errors as data]] · [[RetryPolicy]] · [[Error handlers]]

## Libraries
[[lib-httpx]] (through [[core-http]]) · [[lib-python-stdlib]] (`json`, `dataclasses`).

## Tests
[[Test suite#test_sources.py]] — `test_404_is_board_not_found_and_bad_shape_is_source_error`, `test_403_and_non_json_are_source_errors`.

## Gotchas
- A 404 is an *answer*, not an accident, so it is never retried and never reaches the error handler.
- Retrying a 403 or a parsing bug would only waste time and hide the real problem ([[Ch04-reliability]]).

## Related
[[pkg-discover-sources]] · [[discover-sources-boards]] · [[discover-sources-feeds]] · [[discover-nodes]] · [[core-http]] · [[Ch04-reliability]]
