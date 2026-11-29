# ADR-008: Daily LLM budget with a hard stop

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M0

## Context
Triage may score hundreds of job descriptions a day; tailoring and the form
agent use the expensive role. A bug (an unbounded loop, a fan-out over the whole
database) could spend real money quickly.

## Options considered
1. **Provider dashboard limits only** — coarse, per account, no per-role insight.
2. **Track only** — record spend, never stop.
3. **Track + hard stop** — record every call's tokens, price them per role, refuse new calls once the day's cap is reached.

## Decision
Option 3. LLM calls run inside `budget.atrack(role)`, which:
1. refuses to start (`BudgetExceeded`) if today's spend ≥ `budget.daily_usd_cap`;
2. measures tokens with LangChain's `get_usage_metadata_callback()` (works for
   any provider that reports `usage_metadata`);
3. prices them with the role's `price_per_mtok` from `models.toml` and writes a
   row to `llm_usage` in the domain DB.

Nodes catch `BudgetExceeded` and return it as state (e.g. leave a job
`untriaged` until tomorrow) instead of failing the run.

## Consequences
- The check happens before a call, so one call can overshoot the cap by its own cost.
- Prices in config must be kept current; spend is an estimate.
- A provider that reports no usage would be invisible: the live test asserts usage is reported.
- `jobhunt budget` shows today's spend by role.

## Links
- https://docs.langchain.com/oss/python/langchain/models
- `src/jobhunt/core/budget.py`, `tests/test_core.py`
