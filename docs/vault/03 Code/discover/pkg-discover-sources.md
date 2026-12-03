---
type: package
tags: [jobhunt/package, jobhunt/discover]
source: src/jobhunt/discover/sources/
milestone: M1
aliases: [discover/sources, jobhunt.discover.sources, discover/sources/__init__.py, job sources]
---
# pkg-discover-sources

> The job sources of discover: ATS board fetchers, remote feeds, the Naukri browser scan, link recognition and HTML-to-text, all returning one normalised `Posting` shape.

## Purpose
Plain domain code with no LangGraph in it: each source turns some external format into `Posting`s
and signals failure with a small, shared vocabulary. [[discover-nodes]] decides what to do with each
outcome. Most of it is ported from the old repo; the port's main change is that failures are no
longer swallowed as `[]` ([[ADR-012-fan-out-failures]]).

## Files
| File | Note | Role |
|---|---|---|
| `sources/__init__.py` | this note | re-exports the public names (below) |
| `sources/base.py` | [[discover-sources-base]] | `Posting`, `SourceOptions`, `BoardNotFound`, `SourceError`, `get_json` |
| `sources/boards.py` | [[discover-sources-boards]] | 7 ATS board fetchers, `JD_FETCHERS` for list-only boards |
| `sources/feeds.py` | [[discover-sources-feeds]] | Remotive, RemoteOK, Jobicy |
| `sources/links.py` | [[discover-sources-links]] | `extract_board_links`, `detect_posting`, `HOST_HINTS` |
| `sources/naukri.py` | [[discover-sources-naukri]] | Naukri search in your automation Chrome (M7); posting-page reader |
| `sources/text.py` | [[discover-sources-text]] | `html_to_text` |

## `__init__.py` exports
`ATS_KINDS`, `BOARD_FETCHERS`, `FEED_FETCHERS`, `HOST_HINTS`, `JD_FETCHERS`, `BoardNotFound`,
`Posting`, `SourceError`, `SourceOptions`, `detect_posting`, `extract_board_links`.
(`naukri` and `text` are imported as submodules where needed.)

## The source contract
| Kind | Signature | Registered in |
|---|---|---|
| board | `async (http, token, opts) -> list[Posting]` | `BOARD_FETCHERS` |
| feed | `async (http, opts) -> list[Posting]` | `FEED_FETCHERS` |
| JD for a list-only board | `async (http, token, job_id) -> str` | `JD_FETCHERS` |
| site (browser) | `scan(page, cfg, lengths=, save=, beat=, progress=) -> ScanStats` | called directly by `scan_site` |

Failure vocabulary: `TransientHTTPError` (retry) · `BoardNotFound` (expected, `not_found`) · `SourceError` (recorded `error`).

```mermaid
flowchart LR
    boards --> base
    feeds --> base
    feeds --> links
    boards --> text
    feeds --> text
    naukri --> base
    base --> http["core-http"]
```

## Who uses it
- Inside discover: [[discover-nodes]], [[discover-registry]].
- Elsewhere: [[triage-nodes]] (`JD_FETCHERS`), [[answers-questions]] (`get_json`), [[core-gmail]] (`html_to_text`), [[apply-channels-naukri]], [[apply-nodes]], [[apply-submit]] (Naukri page helpers).

## Design decisions
[[ADR-010-http-client]] · [[ADR-012-fan-out-failures]] · [[ADR-013-board-registry]] · [[ADR-035-naukri-scan-in-the-browser]]

## Concepts used
[[Errors as data]] · [[Board registry]] · [[Source health]] · [[Dependency injection]]

## Libraries
[[lib-httpx]] · [[lib-playwright]] · [[lib-python-stdlib]]

## Tests
[[Test suite#test_sources.py]] · [[Test suite#test_naukri_source.py]] · [[Test fakes and fixtures]]

## Gotchas
- Adding a source is one function plus one registry line; the graph needs no change ([[Where to change things]]).
- `ATS_KINDS` order is the `BOARD_FETCHERS` order; unknown ATS names in `data/boards.json` are rejected against it.

## Related
[[pkg-discover]] · [[discover-sources-base]] · [[discover-sources-boards]] · [[discover-sources-naukri]] · [[discover-nodes]] · [[Discover (graph)]]
