---
type: adr
tags: [jobhunt/adr, jobhunt/foundations]
source: docs/decisions/ADR-005-async-first.md
milestone: M0
aliases: [ADR-005, "ADR 005", Async-first decision]
---

# ADR-005: Async-first nodes; browser work never inside `langgraph dev`

> **Nodes that do I/O are `async`; blocking work goes through `asyncio.to_thread`; browser nodes run only from the CLI, runner or console (Proactor loop), never in Studio's dev server.**

## Status
Accepted · **M0** · 2026-11-29

## Context
- The pipeline is I/O-bound: dozens of HTTP fetches (M1), many LLM calls (M2), a browser (M6), a web console (M9).
- LangGraph's per-node `timeout=` works only on **async** nodes (langgraph ≥ 1.2).
- On Windows, async Playwright needs the **Proactor** event loop to start its driver subprocess.

## Decision
- Async nodes for anything that does I/O; pure functions may stay sync.
- Blocking work (SQLite writes, building provider clients) via `asyncio.to_thread` — e.g. `ModelRegistry.achat`, `BudgetTracker.atrack`.
- Where browser work may run, settled by M0 spikes:

| Host | Event loop | Browser nodes? |
|---|---|---|
| CLI / runner (`asyncio.run`) | Proactor | yes |
| Web console (uvicorn, **no reload**) | Proactor | yes |
| `langgraph dev` / Studio | `_WindowsSelectorEventLoop` | no — use the fake browser |

## Alternatives considered
| Option | Verdict |
|---|---|
| Sync everywhere | simpler stack traces, but no node timeouts, sync Playwright can't run in an asyncio app (the console), parallel fetches need threads |
| **Async everywhere** (chosen) | `ainvoke`/`astream`, async Playwright, `httpx.AsyncClient`, `AsyncSqliteSaver` |

## Consequences / trade-offs
- Graphs exported to Studio use a fake browser and a dry-run context.
- The console must run uvicorn without `--reload` or workers.
- Python 3.14 deprecates event-loop policies; the project sets none.
- Timeouts cancel coroutines, so blocking code inside a node delays cancellation — another reason for `to_thread`.

## Where in the code
- [[playground-loop-probe]] — reports which loop a host gives nodes
- [[core-models]] — `achat` builds clients off the event loop
- [[core-budget]] — `atrack`
- [[core-browser]] — async Playwright provider
- [[web-app]] — the console runs in-process with Playwright

## Concepts
- [[TimeoutPolicy]] — needs async nodes
- [[Agent Server and Studio]] — the Selector-loop host
- [[Launch vs attach]] — the browser work this ADR fences in

## Related ADRs
- [[ADR-028-browser-layer]] — the browser layer that depends on Proactor
- [[ADR-010-http-client]] — the async HTTP client
- [[ADR-040-web-console]] — uvicorn without reload

## Related
- [[Decisions MOC]]
- [[Ch02-tooling]]
- [[Loop probe (graph)]]
- [[Spikes]]
- [[lib-playwright]]
