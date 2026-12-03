---
type: adr
tags: [jobhunt/adr, jobhunt/triage, jobhunt/llm]
source: docs/decisions/ADR-015-llm-cache.md
milestone: M2
aliases: [ADR-015, "ADR 015", LLM cache decision]
---

# ADR-015: Cache LLM answers with `CachePolicy` + `SqliteCache`; LLM nodes stay pure; failures are raised

> **`assess_fit` and `judge` carry a `CachePolicy` whose key hashes everything that changes the answer; the CLI compiles triage with a persistent `SqliteCache`; budget and provider errors raise, so they are never cached.**

## Status
Accepted · **M2** · 2026-11-29

## Context
- Triage is re-run often: daily, after a settings change, after a crash, after the budget stopped it.
- Asking the same model the same question twice is pure waste; caching must survive crashes and never cache a failure.

## Decision
- **Option 2:** LangGraph `CachePolicy` on the LLM nodes + `compile(cache=SqliteCache(...))` (provider prefix caching comes free on top).
- `key_func` hashes job id, title, company, location, JD hash, masked-profile hash, model, `PROMPT_VERSION`; the judge's key adds the assessment. TTL 30 days (`[triage.llm] cache_days`).
- **Cached nodes are pure:** read, call, return. On a hit the body doesn't run, so all DB writes happen in barrier nodes (`review`, `finish`).
- **Failures are raised, never returned:** `BudgetExceeded` and provider errors propagate (LangGraph doesn't cache exceptions); the error handler records the job as `pending`. Verified in `scripts/spikes/cache_policy_send.py`.
- The verdict stamp = settings + `PROMPT_VERSION` + profile hash: changing any re-triages every job, and the cache answers whatever didn't change.

## Alternatives considered
| Option | Verdict |
|---|---|
| Own cache table managed by node code | more code; easy to get purity and failure-caching wrong |
| **`CachePolicy` + `SqliteCache`** (chosen) | built in, persistent, keyed per node |
| Provider-side prefix caching only | cheaper input tokens, but every call still happens and output is billed |

## Consequences / trade-offs
- Measured: a forced re-check of 19,383 jobs took 20 s and cost $0.0000.
- The Studio graph is compiled without a cache backend (Studio runs are uncached).
- Key functions must tolerate placeholder input: `get_graph()` calls them when drawing.
- `SqliteCache` has no `close()`; on Windows its file stays locked until garbage-collected.

## Where in the code
- [[triage-graph]] — `CachePolicy`, `LLM_RETRY`, `LLM_TIMEOUT`
- [[triage-nodes]] — `fit_cache_key`, `judge_cache_key`, `assess_failed`
- [[cli]] — `triage` compiles with `SqliteCache(state/llm_cache.db)`
- [[LLM cache database]]
- [[Test suite#test_triage_graph.py]]

## Concepts
- [[CachePolicy]] — node-level caching
- [[Errors as data]] — and its exception: in a cached node, raise
- [[Prompt version]] — part of key and stamp
- [[Error handlers]] — turn a raised failure into `pending`

## Related ADRs
- [[ADR-008-llm-budget]] — `BudgetExceeded`
- [[ADR-012-fan-out-failures]] — the handler pattern
- [[ADR-014-rules-first-llm-facts]] — the nodes being cached
- [[ADR-017-home-country-gates]] — settings changes re-check for free

## Related
- [[Decisions MOC]]
- [[Ch06-models-judges-cost]]
- [[Triage (graph)]]
- [[Spikes]]
