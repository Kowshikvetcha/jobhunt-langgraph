# ADR-005: Async-first nodes; browser work never inside `langgraph dev`

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M0

## Context
The pipeline is I/O-bound: dozens of HTTP fetches (M1), many LLM calls (M2),
a browser (M6), a web console (M9). LangGraph's per-node `timeout=` works only
on **async** nodes (langgraph ≥ 1.2). On Windows, async Playwright needs the
Proactor event loop to start its driver subprocess.

## Options considered
1. **Sync everywhere** — simpler stack traces; but no node timeouts, sync Playwright can't run inside an asyncio app (the console), and parallel fetches need threads.
2. **Async everywhere** — `ainvoke`/`astream`, async Playwright, `httpx.AsyncClient`, `AsyncSqliteSaver`; sync-only libraries wrapped with `asyncio.to_thread`.

## Decision
Async nodes for anything that does I/O; pure functions may stay sync. Blocking
work (SQLite writes, building provider clients) goes through `asyncio.to_thread`
(`ModelRegistry.achat`, `BudgetTracker.atrack`).

M0 spike results decide where browser work runs:

| Host | Event loop | Browser nodes? |
|---|---|---|
| CLI / runner (`asyncio.run`) | ProactorEventLoop | ✅ |
| Web console (uvicorn, **no reload**) | ProactorEventLoop | ✅ |
| `langgraph dev` / Studio | `_WindowsSelectorEventLoop` | ❌ use the fake browser |

## Consequences
- Graphs exported to Studio will use a fake browser and dry-run context (M6).
- The web console must run uvicorn without `--reload`/workers.
- Python 3.14 deprecates event-loop policies; we don't set any.

## Links
- https://docs.langchain.com/oss/python/langgraph/graph-api-nodes (timeouts)
- `scripts/spikes/win_playwright_cdp.py`, `scripts/spikes/win_uvicorn_playwright.py`, `src/jobhunt/playground/loop_probe.py`
