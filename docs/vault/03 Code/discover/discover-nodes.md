---
type: module
tags: [jobhunt/module, jobhunt/discover]
source: src/jobhunt/discover/nodes.py
milestone: M1
aliases: [discover/nodes.py, jobhunt.discover.nodes, plan_sources, fetch_source, scan_site, fetch_failed]
---
# discover-nodes

> The nodes and the routing function of the discover graph: plan what to fetch, fan out one task per source, persist postings in the map step, record health in the reduce step, probe new boards, summarise.

## Purpose
Every behaviour of [[Discover (graph)]] lives here (wiring is in [[discover-graph]]). The module is
the textbook map-reduce with two project twists: the **map step writes to the database** (so state
stays small, [[ADR-011-postings-out-of-state]]) and **failures are sorted three ways** so every
source ends the run with exactly one health record ([[ADR-012-fan-out-failures]]). All nodes are
`async` and push blocking SQLite/file work through `asyncio.to_thread` ([[ADR-005-async-first]]).

## Where it sits
- Wired by [[discover-graph]]; state types from [[discover-state]].
- Calls: [[discover-registry]] (`plan`, `find_candidates`), [[pkg-discover-sources]]
  (`BOARD_FETCHERS`, `FEED_FETCHERS`, `BoardNotFound`, `SourceOptions`, [[discover-sources-naukri]]).
- Services via [[core-context]] (`get_services`, `get_http`): `services.jobs` ([[core-jobs]]),
  `services.browser` ([[core-browser]]), `services.settings` ([[core-settings]]), HTTP client ([[core-http]]).

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `SUMMARY_MAX_ERRORS` | const (20) | at most this many failures listed in the run summary (all are in `source_runs`) |
| `new_run_id()` | function | sortable unique id `YYYYMMDDTHHMMSS-xxxxxx` |
| `_result(task, status, ...)` | helper | builds one `SourceResult` (counts, error, `duration_ms`) |
| `plan_sources` | node | `registry.plan(...)` → sources; `jobs.start_run(run_id)`; returns `run_id`, `round=0`, `sources`, `candidates=[]` |
| `dispatch` | routing fn | round 0 → `sources`, round 1 → `candidates`; empty → `"finish"`; else one `Send` per source: `scan_site` for `kind=="site"`, else `fetch_source` |
| `fetch_source` | node (map) | one board/feed: fetcher → `jobs.upsert_postings` → `{"results": [record]}`; `BoardNotFound` → `not_found` record |
| `scan_site` | node (map, long) | Naukri in your automation Chrome: `browser.page(attach=True)`, `naukri.scan(...)` with heartbeats and progress |
| `fetch_failed` | error handler | turns a task that failed for good into an `error` record, `Command(goto="collect")` |
| `collect` | node (reduce) | writes this round's results (`jobs.record_round`), finds board candidates in round 0, sets `round+1` |
| `finish` | node | builds the summary, `jobs.finish_run(run_id, summary)` |

## How it works
1. **`plan_sources`** — sites are planned only when `[naukri] enabled` and input `include_sites` is not false.
2. **`dispatch`** — a [[Conditional edges|conditional edge]] that returns a list of `Send`s ([[Send fan-out]]). One fan-out may target *different* nodes; all tasks share one [[Super-step]], up to [[max_concurrency]] at a time.
3. **`fetch_source`** — input is the `FetchTask` payload, not the state. Postings are upserted *here* (idempotent `ON CONFLICT ... RETURNING`), so a retried task cannot duplicate jobs. Status is `ok` if any posting was seen, else `empty`.
4. **`scan_site`** — passes callables into `naukri.scan` (`lengths` → `jobs.text_lengths`, `save` → `upsert_postings`, `beat` → `runtime.heartbeat`, `progress` → `runtime.stream_writer`), so the scanner knows nothing of LangGraph. An expected stop (login page, bot check) becomes an `error` record that still keeps `jobs_seen`/`jobs_new`. No browser configured → `error` record.
5. **`collect`** — runs once per round after every task (the barrier). In round 0 with `discovery` on and `max_probe > 0`, it asks `registry.find_candidates` for unknown boards linked from new postings.
6. **`finish`** — summary keys: `sources`, `ok`, `empty`, `not_found`, `error` (round 0 only), `jobs_seen`, `jobs_new`, `probed`, `discovered` (probes with status `ok` and ≥ 1 posting), `errors` (first 20).

### Failure handling (three ways)
| Failure | Example | Handled by | Recorded as |
|---|---|---|---|
| expected | 404/410 | caught in `fetch_source` | `not_found` |
| transient | 429, 5xx, timeout | raised → [[RetryPolicy]] | `ok` after retry, or `error` |
| anything else / retries exhausted | 403, wrong JSON shape, bug | raised → `fetch_failed` | `error` with exception text (≤ 500 chars) |

## Design decisions
- [[ADR-011-postings-out-of-state]] — persist in the map step, return counts only.
- [[ADR-012-fan-out-failures]] — the three-way split and `goto="collect"`.
- [[ADR-013-board-registry]] — candidates verified only by a real posting.
- [[ADR-035-naukri-scan-in-the-browser]] — `scan_site`, heartbeats, custom stream.
- [[ADR-005-async-first]] — `asyncio.to_thread` for blocking work.

## Concepts used
[[Send fan-out]] · [[State and reducers]] · [[Super-step]] · [[Error handlers]] · [[Errors as data]] ·
[[Idle timeout and heartbeat]] · [[Custom stream]] · [[Runtime context]] · [[Dependency injection]] · [[Source health]] · [[Board registry]] · [[Launch vs attach]]

## Libraries
[[lib-langgraph]] (`Send`, `Command`, `Runtime`, `NodeError`) · [[lib-python-stdlib]] (`asyncio`, `uuid`, `collections.Counter`).

## Config and data
- `[discover] feeds`, `max_probe`, `reject_retry_days`, `large_board_country`; `[naukri]` ([[config-settings]], [[data-preferences]]).
- Writes [[table-jobs]], [[table-job_texts]] (via upsert), [[table-source_runs]], [[table-boards]] (streaks, via `record_round`), [[table-discover_runs]] (start/finish) in the [[Domain database]].

## Tests
[[Test suite#test_discover_graph.py]] · [[Test suite#test_naukri_source.py]] · [[Test suite#test_jobs_repo.py]]

## Gotchas
- `# LEARN:` the error handler runs as a hidden node with **no edges**. Without `goto="collect"`, a run where *every* fetch fails (no network) would stop silently with no health records.
- `# LEARN:` the handler's update *replaces* the failed task's update; the other tasks are unaffected.
- `# LEARN:` `scan_site` is a 10–30 minute node; a fixed short `run_timeout` would kill healthy scans, hence the idle timeout + `runtime.heartbeat()` after every page.
- The `results` reducer merges records in no fixed order, so `collect` filters by `round` instead of relying on order.

## Related
[[discover-graph]] · [[discover-state]] · [[discover-registry]] · [[discover-sources-naukri]] · [[core-jobs]] · [[Discover (graph)]] · [[Ch03-parallelism]] · [[Ch04-reliability]]
