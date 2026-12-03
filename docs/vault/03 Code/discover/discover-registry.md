---
type: module
tags: [jobhunt/module, jobhunt/discover]
source: src/jobhunt/discover/registry.py
milestone: M1
aliases: [discover/registry.py, jobhunt.discover.registry, load_boards_file, interleave, find_candidates]
---
# discover-registry

> Which sources a discover run fetches: the curated boards file synced into the database, the feeds, the Naukri site, ordered round-robin by host, plus new-board candidates found in job descriptions.

## Purpose
Plain functions, no LangGraph: [[discover-nodes]] calls them through `asyncio.to_thread`. This is the
code side of the [[Board registry]]: you edit a list (`data/boards.json`), the database keeps the
registry (curated + discovered + rejected boards, health, streaks) ([[ADR-013-board-registry]]).

## Where it sits
- Called by `plan_sources` (→ `plan`) and `collect` (→ `find_candidates`) in [[discover-nodes]];
  `load_boards_file` / `BoardsFileError` are also used by [[cli]] (`jobhunt boards`, `jobhunt discover`, `doctor`).
- Calls [[core-jobs]] (`JobsRepo.sync_curated`, `active_boards`, `known_board_keys`, `new_job_texts`,
  `token_norm`) and [[pkg-discover-sources]] (`BOARD_FETCHERS`, `FEED_FETCHERS`, `HOST_HINTS`, `extract_board_links`).

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `BoardsFileError` | exception (`ValueError`) | the boards file is invalid; the CLI prints it and exits 1 |
| `load_boards_file(path)` | function | `data/boards.json` → `{"greenhouse": ["acme", ...]}`; missing file → `{}`; keys starting `_` are comments; unknown ATS name → error |
| `board_source(ats, token, origin, found_in=None)` | function | builds a `Source` with id `"<ats>:<token>"` |
| `feed_source(name)` | function | `Source` with id `"feed:<name>"`, origin `feed` |
| `site_source(name)` | function | `Source` with id `"site:<name>"` (Naukri, M7), kind `site` |
| `plan(repo, boards_file, feeds, include_feeds=, sites=, only=)` | function | sync curated boards, list active boards + feeds + sites, filter by `only`, then `interleave` |
| `interleave(sources)` | function | round-robin by ATS/feed name: `[gh1, gh2, lv1] → [gh1, lv1, gh2]` |
| `find_candidates(repo, run_id, reject_retry_days=, limit=)` | function | unknown boards linked from jobs first seen in this run, sorted, capped at `limit` |

## How it works
```mermaid
flowchart LR
    F["data/boards.json"] -- load_boards_file --> SC["JobsRepo.sync_curated"]
    SC --> AB["active_boards() (curated + discovered)"]
    AB --> P["board sources"]
    FE["[discover] feeds"] --> P
    SI["site:naukri if enabled"] --> P
    P -- "only filter" --> IL["interleave"] --> OUT["list of Source"]
```
- `plan` keeps only boards whose ATS has a fetcher and feeds that exist in `FEED_FETCHERS`. `only`
  matches source ids case-insensitively.
- `find_candidates` runs a cheap SQL pre-filter (`new_job_texts(run_id, HOST_HINTS)`), then the
  regexes of [[discover-sources-links]]. A key is `(ats, token_norm(token))`; boards already known (or
  rejected within `reject_retry_days`) are skipped. Candidates get origin `candidate` and `found_in`.

## Design decisions
- [[ADR-013-board-registry]] — curated list in a file, registry in the database; a typo in an ATS name is an error, not a silent skip; candidates capped by `max_probe`, verified only by ≥ 1 real posting.
- [[ADR-010-http-client]] — per-host politeness is why interleaving matters.

## Concepts used
[[Board registry]] · [[Source health]] · [[max_concurrency]] · [[Send fan-out]]

## Libraries
[[lib-python-stdlib]] (`json`, `itertools.zip_longest`, `collections.defaultdict`).

## Config and data
- [[data-boards]] (`data/boards.json`, created by `jobhunt init` from `samples/boards.example.json`, see [[samples-folder]]).
- `[discover] feeds`, `max_probe`, `reject_retry_days` ([[config-settings]]).
- Reads/writes [[table-boards]], reads [[table-jobs]] / [[table-job_texts]].

## Tests
- [[Test suite#test_discover_graph.py]] — `test_interleave_spreads_hosts`, `test_bad_boards_file_is_reported`, `test_only_and_no_feeds`.
- [[Test suite#test_setup.py]] — `load_boards_file` on the sample file.
- [[Test suite#test_jobs_repo.py]] — `sync_curated`, `record_round`.

## Gotchas
- Interleaving exists because tasks start roughly in list order: without it, the [[max_concurrency]] slots would all queue behind one host's politeness gap ([[Ch03-parallelism]]).
- Discovery confirms a board *exists*, not that it is relevant; relevance is triage's job ([[Triage (graph)]]).

## Related
[[discover-nodes]] · [[discover-sources-links]] · [[core-jobs]] · [[Board registry]] · [[ADR-013-board-registry]] · [[CLI reference#jobhunt boards]] · [[pkg-discover]]
