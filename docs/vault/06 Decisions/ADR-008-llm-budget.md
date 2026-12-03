---
type: adr
tags: [jobhunt/adr, jobhunt/foundations, jobhunt/llm]
source: docs/decisions/ADR-008-llm-budget.md
milestone: M0
aliases: [ADR-008, "ADR 008", LLM budget decision]
---

# ADR-008: Daily LLM budget with a hard stop

> **Every chat-model call runs inside `budget.atrack(role)`: refused once today's spend reaches `budget.daily_usd_cap`, measured from `usage_metadata`, priced per role and logged to `llm_usage`.**

## Status
Accepted · **M0** · 2026-11-29

## Context
- Triage may score hundreds of postings a day; tailoring and the form agent use expensive roles.
- A bug (an unbounded loop, a fan-out over the whole database) could spend real money fast.

## Decision
**Option 3: track + hard stop.** `budget.atrack(role)`:
1. raises `BudgetExceeded` before the call if today's spend ≥ `daily_usd_cap` (default $2.00);
2. measures tokens with LangChain's `get_usage_metadata_callback()` (any provider that reports `usage_metadata`);
3. prices them with the role's `price_per_mtok` from `models.toml` and writes a row to `llm_usage`.

Nodes treat `BudgetExceeded` as an expected outcome (e.g. a job stays `untriaged`/`pending` until tomorrow) instead of failing the run.

## Alternatives considered
| Option | Verdict |
|---|---|
| Provider dashboard limits only | coarse, per account, no per-role view |
| Track only | records spend, never stops |
| **Track + hard stop** (chosen) | per-call record and a daily cap |

## Consequences / trade-offs
- The check happens *before* a call, so the day can overshoot by the calls already in flight.
- Prices in config must be kept current; spend is an estimate.
- A provider that reports no usage would be invisible — the live test asserts usage is reported.
- Embedding calls are not counted (cents per month).
- `jobhunt budget` shows today's spend by role.

## Where in the code
- [[core-budget]] — `BudgetTracker`, `atrack`, `BudgetExceeded`
- [[core-models]] — prices and roles
- [[table-llm_usage]] — one row per call
- [[config-settings]] — `[budget] daily_usd_cap`
- [[Test suite#test_core.py]]

## Concepts
- [[LLM budget]] — the idea
- [[Errors as data]] — budget stop as an outcome, not a crash
- [[CachePolicy]] — why cached nodes must *raise* it instead (see ADR-015)

## Related ADRs
- [[ADR-003-model-roles]] — prices per role
- [[ADR-015-llm-cache]] — budget raised, never cached
- [[ADR-012-fan-out-failures]] — budget exhaustion is data in fan-outs

## Related
- [[Decisions MOC]]
- [[Ch06-models-judges-cost]]
- [[Ch01-langgraph-mental-model]]
- [[CLI reference#jobhunt budget]]
