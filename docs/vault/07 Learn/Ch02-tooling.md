---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/tooling]
source: docs/learn/02-tooling.md
milestone: M0
aliases: ["Chapter 02", "02 — Tooling"]
---

# Ch02 — Tooling: uv, Studio, LangSmith, diagrams (and Windows notes)

> **A project-owned Python and env, `langgraph dev` + Studio for watching graphs, tracing only through an anonymizer, offline diagrams, offline tests — and the M0 spikes that decided where browser code may run.**

## The problem
Before real pipeline work: a reproducible environment that belongs to this project only, a way to *see* graphs run, traces that don't leak personal data, and proof that async browser automation and SQLite vector search work on Windows.

## Concepts taught
- [[Env isolation]] — `uv sync` builds `.venv` on a uv-managed CPython; `core/env.py` loads `.env` and drops inherited provider/tracing variables.
- [[Agent Server and Studio]] — `langgraph.json` lists graphs; `uv run langgraph dev` serves them on `127.0.0.1:2024`; Studio (web UI) connects to it. The dev server brings its own persistence, so exported graphs are compiled without a checkpointer.
- [[LangSmith tracing]] — `LANGSMITH_TRACING` is never used; `JOBHUNT_TRACING=true` wraps runs in an anonymizing client.
- Diagrams — `get_graph().draw_mermaid()` works offline (`draw_mermaid_png()` would send the graph to a public service, so it is avoided).
- Tests — `uv run pytest` is offline with a throwaway project home; `-m live` makes one real call per role.

## In this repo
- [[core-env]] — `activate_project_env`
- [[core-tracing]] — `traced()`
- [[config-langgraph-json]] — the graphs Studio serves (now 8; the chapter's snippet shows the M0 pair)
- [[playground-loop-probe]] — reports which event loop a host gives nodes
- [[Spikes]] — `win_playwright_cdp.py`, `win_uvicorn_playwright.py`
- [[Test fakes and fixtures]] · [[Test suite#test_live_models.py]] · [[Test suite#test_spike_agent_in_node.py]]

## M0 spike results
| Question | Result |
|---|---|
| Async Playwright attaches over CDP to a running Chrome? | yes (Proactor loop) |
| A separate headless Chrome prints PDFs? | yes, installed Chrome, nothing downloaded |
| Web console (uvicorn, no reload) drives Playwright in-process? | yes, Proactor |
| Which loop does `langgraph dev` give nodes? | **Selector** — no browser nodes in Studio |
| `sqlite-vec` loads in our Python? | yes |
| An agent inside a node without writing to the parent's checkpoints? | yes with `create_agent(..., checkpointer=False)` |

## Gotchas we hit
- **The event loop matters:** subprocesses from asyncio need the Proactor loop on Windows; the dev server uses Selector, so Studio graphs get a fake browser and dry-run context.
- **Chrome 136+** ignores `--remote-debugging-port` on the default profile: the automation Chrome needs its own `--user-data-dir`.
- Env isolation removed a machine-wide provider base URL that would silently have redirected calls.
- Studio runs are traced by the dev server, not `traced()` — use `samples/` data there.

## Try it
- [[CLI reference#jobhunt doctor]] — interpreter, removed variables, sqlite-vec
- `uv run langgraph dev` — open the printed Studio URL, run `jd_summary`
- `uv run python scripts/spikes/win_playwright_cdp.py` and `win_uvicorn_playwright.py`
- See [[Runbook - Studio and debugging]].

## ADRs
- [[ADR-004-own-environment]] · [[ADR-005-async-first]] · [[ADR-006-personal-data]] · [[ADR-007-tracing]]

## Next chapter
→ [[Ch03-parallelism]]

## Related
- [[Learn MOC]]
- [[Tech stack]]
- [[lib-uv]]
- [[lib-langgraph-cli]]
- [[Loop probe (graph)]]
