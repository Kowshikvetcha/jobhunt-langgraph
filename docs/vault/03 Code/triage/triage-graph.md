---
type: module
tags: [jobhunt/module, jobhunt/triage, jobhunt/graph]
source: src/jobhunt/triage/graph.py
milestone: M2
aliases: [triage/graph.py, jobhunt.triage.graph, triage graph wiring]
---
# triage-graph

> The wiring of the `triage` graph: seven nodes, three `Send` fan-outs each followed by a barrier node, HTTP and LLM retry/timeout policies, error handlers, and a `CachePolicy` on the two LLM nodes.

## Purpose
Builds the rules-first funnel of [[Triage (graph)]]: title gate → (fetch missing JDs) → deterministic
gates → LLM fit assessment → code verdict → judge for borderline jobs → summary. All behaviour is in
[[triage-nodes]]; this file decides *how* each node may fail, retry, time out and be cached.

## Where it sits
- Called by [[cli]] (`jobhunt triage`) and [[runner]] (`step_triage`), both compiling
  `build(cache_days=...).compile(cache=SqliteCache(state/llm_cache.db))` ([[LLM cache database]]).
- Studio loads the exported `graph` (no cache backend) via [[config-langgraph-json]].
- Imports node and routing functions from [[triage-nodes]], schemas from [[triage-state]], `TransientHTTPError` from [[core-http]].

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `HTTP_RETRY` | const `RetryPolicy` | same as discover: 3 attempts, 2 s/6 s back-off, `retry_on=(TransientHTTPError, NodeTimeoutError)` |
| `LLM_RETRY` | const `RetryPolicy` | `max_attempts=2`, `initial_interval=5.0`, `retry_on=(NodeTimeoutError,)` only |
| `LLM_TIMEOUT` | const `TimeoutPolicy` | `run_timeout=300` s (includes waiting for the rate limiter) |
| `DAY` | const | seconds per day, for the cache TTL |
| `build(cache_days=30, http_retry=, llm_retry=, llm_timeout=)` | function | uncompiled builder; `ttl = cache_days * DAY` (0 → no TTL) |
| `graph` | compiled graph | `build().compile(name="triage")` for Studio and `jobhunt diagrams` |

## Nodes and policies
| Node | Input | Retry | Timeout | Error handler | Cache |
|---|---|---|---|---|---|
| `select_jobs` | state | — | — | — | — |
| `fetch_jd` | `JDTask` | `HTTP_RETRY` | 120 s | `fetch_jd_failed` | — |
| `apply_rules` | state | — | — | — | — |
| `assess_fit` | `FitTask` | `LLM_RETRY` | `LLM_TIMEOUT` | `assess_failed` | `CachePolicy(key_func=fit_cache_key, ttl)` |
| `review` | state | — | — | — | — |
| `judge` | `JudgeTask` | `LLM_RETRY` | `LLM_TIMEOUT` | `judge_failed` | `CachePolicy(key_func=judge_cache_key, ttl)` |
| `finish` | state | — | — | — | — |

## Edges and routing
- `START -> select_jobs`
- `select_jobs --route_jd--> [fetch_jd, apply_rules]`
- `fetch_jd -> apply_rules`
- `apply_rules --route_fit--> [assess_fit, finish]`
- `assess_fit -> review`
- `review --route_judge--> [judge, finish]`
- `judge -> finish`, `finish -> END`

Each router returns a list of `Send`s or the next node's name ([[Conditional edges]], [[Send fan-out]]).
Each fan-out is followed by a barrier node that reads the merged reducer output and writes verdicts.

```mermaid
flowchart LR
    S((START)) --> select_jobs
    select_jobs -- "Send x N (list-only boards)" --> fetch_jd --> apply_rules
    select_jobs -. "no JD to fetch" .-> apply_rules
    apply_rules -- "Send x M (passed the rules)" --> assess_fit --> review
    apply_rules -. "none passed" .-> finish
    review -- "Send x K (borderline)" --> judge --> finish
    review -. "none borderline" .-> finish
    fetch_jd -. "failed" .-> H1["__error_handler__fetch_jd"] -- goto --> apply_rules
    assess_fit -. "failed / budget" .-> H2["__error_handler__assess_fit"] -- goto --> review
    judge -. "failed / budget" .-> H3["__error_handler__judge"] -- goto --> finish
    finish --> E((END))
```
The generated diagram is in `docs/graphs/triage.md` (hidden `__error_handler__*` nodes appear without edges).

## Policies, and why
- **One retry layer per failure kind.** The provider SDK already retries 429/5xx (honouring
  `Retry-After`, `max_retries` in [[config-models]]); retrying again in the graph would multiply
  attempts, so LLM nodes retry only a hung call (`NodeTimeoutError`) ([[Ch06-models-judges-cost]]).
- **`BudgetExceeded` is not retried**: the error handler records the job as `pending`.
- **Caching needs pure nodes**: on a cache hit the node body does not run, so `assess_fit` and `judge`
  only read, call the model and return; all writes happen in `review` and `finish` ([[ADR-015-llm-cache]]).

## Design decisions
- [[ADR-014-rules-first-llm-facts]] — funnel; LLM extracts facts; code decides; judge only for borderline.
- [[ADR-015-llm-cache]] — `CachePolicy` + `SqliteCache`; pure LLM nodes; failures raised.
- [[ADR-012-fan-out-failures]] — the same error-handler pattern as discover.
- [[ADR-008-llm-budget]] — the daily cap that raises `BudgetExceeded`.

## Concepts used
[[StateGraph]] · [[Send fan-out]] · [[Conditional edges]] · [[CachePolicy]] · [[RetryPolicy]] · [[TimeoutPolicy]] · [[Error handlers]] · [[Input and output schemas]] · [[Rules-first funnel]] · [[LLM-as-judge]] · [[LLM budget]]

## Libraries
[[lib-langgraph]] (`CachePolicy`, `SqliteCache` from `langgraph.cache.sqlite` in the CLI).

## Config and data
`[triage.llm] cache_days`, `max_concurrency` ([[config-settings]]); the cache file is the [[LLM cache database]].

## Tests
[[Test suite#test_triage_graph.py]] — funnel, judge, cache skips the model on retriage, budget leaves jobs pending, rules only, list-only JD fetch.

## Gotchas
- `# LEARN:` `CachePolicy` replays a node's earlier update for the same key; it works only because the cached nodes are pure.
- Studio runs are uncached: the exported `graph` is compiled without a cache backend.
- `SqliteCache` has no `close()`; on Windows its file stays locked until garbage-collected ([[ADR-015-llm-cache]]).

## Related
[[Triage (graph)]] · [[triage-nodes]] · [[triage-state]] · [[pkg-triage]] · [[Ch05-llm-nodes]] · [[Ch06-models-judges-cost]] · [[CLI reference#jobhunt triage]]
