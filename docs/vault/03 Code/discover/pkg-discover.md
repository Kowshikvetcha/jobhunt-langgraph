---
type: package
tags: [jobhunt/package, jobhunt/discover]
source: src/jobhunt/discover/
milestone: M1
aliases: [discover, jobhunt.discover, discover/__init__.py, discover package]
---
# pkg-discover

> The discover package (M1, Naukri in M7): fetch every job board, feed and site in parallel, save the postings, record each source's health, and find new boards to sweep next time.

## Purpose
The first stage of the pipeline and the project's lesson in **parallelism and reliability**: a
`Send` map-reduce over ~115 sources, typed failures instead of swallowed ones, and postings written
straight to SQLite so graph state stays tiny. `__init__.py` holds only the package docstring, which
points at [[Ch03-parallelism]] and [[Ch04-reliability]].

## Files
| File | Note | Role |
|---|---|---|
| `__init__.py` | this note | docstring only |
| `graph.py` | [[discover-graph]] | wiring, policies, compiled `graph` |
| `nodes.py` | [[discover-nodes]] | `plan_sources`, `dispatch`, `fetch_source`, `scan_site`, `fetch_failed`, `collect`, `finish` |
| `state.py` | [[discover-state]] | `DiscoverInput/State/Output`, `Source`, `SourceResult`, `FetchTask` |
| `registry.py` | [[discover-registry]] | boards file, source planning, interleaving, board candidates |
| `sources/` | [[pkg-discover-sources]] | the fetchers and scanners |

## Layers
```mermaid
flowchart TD
    CLI["cli / runner / Studio"] --> G["discover-graph"]
    G --> N["discover-nodes"]
    N --> R["discover-registry"]
    N --> SRC["pkg-discover-sources"]
    R --> SRC
    N --> CORE["core: jobs, http, browser, settings"]
    R --> CORE
```
Graph code (graph, nodes, state) is thin; domain code (registry, sources) has no LangGraph imports and is tested on its own.

## What one run does
1. Plan sources (curated + discovered boards, feeds, Naukri if enabled), round-robin by host.
2. Fan out one task per source; boards/feeds over HTTP, Naukri in your Chrome.
3. Each task upserts its postings and returns one health record.
4. `collect` records health; finds unknown boards linked from new postings; probes them in round 1.
5. `finish` writes the summary to `discover_runs`.

## Who uses it
[[cli]] (`jobhunt discover`, `boards`, `doctor`), [[runner]] (`step_discover`, [[Daily run]]), Studio ([[config-langgraph-json]], [[Agent Server and Studio]]). Sources are reused by triage, answers, apply and Gmail code (see [[pkg-discover-sources]]).

## Design decisions
[[ADR-005-async-first]] · [[ADR-010-http-client]] · [[ADR-011-postings-out-of-state]] · [[ADR-012-fan-out-failures]] · [[ADR-013-board-registry]] · [[ADR-035-naukri-scan-in-the-browser]]

## Concepts used
[[Send fan-out]] · [[State and reducers]] · [[Super-step]] · [[max_concurrency]] · [[RetryPolicy]] · [[TimeoutPolicy]] · [[Error handlers]] · [[Idle timeout and heartbeat]] · [[Custom stream]] · [[Board registry]] · [[Source health]]

## Libraries
[[lib-langgraph]] · [[lib-httpx]] · [[lib-playwright]] · [[lib-sqlite]]

## Config and data
`[discover]`, `[naukri]`, `[http]` in [[config-settings]] / [[data-preferences]]; [[data-boards]]. Tables: [[table-jobs]], [[table-job_texts]], [[table-boards]], [[table-discover_runs]], [[table-source_runs]]; responses in the [[HTTP cache database]].

## Tests
[[Test suite#test_discover_graph.py]] · [[Test suite#test_sources.py]] · [[Test suite#test_naukri_source.py]] · [[Test suite#test_jobs_repo.py]]

## Gotchas
- Parallel did not make the first run fast: profiling showed database commits and HTML conversion, not the network, were the cost ([[Ch03-parallelism]]).
- Discovery proves a board exists, not that it fits you.

## Related
[[Discover (graph)]] · [[discover-graph]] · [[discover-nodes]] · [[pkg-discover-sources]] · [[Ch03-parallelism]] · [[Ch04-reliability]] · [[CLI reference#jobhunt discover]] · [[Code MOC]]
