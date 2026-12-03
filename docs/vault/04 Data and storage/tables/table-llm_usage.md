---
type: table
tags: [jobhunt/table, jobhunt/budget]
source: src/jobhunt/core/db.py
milestone: M0
aliases: [llm_usage]
---

# table-llm_usage

> **The LLM spend ledger: one row per model call, summed per local day to enforce the daily budget.**

Added by migration **1** (M0) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER PK | row id |
| `day` | TEXT NOT NULL | **local** date `YYYY-MM-DD` — the budget resets at local midnight |
| `at` | TEXT NOT NULL, default now (UTC ISO with ms) | when the call finished |
| `role` | TEXT NOT NULL | `fast` / `smart` / `judge` / `embeddings` ([[Model roles]]) |
| `model` | TEXT NOT NULL | `provider:model` string actually used |
| `input_tokens` | INTEGER NOT NULL | from LangChain usage metadata |
| `output_tokens` | INTEGER NOT NULL | 〃 |
| `cost_usd` | REAL NOT NULL | tokens × `price_per_mtok` from [[config-models]] |

## Indexes

- `llm_usage_day` on `(day)` — `spent_today()` is a `SUM(cost_usd) WHERE day = ?`.

## Who reads / writes

- **Writes:** `BudgetTracker.record()` in [[core-budget]], driven by `budget.atrack(role)` around every LLM call in [[triage-nodes]], [[triage-evaluation]], [[answers-nodes]], [[tailor-nodes]], [[apply-nodes]] (form agent), [[tracker-nodes]], [[playground-jd-summary]]. Usage comes from `get_usage_metadata_callback()`.
- **Reads:** `spent_today`, `remaining`, `ensure_available` (raises `BudgetExceeded` at `[budget] daily_usd_cap`), `by_role_today` for `jobhunt budget` ([[cli]]); [[evals-harness]] uses `spent_today` to report an eval's cost.

## Notes

- Raising (not returning) `BudgetExceeded` matters for caching: see [[LLM cache database]].
- Rows are never deleted; the table is the history of what the project cost.

## Related

- [[LLM budget]]
- [[core-budget]]
- [[ADR-008-llm-budget]]
- [[config-settings]]
- [[Domain database]]
- [[CLI reference#jobhunt budget]]
