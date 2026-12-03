---
type: module
tags: [jobhunt/module, jobhunt/playground, jobhunt/graph]
source: src/jobhunt/playground/loop_probe.py
milestone: M0
aliases: [playground/loop_probe.py, jobhunt.playground.loop_probe, loop_probe graph]
---

# playground/loop_probe.py

> **A one-node diagnostic graph that reports which asyncio event loop it runs on, the platform and the Python version.**

## Purpose

On Windows, async Playwright can only start a browser on the **Proactor** event loop. This graph was run under each host the project uses (CLI, web console, `langgraph dev`) to see which loop each one provides. It found that `langgraph dev` runs nodes on a `_WindowsSelectorEventLoop`, while the CLI and uvicorn use Proactor. That is why browser work never runs from Studio. See [[Loop probe (graph)]] and [[Ch02-tooling]].

## Where it sits

- **Run from:** Studio (`langgraph dev`), through [[config-langgraph-json]]. It is not wired into any CLI command.
- **Calls:** nothing in jobhunt.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `ProbeState` | TypedDict (`total=False`) | `loop`, `platform`, `python` |
| `probe(state)` | async node | returns `type(asyncio.get_running_loop()).__name__`, `sys.platform`, the Python version |
| `builder` | `StateGraph` | `START → probe` |
| `graph` | compiled graph | `builder.compile(name="loop_probe")`, no checkpointer |

## How it works

```mermaid
flowchart LR
    S((START)) --> probe --> E((END))
```

The node has no outgoing edge, so the run ends after it.

## Design decisions

- [[ADR-005-async-first]] — async everywhere, which makes the event loop type matter.
- [[ADR-028-browser-layer]] — Playwright needs the Proactor loop on Windows.

## Concepts used

[[StateGraph]] · [[Nodes and edges]] · [[Agent Server and Studio]]

## Libraries

[[lib-langgraph]] · [[lib-langgraph-cli]] · [[lib-python-stdlib]] (`asyncio`, `sys`)

## Config and data

Registered in [[config-langgraph-json]]. It is not in the CLI's diagram list.

## Tests

None. It is a manual probe.

## Gotchas

- The answer depends on the **host**, not on the graph: run it under the host you care about.

## Related

- [[Loop probe (graph)]]
- [[Ch02-tooling]]
- [[pkg-playground]]
- [[core-browser]]
- [[Runbook - Studio and debugging]]
