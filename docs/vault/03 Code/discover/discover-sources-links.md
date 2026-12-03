---
type: module
tags: [jobhunt/module, jobhunt/discover]
source: src/jobhunt/discover/sources/links.py
milestone: M1
aliases: [discover/sources/links.py, jobhunt.discover.sources.links, extract_board_links, detect_posting, HOST_HINTS]
---
# discover-sources-links

> Recognising ATS links in text: `extract_board_links` finds every job-board link in a blob of text (for board discovery), and `detect_posting` says which ATS hosts a posting URL (so a feed posting can be applied to through its ATS).

## Purpose
Two regex toolkits, ported from the old repo. They let discover **grow its own board list** (a JD
that says "apply at a Lever board" reveals a board worth sweeping) and let feed postings carry ATS
coordinates for [[Application (graph)]].

## Where it sits
- `extract_board_links`, `HOST_HINTS`: used by `find_candidates` in [[discover-registry]].
- `detect_posting`: used by `_feed_posting` in [[discover-sources-feeds]].
- Re-exported by [[pkg-discover-sources]].

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `HOST_HINTS` | tuple | host substrings (`greenhouse.io`, `lever.co`, `ashbyhq.com`, `workable.com`, `smartrecruiters.com`, `recruitee.com`, `breezy.hr`) for a cheap SQL pre-filter before the regexes run |
| `LINK_PATTERNS` | list of (ats, regex) | board links → tenant token; Greenhouse has two (embed `for=` and `boards`/`job-boards`, incl. `.eu`) |
| `NOT_TOKENS` | set | path segments that are never tenants (`api`, `embed`, `jobs`, `careers`, `static`, ...) |
| `extract_board_links(text)` | function | `{(ats, token)}`; tokens stripped of `.-_%`, length ≥ 2, not in `NOT_TOKENS` |
| `POSTING_PATTERNS` | dict ats → regexes | posting URLs with named groups `token` and `jid` (Greenhouse, Lever, Ashby, Workable) |
| `detect_posting(url)` | function | `(ats, token, job id)` or `None` |

## How it works
- Path-tenant ATSs (Greenhouse, Lever, Ashby, Workable, SmartRecruiters) use a negative look-ahead to exclude non-tenant paths (`embed`, `j/`, `api/`, `oneclick`).
- Subdomain-tenant ATSs (Recruitee, Breezy) match the **whole host label anchored after `//`**, excluding `www`, `api`, `app`, `assets`.
- Lever and Ashby job ids are 36-char UUIDs; Workable ids are uppercase shortcodes; Greenhouse ids are digits.

## Design decisions
- [[ADR-013-board-registry]] — discovered boards come from links in job descriptions first seen in a run, capped by `max_probe`.

## Concepts used
[[Board registry]]

## Libraries
[[lib-python-stdlib]] (`re`).

## Tests
[[Test suite#test_sources.py]] — `test_extract_board_links`, `test_detect_posting`.

## Gotchas
- Subdomain patterns are anchored after `//` so `assets-cdn.<ats>` is never read as tenant `cdn`.
- A match only proves a link exists; the probe in round 1 of [[Discover (graph)]] proves the board has postings.

## Related
[[pkg-discover-sources]] · [[discover-registry]] · [[discover-sources-feeds]] · [[discover-sources-boards]] · [[Board registry]] · [[ADR-013-board-registry]]
