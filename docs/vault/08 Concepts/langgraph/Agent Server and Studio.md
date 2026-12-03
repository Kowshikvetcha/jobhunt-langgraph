---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/serving]
source: langgraph.json, src/jobhunt/playground/loop_probe.py, src/jobhunt/core/context.py
milestone: M0
aliases: [langgraph dev, LangGraph Studio, Agent Server, dev server]
---
# Agent Server and Studio

> **In one sentence:** `uv run langgraph dev` starts a local Agent Server (127.0.0.1:2024) serving every graph in `langgraph.json`, and Studio is the web UI that connects to it to run graphs, watch each node's input/output, edit state and answer interrupts.

## Why it matters here
Studio is the best way to *see* a graph walk its edges. jobhunt uses it for learning and debugging, but serves its own console for real decisions ([[ADR-040-web-console]]).

## How jobhunt uses it
- [[config-langgraph-json]] lists 8 graphs: `jd_summary`, `discover`, `triage`, `application`, `answers`, `tailor`, `tracker`, `loop_probe` — each module's exported `graph`, compiled without a checkpointer (the server brings its own).
- Studio passes no context, so nodes fall back to config-built services via `get_services` ([[Runtime context]]); a Studio application run has no `application_id`, so `submit` refuses.
- [[playground-loop-probe]] showed the dev server runs nodes on Windows' **Selector** event loop, where Playwright cannot start a subprocess: browser nodes run from CLI, runner and console only.

## The shape
```powershell
uv run langgraph dev        # prints the Studio URL; pick graph "triage", "tailor", ...
# or the HTTP API directly:
# POST /runs/wait {"assistant_id": "loop_probe", "input": {}}
```

## Gotchas
- The dev server flags blocking I/O on the event loop: hence `models.achat` and `budget.atrack` doing I/O in threads.
- Studio runs are traced by the dev server itself, **not** through jobhunt's anonymizer: use the fictional data in `samples/` ([[LangSmith tracing]]).
- Triage in Studio has no cache backend (real LLM calls); tracker in Studio reads real Gmail.

## Learn more
[[Ch02-tooling]] · [[Ch16-serving-graphs]] · [[Runbook - Studio and debugging]]

## Related
[[lib-langgraph-cli]] · [[Web console]] · [[LangSmith tracing]] · [[StateGraph]] · [[Loop probe (graph)]]
