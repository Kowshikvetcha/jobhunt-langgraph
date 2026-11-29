# ADR-015: Cache LLM answers with LangGraph's `CachePolicy` + `SqliteCache`; LLM nodes stay pure; failures are raised

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M2

## Context
Triage is re-run often: daily, after a settings change, after a crash, after
the budget stopped it. Asking the same model the same question again is pure
waste. We needed caching that survives crashes and never caches a failure.

## Options considered
1. **A cache table of our own** (key → assessment) in the domain DB, managed by node code.
2. **LangGraph `CachePolicy`** on the LLM nodes with a persistent `SqliteCache` passed to `compile(cache=...)`.
3. **Provider-side caching only** (prompt-prefix caching). This lowers the price of repeated input tokens, but every call still happens and is still billed for output.

## Decision
Option 2 (option 3 comes free on top).
- `assess_fit` and `judge` carry a `CachePolicy` whose `key_func` hashes everything that changes the answer: job id, title, company, location, JD hash, masked-profile hash, model, `PROMPT_VERSION`; for the judge also the assessment. TTL 30 days (`[triage.llm] cache_days`).
- Cached nodes are **pure**: they read inputs, call the model, return. On a hit the body doesn't run, so all writes happen in the barrier nodes (`review`, `finish`).
- **Failures are raised, never returned.** `BudgetExceeded` and provider errors propagate, which LangGraph doesn't cache. The error handler records the job as `pending`. Verified in `scripts/spikes/cache_policy_send.py`.
- The stamp stored with each verdict = settings + `PROMPT_VERSION` + profile hash. Changing any of them re-triages every job; the cache answers whatever didn't change.

## Consequences
- Measured: a forced re-check of 19,383 jobs took 20 s and cost $0.0000.
- The CLI compiles with `SqliteCache(state/llm_cache.db)`. The Studio graph is compiled without a cache backend (Studio runs are uncached).
- Cache key functions must tolerate placeholder input: `get_graph()` calls them when drawing.
- `SqliteCache` has no `close()`; on Windows its file stays locked until garbage-collected.

## Links
- https://docs.langchain.com/oss/python/langgraph/use-graph-api (node caching)
- `langgraph.types.CachePolicy`, `langgraph.cache.sqlite.SqliteCache`
- `src/jobhunt/triage/graph.py`, `src/jobhunt/triage/nodes.py`
