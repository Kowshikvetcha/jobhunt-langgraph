---
type: module
tags: [jobhunt/module, jobhunt/discover]
source: src/jobhunt/discover/sources/boards.py
milestone: M1
aliases: [discover/sources/boards.py, jobhunt.discover.sources.boards, BOARD_FETCHERS, JD_FETCHERS, ATS_KINDS]
---
# discover-sources-boards

> One async fetcher per public ATS job board (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Breezy), each reading the board's public list endpoint with no browser and no login, plus the two JD fetchers triage uses for list-only boards.

## Purpose
Turns each ATS's public JSON into normalised `Posting`s ([[discover-sources-base]]). Ported from the
old repo, with one important change: the old fetchers returned `[]` on *any* failure; here a 404 raises
`BoardNotFound`, a 429/5xx raises `TransientHTTPError` (retried by the graph) and a wrong-shaped
payload raises `SourceError` (recorded as an error) ([[ADR-012-fan-out-failures]]).

## Where it sits
- Called by `fetch_source` in [[discover-nodes]] through `BOARD_FETCHERS[ats](http, token, opts)`.
- `JD_FETCHERS` are called by `fetch_jd` in [[triage-nodes]] (M2).
- `BOARD_FETCHERS` keys also validate `data/boards.json` in [[discover-registry]] and filter candidates.
- Uses `get_json`, `loc` ([[discover-sources-base]]), `html_to_text` ([[discover-sources-text]]), `HttpClient` ([[core-http]]).

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `APPLY_TEMPLATES` | dict | posting-page URL template per ATS (where the application form lives) |
| `SR_PAGE`, `SR_MAX_PAGES`, `SR_LARGE_BOARD` | consts (100, 5, 300) | SmartRecruiters paging and the "large board" threshold |
| `_posting(ats, token, job_id, **fields)` | helper | builds a board `Posting`; id `"<ats>:<token>:<job id>"`; company defaults to the token; URL defaults to the template |
| `greenhouse`, `lever`, `ashby`, `workable`, `smartrecruiters`, `recruitee`, `breezy` | async fetchers | `(http, token, opts) -> list[Posting]` |
| `_smartrecruiters_rows` | helper | SmartRecruiters items → postings (list only, no JD) |
| `BoardFetcher` | type alias | `Callable` taking `(HttpClient, str, SourceOptions)`, returning `Awaitable` of `list` of `Posting` |
| `BOARD_FETCHERS` | dict | ATS name → fetcher (the 7 above) |
| `ATS_KINDS` | tuple | the ATS names, in order |
| `JD_TTL` | const | 24 h cache TTL for JD fetches |
| `smartrecruiters_jd(http, token, posting_id)` | async function | one posting's sections joined and converted to text |
| `breezy_jd(http, token, friendly_id)` | async function | the description `<div>` scraped from the posting page |
| `JD_FETCHERS` | dict | `{"smartrecruiters": ..., "breezy": ...}` |

## The fetchers
| ATS | Endpoint (public) | JD in the list? | Notes |
|---|---|---|---|
| Greenhouse | `boards-api.greenhouse.io/v1/boards/<token>/jobs?content=true` | yes | content is double-escaped HTML |
| Lever | `api.lever.co/v0/postings/<token>?mode=json` | yes | JD = intro + every `lists` section + closing text |
| Ashby | `api.ashbyhq.com/posting-api/job-board/<token>` | yes | skips unlisted jobs; joins secondary locations; adds "Remote" if `isRemote` |
| Workable | `apply.workable.com/api/v1/widget/accounts/<token>?details=true` | yes | company from the account name; "Remote" if `telecommuting` |
| SmartRecruiters | `api.smartrecruiters.com/v1/companies/<token>/postings` | **no** (fetched later) | pages of 100, max 5; board > 300 postings → only `large_board_country` (if set) |
| Recruitee | `<token>.recruitee.com/api/offers/` | yes | only `published` offers; id = slug; JD = description + requirements |
| Breezy | `<token>.breezy.hr/json` | **no** (fetched later) | id = `friendly_id` |

## How it works
Each fetcher: `get_json` → skip malformed items → build locations with `loc` → add "Remote" when the
ATS flags it and the text does not already say so → `html_to_text` for the JD → `_posting`. The fields
`ats`, `board_token`, `ats_job_id` are always set, so [[Application (graph)]] can later apply through that ATS.

## Design decisions
- [[ADR-012-fan-out-failures]] — fetchers raise typed exceptions instead of returning `[]`.
- [[ADR-010-http-client]] — no retries here; the shared client throttles per host and caches.
- [[ADR-011-postings-out-of-state]] — fetchers return postings to the node, which persists them at once.

## Concepts used
[[Errors as data]] · [[Board registry]] · [[Source health]]

## Libraries
[[lib-httpx]] (via [[core-http]]) · [[lib-python-stdlib]] (`re`).

## Config and data
`[discover] large_board_country` via `SourceOptions` ([[config-settings]]); responses cached in the [[HTTP cache database]] ([[table-http_cache]]).

## Tests
[[Test suite#test_sources.py]] — `test_each_ats_normalises_postings`, `test_lever_jd_includes_intro_lists_and_closing`, `test_large_smartrecruiters_board_reads_one_country`; [[Test suite#test_triage_graph.py]] — `test_list_only_board_description_is_fetched`.

## Gotchas
- Lever's intro paragraph and closing section carry stack words too (often the remote/location terms), so they are part of the JD.
- To add a source: a function returning `list[Posting]` plus one line in `BOARD_FETCHERS` (see [[Where to change things]]).

## Related
[[pkg-discover-sources]] · [[discover-sources-base]] · [[discover-sources-text]] · [[discover-sources-links]] · [[triage-nodes]] · [[discover-nodes]] · [[ADR-012-fan-out-failures]]
