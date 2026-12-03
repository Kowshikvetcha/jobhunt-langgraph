---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/llm]
source: src/jobhunt/core/budget.py
milestone: M0
aliases: [core/budget.py, jobhunt.core.budget, BudgetTracker, BudgetExceeded, atrack]
---

# core/budget.py

> **A daily LLM budget with a hard stop: every call inside `budget.atrack(role)` is measured, priced by role and written to `llm_usage`; at the cap the next call raises `BudgetExceeded`.**

## Purpose

Triage may score hundreds of descriptions a day; a bug (an unbounded loop, a fan-out over the whole database) could spend real money fast. This module checks the day's spend **before** each call and records the call's real tokens **after** it, using LangChain's usage callback, so it works for any provider that reports usage ([[ADR-008-llm-budget]]).

## Where it sits

- **Built by:** [[core-services]] on the domain DB connection, with the daily cap from `[budget]` and per-role prices from [[core-models]].
- **Used by:** every LLM node (`async with services.budget.atrack(role):`) — [[triage-nodes]], [[answers-nodes]], [[tailor-nodes]], [[tracker-nodes]], [[apply-nodes]] (form agent), [[playground-jd-summary]]; [[cli]] `budget` and `doctor`; [[evals-harness]] (cost of a run = spend after − spend before).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `BudgetExceeded` | exception | today's spend reached the cap |
| `UsageRow` | dataclass | `role`, `model`, `input_tokens`, `output_tokens`, `cost_usd` |
| `BudgetTracker(conn, daily_usd_cap, prices, today=date.today)` | class | the tracker; `today` is injectable for tests |
| `.spent_today()` | method | `SUM(cost_usd)` for today's `day` |
| `.remaining()` | method | cap − spent, never negative |
| `.by_role_today()` | method | calls, tokens and cost grouped by role and model (`jobhunt budget`) |
| `.ensure_available()` | method | raises `BudgetExceeded` if spent ≥ cap |
| `.record(role, handler)` | method | one `llm_usage` row per model the handler saw, priced with the role's `Price` |
| `.track(role)` | context manager | sync: check, measure, record |
| `.atrack(role)` | async context manager | async: the SQLite check and write run in `asyncio.to_thread` |

## How it works

```mermaid
sequenceDiagram
    participant N as LLM node
    participant B as BudgetTracker
    participant DB as llm_usage
    N->>B: async with atrack("fast")
    B->>DB: spent_today() (worker thread)
    alt spent >= cap
        B-->>N: raise BudgetExceeded
    else
        B->>N: handler (get_usage_metadata_callback)
        N->>N: model.ainvoke(...)  (tokens summed per model)
        N->>B: exit block
        B->>DB: record(role, handler) (worker thread)
    end
```

Nodes catch `BudgetExceeded` and return it as state (a job left `pending` until tomorrow, `error` in the JD summary) instead of failing the run ([[Errors as data]]).

## Design decisions

- [[ADR-008-llm-budget]] — track + hard stop, priced per role.
- [[ADR-005-async-first]] — `atrack` keeps SQLite off the event loop.
- [[ADR-009-sqlite]] — the ledger lives in the domain DB.

## Concepts used

[[LLM budget]] · [[Model roles]] · [[Errors as data]]

## Libraries

[[lib-langchain]] (`langchain_core.callbacks.get_usage_metadata_callback`, `UsageMetadataCallbackHandler`) · [[lib-sqlite]]

## Config and data

`[budget] daily_usd_cap` in [[config-settings]]; `price_per_mtok` per role in [[config-models]]; writes [[table-llm_usage]] in the [[Domain database]].

## Tests

[[Test suite#test_core.py]] — usage recorded from callbacks, the hard stop, the budget is per day. The jd_summary, triage, tailor and tracker tests also run budget paths.

## Gotchas

- **The callback sees every model inside the block** (LEARN), even one called deep inside a LangGraph node: no provider-specific code.
- **Blocking-call detection** (LEARN): under `langgraph dev`, a sync DB call inside an async node raises; `atrack` moves it to a thread.
- The check is **before** a call, so one call can overshoot the cap by its own cost.
- **Check the budget before building the client**: a model is created *inside* the `atrack` block, so a missing key never hides a reached cap ([[Ch01-langgraph-mental-model]]).
- Embedding calls are not counted (chat models only).

## Related

- [[core-models]]
- [[table-llm_usage]]
- [[LLM budget]]
- [[ADR-008-llm-budget]]
- [[Ch06-models-judges-cost]]
- [[CLI reference#jobhunt budget]]
- [[pkg-core]]
