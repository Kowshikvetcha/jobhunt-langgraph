---
type: module
tags: [jobhunt/module, jobhunt/discover, jobhunt/graph]
source: src/jobhunt/discover/graph.py
milestone: M1
aliases: [discover/graph.py, jobhunt.discover.graph, discover graph wiring]
---
# discover-graph

> The wiring of the `discover` graph: five nodes, one `Send` fan-out used twice, and the retry, timeout and error-handler policies that keep one broken board from failing the run.

## Purpose
`graph.py` only *wires* the graph; all behaviour lives in [[discover-nodes]]. It builds a
[[StateGraph]] over [[discover-state]], attaches per-node [[RetryPolicy]] / [[TimeoutPolicy]] /
[[Error handlers]], and exports a compiled `graph` for Studio and `jobhunt diagrams`. Keeping the
policies here (not inside nodes) means every reliability decision is visible in one file and in
Studio ([[ADR-012-fan-out-failures]]).

## Where it sits
- Graph overview: [[Discover (graph)]] (M1; Naukri added in M7).
- Called by: [[cli]] (`jobhunt discover`, with `build(site=site_timeout(settings.naukri))`),
  [[runner]] (`step_discover` of the [[Daily run]]), Studio via [[config-langgraph-json]] (graph `discover`).
- Calls: node functions from [[discover-nodes]]; `TransientHTTPError` from [[core-http]];
  `NaukriSettings` from [[core-settings]]; `AppContext` from [[core-context]].

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `FETCH_RETRY` | const `RetryPolicy` | 3 attempts, 2 s then 6 s back-off (`initial_interval=2.0`, `backoff_factor=3.0`, jitter), `retry_on=(TransientHTTPError, NodeTimeoutError)` |
| `FETCH_TIMEOUT` | const `TimeoutPolicy` | `run_timeout=180` s per attempt (includes waiting for the host's politeness gap) |
| `site_timeout(cfg)` | function | Naukri scan limits: `run_timeout = scan_max_minutes*60`, `idle_timeout = scan_idle_seconds`, `refresh_on="heartbeat"` |
| `SITE_RETRY` | const `RetryPolicy` | `max_attempts=1`: a browser scan is never retried by the graph |
| `build(retry=, timeout=, site=)` | function | returns the **uncompiled** builder; tests pass fast policies, the CLI passes real scan limits |
| `graph` | compiled graph | `build().compile(name="discover")`, exported for Studio and diagrams |

## Nodes
| Node | Function | Input | Policies |
|---|---|---|---|
| `plan_sources` | `plan_sources` | `DiscoverState` | none |
| `fetch_source` | `fetch_source` | `FetchTask` (Send payload) | `FETCH_RETRY`, `FETCH_TIMEOUT`, `error_handler=fetch_failed` |
| `scan_site` | `scan_site` | `FetchTask` (Send payload) | `SITE_RETRY`, `site_timeout(...)`, `error_handler=fetch_failed` |
| `collect` | `collect` | `DiscoverState` | none |
| `finish` | `finish` | `DiscoverState` | none |

## Edges and routing
- `START -> plan_sources`
- `plan_sources --dispatch--> [fetch_source, scan_site, finish]` ([[Conditional edges]] returning `Send`s)
- `fetch_source -> collect`, `scan_site -> collect` (the [[Super-step]] barrier = the reduce step)
- `collect --dispatch--> [fetch_source, finish]` (round 1: probes of newly found boards)
- `finish -> END`

The path lists passed to `add_conditional_edges` name every node `dispatch` can reach, so the drawn
diagram is complete. The same `dispatch` routes from two places, which makes a bounded two-round loop.

```mermaid
flowchart LR
    S((START)) --> plan_sources
    plan_sources -- "Send x N (boards, feeds)" --> fetch_source
    plan_sources -- "Send (site:naukri)" --> scan_site
    plan_sources -. "nothing to fetch" .-> finish
    fetch_source --> collect
    scan_site --> collect
    fetch_source -. "failed for good" .-> EH1["__error_handler__fetch_source"]
    scan_site -. "failed / idle timeout" .-> EH2["__error_handler__scan_site"]
    EH1 -- "goto" --> collect
    EH2 -- "goto" --> collect
    collect -- "Send x M (new boards, round 1)" --> fetch_source
    collect -. "no candidates" .-> finish
    finish --> E((END))
```

The generated diagram (`docs/graphs/discover.md`, from `jobhunt diagrams`) shows the two hidden
`__error_handler__*` nodes with no edges: that is how LangGraph runs a node-level error handler.

## Policies, and why
- **Retry only what can succeed later.** An explicit `retry_on` *replaces* LangGraph's default
  rule, so `NodeTimeoutError` must be listed to keep timeouts retried ([[Ch04-reliability]]).
- **HTTP never retries by itself**: [[core-http]] raises `TransientHTTPError` and the graph decides ([[ADR-010-http-client]]).
- **A long browser node gets its own clock**: [[Idle timeout and heartbeat]]. The idle clock restarts
  only on `runtime.heartbeat()` (after each page load); `run_timeout` is a hard cap heartbeats never
  extend ([[ADR-035-naukri-scan-in-the-browser]]).
- **No retry for the scan**: a login page or bot check will not go away by asking again, and the scan
  already saved what it read.

## Design decisions
- [[ADR-012-fan-out-failures]] — expected failures as data, transient retried, rest to an error handler.
- [[ADR-010-http-client]] — retries live in the graph, not the HTTP client.
- [[ADR-011-postings-out-of-state]] — postings never enter state, so retries must be idempotent.
- [[ADR-035-naukri-scan-in-the-browser]] — a "site" source with idle timeout and heartbeats.

## Concepts used
[[StateGraph]] · [[Send fan-out]] · [[Conditional edges]] · [[Super-step]] · [[Input and output schemas]] ·
[[RetryPolicy]] · [[TimeoutPolicy]] · [[Error handlers]] · [[Idle timeout and heartbeat]] · [[Runtime context]] · [[Errors as data]]

## Libraries
[[lib-langgraph]] (`StateGraph`, `RetryPolicy`, `TimeoutPolicy`, `NodeTimeoutError`).

## Config and data
- `[naukri] scan_idle_seconds`, `scan_max_minutes` via `site_timeout` ([[config-settings]], [[data-preferences]]).
- `[discover] max_concurrency` is passed by the caller as `config={"max_concurrency": ...}` ([[max_concurrency]]).

## Tests
- [[Test suite#test_discover_graph.py]] — retry once, no retry for bugs, timeout, every source failing, Studio graph compiles with handler and policies.
- [[Test suite#test_naukri_source.py]] — a page that never loads is stopped by the idle timeout.

## Gotchas
- `# LEARN:` an explicit `retry_on` drops the default rule; without `NodeTimeoutError` in the list, timeouts are not retried (pinned by the `send_retry_error_handler.py` spike, see [[Spikes]]).
- `# LEARN:` the 180 s cap covers the whole attempt *including* queueing behind a host's politeness gap, so it is generous; each HTTP request has its own 30 s timeout.
- `# LEARN:` `refresh_on="heartbeat"` (not `"auto"`): only a loaded page counts as progress; stream writes do not.

## Related
[[Discover (graph)]] · [[discover-nodes]] · [[discover-state]] · [[pkg-discover]] · [[Ch03-parallelism]] · [[Ch04-reliability]] · [[ADR-012-fan-out-failures]] · [[CLI reference#jobhunt discover]]
