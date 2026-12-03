---
type: graph
tags: [jobhunt/graph, jobhunt/discover]
source: src/jobhunt/discover/graph.py, src/jobhunt/discover/nodes.py, src/jobhunt/discover/state.py
milestone: M1
aliases: [discover graph, discover]
---

# Discover (graph)

> **Fetch every ATS board and remote feed in parallel with `Send`, save postings in the map step, record each source's health, probe newly found boards; read Naukri in your logged-in Chrome (M7).**

## Purpose

Replace a sequential loop whose failures looked like "no jobs". One fan-out task per source, each with its own retry, timeout and error handler, so one broken board becomes one health record, not a failed run.

## Diagram

```mermaid
flowchart LR
    S((START)) --> plan_sources
    plan_sources -- "Send × N" --> fetch_source
    plan_sources -- "Send (Naukri)" --> scan_site
    fetch_source --> collect
    scan_site --> collect
    collect -- "Send × M (new boards)" --> fetch_source
    plan_sources -. "nothing to fetch" .-> finish
    collect -- "no candidates" --> finish --> E((END))
```

The generated diagram (`docs/graphs/discover.md`) also shows the hidden `__error_handler__fetch_source` and `__error_handler__scan_site` nodes.

## State

Defined in [[discover-state]]: `DiscoverInput` (`only`, `include_feeds`, `include_sites`, `discovery`), `DiscoverState`, `DiscoverOutput` (`run_id`, `summary`), and `FetchTask` — the private `Send` payload (`source`, `run_id`, `round`), not graph state. Key: `results: Annotated[list[SourceResult], operator.add]` (the reducer merging parallel records). `round` 0 = known sources, 1 = probes. Job descriptions are deliberately absent.

## Nodes

| Node | What it does | Module |
|---|---|---|
| `plan_sources` | `registry.plan()`: sync `data/boards.json`, add discovered boards, feeds and `site:naukri` (if enabled), interleave by ATS; start the run | [[discover-nodes]], [[discover-registry]] |
| `fetch_source` | one board/feed via `BOARD_FETCHERS`/`FEED_FETCHERS`; `upsert_postings()` straight to SQLite; returns one `SourceResult` | [[discover-sources-boards]], [[discover-sources-feeds]], [[core-jobs]], [[core-http]] |
| `scan_site` | Naukri search pages in the automation Chrome (`browser.page(attach=True)`), `naukri.scan()`, heartbeat per page, progress via `stream_writer` | [[discover-sources-naukri]], [[core-browser]] |
| `fetch_failed` | error handler for both: records an `error` result and `goto="collect"` | [[discover-nodes]] |
| `collect` | barrier: `record_round()` (source health, fail streaks); in round 0 `find_candidates()` from links in new JDs | [[discover-registry]], [[discover-sources-links]] |
| `finish` | summary (ok/empty/not_found/error, jobs seen/new, discovered boards, errors) → `discover_runs` | [[discover-nodes]] |

## Edges and routing

- `dispatch` (conditional edge from `plan_sources` and from `collect`): round 0 → sources, round 1 → candidates; returns `Send("scan_site")` for `kind == "site"` else `Send("fetch_source")`; nothing → `"finish"`. One fan-out, two target nodes.
- `fetch_source → collect`, `scan_site → collect`, `finish → END`.

## Policies

| Node | Retry | Timeout | Error handler |
|---|---|---|---|
| `fetch_source` | `RetryPolicy(max_attempts=3, initial_interval=2, backoff_factor=3, retry_on=(TransientHTTPError, NodeTimeoutError))` — explicit `retry_on` replaces the default, so timeouts are listed | `TimeoutPolicy(run_timeout=180)` | `fetch_failed` |
| `scan_site` | `max_attempts=1` (a login page won't go away by retrying) | `run_timeout = scan_max_minutes·60`, `idle_timeout = scan_idle_seconds`, `refresh_on="heartbeat"` | `fetch_failed` |

Failure split ([[ADR-012-fan-out-failures]]): 404 → caught, `not_found` record; 429/5xx/timeout → retried; anything else → error handler. Concurrency: `max_concurrency` from `[discover]` (16).

## Interrupts and checkpointing

None. A one-shot run with no checkpointer; idempotent upserts make retried tasks safe.

## How it is run

- CLI: `jobhunt discover [--only ID] [--no-feeds] [--no-sites] [--no-discovery] [--fresh]` — streams `["updates", "custom"]` ([[CLI reference#jobhunt discover]]).
- [[Daily run]]: `step_discover` (starts Chrome first if Naukri is on).
- Studio: graph `discover` (real HTTP, writes `state/jobhunt.db`).

## Data

Writes [[table-jobs]], [[table-job_texts]], [[table-boards]], [[table-source_runs]], [[table-discover_runs]]; reads/writes [[HTTP cache database]].

## ADRs

[[ADR-010-http-client]] · [[ADR-011-postings-out-of-state]] · [[ADR-012-fan-out-failures]] · [[ADR-013-board-registry]] · [[ADR-035-naukri-scan-in-the-browser]]

## Chapters and concepts

[[Ch03-parallelism]], [[Ch04-reliability]] — [[Send fan-out]], [[State and reducers]], [[Super-step]], [[max_concurrency]], [[Input and output schemas]], [[RetryPolicy]], [[TimeoutPolicy]], [[Error handlers]], [[Idle timeout and heartbeat]], [[Custom stream]], [[Source health]], [[Board registry]], [[Errors as data]].

## Tests

[[Test suite#test_discover_graph.py]] · [[Test suite#test_sources.py]] · [[Test suite#test_naukri_source.py]]

## Related

- [[Graphs MOC]]
- [[Triage (graph)]]
- [[pkg-discover]]
- [[discover-graph]]
- [[Runbook - daily run]]
- [[Domain database]]
