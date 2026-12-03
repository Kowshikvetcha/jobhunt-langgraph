---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/llm]
source: docs/learn/06-models-judges-cost.md
milestone: M2
aliases: ["Chapter 06", "06 — Models, judges and cost"]
---

# Ch06 — Models, judges and cost: caching, budgets, retries

> **Roles keep graphs model-agnostic; `CachePolicy` + `SqliteCache` means never paying twice; the budget is *raised* in cached nodes so it is never cached; retries live in one layer per failure kind.**

## The problem
LLM calls are slow, cost money and occasionally fail. A daily pipeline must never pay twice for the same question, stop at a spending limit without losing work, retry what's worth retrying, and switch models without touching graph code.

## Concepts taught
- [[Model roles]] — nodes ask `achat("fast")` / `achat("judge")`; `config/models.toml` maps roles to `provider:model`. A judge from another provider family makes different mistakes.
- [[init_chat_model]] — how a role string becomes a model.
- [[CachePolicy]] — `key_func(node_input)`; on a hit the node does not run, its stored update is replayed. Key = job id, title, company, location, JD hash, masked-profile hash, model, `PROMPT_VERSION`. Cached nodes must be **pure**.
- [[LLM budget]] — in M0 the stop was *returned*; in a cached node that result would be cached, so `assess_fit` lets `BudgetExceeded` **raise**; the handler records `pending / budget_exhausted`.
- [[RetryPolicy]] — the OpenAI SDK already retries 429/5xx (with `Retry-After`); LLM nodes retry only `NodeTimeoutError` (avoid 3 × 3 attempts).
- [[max_concurrency]] + a per-role token bucket (`InMemoryRateLimiter`); waiting counts toward the node's 300 s timeout.
- [[Prompt version]] — in the cache key and the verdict stamp.

## In this repo
- [[triage-graph]] — `CachePolicy`, `LLM_RETRY`, `LLM_TIMEOUT`
- [[triage-nodes]] — `fit_cache_key`, `judge_cache_key`, `assess_failed`
- [[core-budget]] — daily cap, `atrack()`
- [[core-models]] — roles, rate limiters
- [[cli]] — `triage` compiles with `SqliteCache`
- [[LLM cache database]] · [[table-llm_usage]] · [[config-models]]
- [[Spikes]] — `cache_policy_send.py`

## Where the money goes
A full run cost ~$0.25: judge ~$0.22, fit ~$0.03 (expensive model, longest prompt, 22 of 36 in the borderline band). Knobs: narrow the band, cheaper judge model, `judge_borderline = false`. Daily cost stays low because only new and pending jobs are triaged, and providers cache the identical profile prefix.

## Gotchas we hit
- **`get_graph()` calls your cache key function** with placeholder input — keys must use `task.get(...)`.
- **`SqliteCache` has no `close()`** — on Windows its file stays locked until garbage-collected.
- **A changed prompt is a different question** — bumping `PROMPT_VERSION` costs a re-ask and re-checks every job.
- **The judge leans towards "apply"** (12 of 21 borderline on the first run) — acceptable since every submit needs you; a calibration question for evals.

## Try it
- [[CLI reference#jobhunt budget]] — spend today per role and model
- [[CLI reference#jobhunt triage]] — `--retriage`: everything again from the cache, $0
- [[CLI reference#jobhunt eval-triage]]
- Experiments: a tiny `daily_usd_cap` with the cache file renamed → jobs go `pending / budget_exhausted`, then restore and rerun for $0; point `judge` at `fast`'s model and compare.

## ADRs
- [[ADR-003-model-roles]] · [[ADR-008-llm-budget]] · [[ADR-015-llm-cache]]

## Next chapter
→ [[Ch07-checkpoints-threads]]

## Related
- [[Learn MOC]]
- [[Triage (graph)]]
- [[lib-openai-models]]
- [[Where to change things]]
