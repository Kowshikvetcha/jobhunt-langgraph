---
type: module
tags: [jobhunt/module, jobhunt/discover]
source: src/jobhunt/discover/sources/feeds.py
milestone: M1
aliases: [discover/sources/feeds.py, jobhunt.discover.sources.feeds, FEED_FETCHERS, remotive, remoteok, jobicy]
---
# discover-sources-feeds

> Three free remote-job feeds (Remotive, RemoteOK, Jobicy). Every posting here is remote, and a feed posting whose URL points at an ATS posting gets its ATS fields filled in, so it can be applied to through that ATS later.

## Purpose
Feeds widen the funnel beyond the boards you follow. They are ported from the old repo's sources
module. Their postings also feed **board discovery**: a feed JD that links to an unknown ATS board
becomes a candidate ([[discover-registry]]).

## Where it sits
- Called by `fetch_source` in [[discover-nodes]] via `FEED_FETCHERS[name](http, opts)` for `kind == "feed"` sources.
- Uses `get_json` ([[discover-sources-base]]), `detect_posting` ([[discover-sources-links]]), `html_to_text` ([[discover-sources-text]]).

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `_feed_posting(feed, job_id, **fields)` | helper | builds a feed `Posting` (id `"<feed>:<id>"`, location defaults to "Remote", `posted_at` trimmed to 19 chars); fills `ats`, `board_token`, `ats_job_id` if `detect_posting(url)` recognises an ATS |
| `remotive(http, opts)` | async fetcher | `remotive.com/api/remote-jobs?limit=200` |
| `remoteok(http, opts)` | async fetcher | `remoteok.com/api` (a JSON list; element 0 is the feed's legal notice and is skipped) |
| `jobicy(http, opts)` | async fetcher | `jobicy.com/api/v2/remote-jobs?count=50&tag=engineering` |
| `FeedFetcher` | type alias | `Callable` taking `(HttpClient, SourceOptions)`, returning `Awaitable` of `list` of `Posting` |
| `FEED_FETCHERS` | dict | `{"remotive", "remoteok", "jobicy"}` → fetcher |

## How it works
Each fetcher maps the feed's own field names (`company_name`, `position`, `jobGeo`, ...) to the common
`Posting` shape, converts the HTML description to text, and drops items without an id. RemoteOK
postings often link straight to an ATS posting (`apply_url`), which `detect_posting` turns into
`(ats, token, job id)`.

## Design decisions
- [[ADR-012-fan-out-failures]] — same failure vocabulary as boards (`get_json` raises).
- [[ADR-013-board-registry]] — feeds are a source of discovered boards.

## Concepts used
[[Board registry]] · [[Errors as data]]

## Libraries
[[lib-httpx]] (via [[core-http]]).

## Config and data
`[discover] feeds` lists which feeds run (default all three); `jobhunt discover --no-feeds` skips them ([[config-settings]], [[CLI reference#jobhunt discover]]).

## Tests
[[Test suite#test_sources.py]] — `test_feeds_normalise_and_detect_ats_postings`.

## Gotchas
- Triage treats `remotive`, `remoteok` and `jobicy` as **remote-only sources** (`REMOTE_ONLY_SOURCES` in [[triage-rules]]), so a feed job is never "presumed on-site".

## Related
[[pkg-discover-sources]] · [[discover-sources-base]] · [[discover-sources-links]] · [[discover-sources-boards]] · [[discover-nodes]] · [[triage-rules]]
