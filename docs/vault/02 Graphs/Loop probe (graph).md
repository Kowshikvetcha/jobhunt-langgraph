---
type: graph
tags: [jobhunt/graph, jobhunt/playground]
source: src/jobhunt/playground/loop_probe.py
milestone: M0
aliases: [loop_probe]
---

# Loop probe (graph)

> **A one-node diagnostic graph that reports which asyncio event loop, platform and Python the server runs it on.**

## Purpose

On Windows, Playwright needs the Proactor event loop. Running this graph in Studio showed `langgraph dev` uses `_WindowsSelectorEventLoop`, so browser nodes cannot run under the dev server ([[ADR-005-async-first]]).

## Diagram

```mermaid
flowchart LR
    S((START)) --> probe --> E((END))
```

## Node

| Node | Returns |
|---|---|
| `probe` | `loop`, `platform`, `python` |

Module: [[playground-loop-probe]]. No state beyond those keys, no checkpointing, no tests.

## How it is run

Studio only (`langgraph dev`, graph `loop_probe`). See [[Runbook - Studio and debugging]].

## Related

- [[Graphs MOC]]
- [[Agent Server and Studio]]
- [[Ch02-tooling]]
- [[pkg-playground]]
- [[lib-langgraph-cli]]
