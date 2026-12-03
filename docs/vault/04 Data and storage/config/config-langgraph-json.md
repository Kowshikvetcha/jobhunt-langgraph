---
type: config
tags: [jobhunt/config, jobhunt/langgraph]
source: langgraph.json
milestone: M0
aliases: [langgraph.json]
---

# config-langgraph-json

> **`langgraph.json` — tells the LangGraph CLI / Agent Server which graphs to serve in Studio.**

## Contents

| Key | Value | Meaning |
|---|---|---|
| `$schema` | langgra.ph schema URL | editor validation |
| `dependencies` | `["."]` | install this project (from [[config-pyproject]]) |
| `graphs` | 8 entries, `name: ./path.py:graph` | each module exposes a compiled `graph` |
| `env` | `.env` | the server loads the project's [[env-file]] |
| `python_version` | `3.12` | matches `.python-version` |

## Registered graphs

| Name | Module | Note |
|---|---|---|
| `jd_summary` | `src/jobhunt/playground/jd_summary.py` | [[JD summary (graph)]] |
| `discover` | `src/jobhunt/discover/graph.py` | [[Discover (graph)]] |
| `triage` | `src/jobhunt/triage/graph.py` | [[Triage (graph)]] |
| `application` | `src/jobhunt/apply/graph.py` | [[Application (graph)]] |
| `answers` | `src/jobhunt/answers/graph.py` | [[Answers (subgraph)]] |
| `tailor` | `src/jobhunt/tailor/graph.py` | [[Tailor (subgraph)]] |
| `tracker` | `src/jobhunt/tracker/graph.py` | [[Tracker (graph)]] |
| `loop_probe` | `src/jobhunt/playground/loop_probe.py` | [[Loop probe (graph)]] |

## How it is used

- `uv run langgraph dev` (from [[lib-langgraph-cli]], dev dependency `langgraph-cli[inmem]`) starts an in-memory Agent Server + Studio.
- The server provides its **own** checkpointer and store, so the module-level `graph` objects are compiled without the SQLite ones (those are attached by [[apply-driver]] / [[cli]] for real runs).
- Nodes get services via `get_services(runtime)` falling back to `default_services()` when Studio passes no context ([[core-context]]).
- `langgraph dev` enables blocking-call detection: sync DB/file work must go through `asyncio.to_thread` ([[core-budget]] LEARN note, [[ADR-005-async-first]]).

## Related

- [[Agent Server and Studio]]
- [[Runbook - Studio and debugging]]
- [[Ch16-serving-graphs]]
- [[lib-langgraph-cli]]
- [[Graphs MOC]]
- [[env-file]]
