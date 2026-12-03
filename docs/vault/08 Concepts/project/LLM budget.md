---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/cost]
source: src/jobhunt/core/budget.py
milestone: M0
aliases: [BudgetTracker, BudgetExceeded, daily_usd_cap, atrack, llm_usage]
---
# LLM budget

> **In one sentence:** every LLM call runs inside `budget.atrack(role)`, which checks the day's spend against a hard cap first and records tokens and cost to `llm_usage` after.

## Why it matters here
A pipeline that runs daily must stop at a spending limit **without losing work**: whatever was not asked today stays pending for tomorrow ([[ADR-008-llm-budget]]).

## How jobhunt uses it
- `BudgetTracker` in [[core-budget]]: `ensure_available`, `atrack`/`track`, `record`, `spent_today`, `by_role_today`; measures with LangChain's `get_usage_metadata_callback`, prices with the role's price ([[Model roles]]), writes [[table-llm_usage]].
- Cap: `[budget] daily_usd_cap` (default 2.0) ([[config-settings]]). `jobhunt budget` shows the day ([[CLI reference#jobhunt budget]]).
- How each node handles `BudgetExceeded`:
  - triage `assess_fit` / `judge` **raise** → `assess_failed` marks `pending / budget_exhausted` ([[CachePolicy]]);
  - answers: the question is asked of you; tailor: baseline résumé, or every draft item "unchecked";
  - tracker: unsorted mail stays pending; form agent: [[Hand-off]]; `jd_summary`: returned as `{"error": ...}`.

## The shape
```python
async with services.budget.atrack("fast"):           # raises BudgetExceeded at the cap
    model = (await services.models.achat("fast")).with_structured_output(FitAssessment)
    assessment = await model.ainvoke(messages)       # tokens recorded on exit
```

## Gotchas
- The cap is checked before each call, so with N calls in flight the day can overshoot by N calls.
- In a cached node, a returned "budget exhausted" would be cached and replayed: raise instead.
- Embedding calls are not counted.

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch06-models-judges-cost]] · [[ADR-008-llm-budget]]

## Related
[[Errors as data]] · [[Error handlers]] · [[Model roles]] · [[table-llm_usage]] · [[Domain database]]
