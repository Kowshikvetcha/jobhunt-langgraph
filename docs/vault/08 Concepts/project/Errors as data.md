---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/reliability]
source: src/jobhunt/discover/nodes.py, src/jobhunt/runner.py, src/jobhunt/apply/nodes.py
milestone: M0
aliases: [expected failures, raise for bugs, return data]
---
# Errors as data

> **In one sentence:** expected failures (a 404, a spent budget, a form field that did not stick) are returned as records; only bugs and environment failures are raised.

## Why it matters here
An exception fails a whole [[Super-step]] — every sibling of a fan-out with it — and "the board is down" must never look like "the board has no jobs" ([[ADR-012-fan-out-failures]]).

## How jobhunt uses it
- `fetch_source` ([[discover-nodes]]) catches `BoardNotFound` → a `not_found` record; transient errors raise for [[RetryPolicy]]; what still fails becomes an `error` row via [[Error handlers]]; all land in [[Source health]].
- `fill_form` ([[apply-nodes]]): a busy browser **raises** (the row's `last_error`, `jobhunt continue` retries); a field not found is **data** (`problems` in the report you approve).
- The [[runner]]'s `_one` records a failed or timed-out step and runs the next; outcomes go to `state/run_status.json` ([[Run status files]]).
- `jd_summary` returns `{"error": ...}` when the budget is spent.

## The shape
| Failure | Example | Handled as |
|---|---|---|
| expected | board answers 404 | caught, `not_found` |
| transient | 429, timeout | raised, retried |
| permanent / bug | 403, `KeyError` | raised, error handler → `error` |

## Gotchas
- Exception to the rule: in a **cached** node `BudgetExceeded` must raise, because returned data would be cached ([[CachePolicy]]).
- After a submit click, errors are never "failed" — they become `submit_unconfirmed` ([[Attempt lifecycle]]).

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch04-reliability]] · [[Ch12-browser-nodes]]

## Related
[[Error handlers]] · [[Source health]] · [[Fail closed]] · [[Daily run]] · [[LLM budget]]
