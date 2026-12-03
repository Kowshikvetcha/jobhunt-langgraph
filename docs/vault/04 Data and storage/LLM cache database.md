---
type: storage
tags: [jobhunt/storage, jobhunt/langgraph]
source: src/jobhunt/triage/graph.py
milestone: M2
aliases: [llm_cache.db, state/llm_cache.db, SqliteCache]
---

# LLM cache database

> **`state/llm_cache.db` — LangGraph's node cache for the triage LLM nodes, so a re-run never pays twice for the same assessment.**

## Owner

- Library: [[lib-langgraph]] — `langgraph.cache.sqlite.SqliteCache`; the schema belongs to the library.
- Path: `Paths.llm_cache_db` ([[core-settings]]).

## Where it is opened

The backend is given at **compile time**:
`build(cache_days=...).compile(cache=SqliteCache(path=state/llm_cache.db), name="triage")`
- in [[cli]] (`jobhunt triage`) and
- in [[runner]] (the daily run's triage step).

Studio runs of the triage graph have no persistent cache unless the server supplies one.

## What is cached

Node outputs, keyed per node by a [[CachePolicy]] in [[triage-graph]]:

| Node | Key function ([[triage-nodes]]) | TTL |
|---|---|---|
| `assess_fit` (role `fast`) | `fit_cache_key` — sha256 of `PROMPT_VERSION` + every `FitTask` field: job id, title, company, location, `jd_hash`, `profile_hash`, model | `[triage.llm] cache_days` (30) |
| `judge` (role `judge`) | `judge_cache_key` — the fit key + the fit result + judge model + `PROMPT_VERSION` | same |

Same key → the node is skipped and its earlier update is replayed.

## Why it is safe

- `assess_fit` and `judge` are **pure**: they read, call the model, return. Writes happen later in `review` / `finish`, so replaying a cached update has no missing side effect.
- `BudgetExceeded` is **raised**, never returned: an exception is not cached, so tomorrow's run asks the model again ([[LLM budget]]).
- Editing the profile changes its hash and so invalidates assessments; nothing else does ([[data-profile]]).
- Bumping `PROMPT_VERSION` invalidates everything ([[Prompt version]]).

## Related

- [[CachePolicy]]
- [[ADR-015-llm-cache]]
- [[triage-graph]]
- [[triage-nodes]]
- [[Triage (graph)]]
- [[HTTP cache database]]
- [[Ch06-models-judges-cost]]
- [[Storage MOC]]
