---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/cost]
source: src/jobhunt/triage/graph.py, src/jobhunt/triage/nodes.py, src/jobhunt/cli.py, src/jobhunt/runner.py
milestone: M2
aliases: [cache_policy, SqliteCache, node cache, fit_cache_key, judge_cache_key]
---
# CachePolicy

> **In one sentence:** `add_node(..., cache_policy=CachePolicy(key_func, ttl))` plus `compile(cache=SqliteCache(...))` skips a node whose key was seen before and replays its stored update instead of running it.

## Why it matters here
Triage asks the same LLM questions again whenever thresholds or rules change. With the cache, `jobhunt triage --retriage` re-checked all ~19,000 jobs in 20 s for $0.0000 with identical verdicts ([[ADR-015-llm-cache]]).

## How jobhunt uses it
- `assess_fit` and `judge` in [[triage-graph]], `ttl = cache_days * DAY` (default 30 days).
- Keys: `fit_cache_key` / `judge_cache_key` in [[triage-nodes]] hash `PROMPT_VERSION` plus every field of the `Send` payload (job id, title, company, location, JD hash, masked profile hash, model) — everything that changes the answer, nothing else ([[Prompt version]]).
- The backend is given at compile time in `cli.triage` and `runner.step_triage`: `SqliteCache(path=state/llm_cache.db)` ([[LLM cache database]]). The Studio export has no cache backend.

## The shape
```python
builder.add_node("assess_fit", assess_fit,
    cache_policy=CachePolicy(key_func=fit_cache_key, ttl=ttl),
    retry_policy=llm_retry, timeout=llm_timeout, error_handler=assess_failed)
graph = build(cache_days=30).compile(cache=SqliteCache(path=str(llm_cache_db)))
```

## Gotchas
- Cached nodes must be **pure**: on a hit the body never runs, so DB writes live in `review`/`finish`.
- Exceptions are never cached; that is why `assess_fit` **raises** `BudgetExceeded` instead of returning it ([[LLM budget]]).
- `get_graph()` (diagrams, Studio) calls the key function with placeholder input: use `task.get(...)`.
- `SqliteCache` has no `close()`; on Windows its file stays locked until garbage-collected.

## Learn more
[[Ch06-models-judges-cost]] · [[ADR-015-llm-cache]] · [[Spikes]] · [[Test suite#test_triage_graph.py]]

## Related
[[Prompt version]] · [[LLM budget]] · [[Profile minimisation]] · [[Triage (graph)]] · [[LLM cache database]]
