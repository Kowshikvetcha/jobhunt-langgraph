---
type: library
tags: [jobhunt/library, jobhunt/tooling]
source: pyproject.toml, uv.lock, langgraph.json
milestone: M0
aliases: [langgraph-cli, langgraph dev, Agent Server]
---

# lib-langgraph-cli

> **The `langgraph` command. `uv run langgraph dev` starts a local in-memory Agent Server on 127.0.0.1:2024 that serves the graphs in `langgraph.json` to Studio.**

## Version
- Dev group only: `langgraph-cli[inmem]>=0.4`; locked **0.4.44**.
- The `inmem` extra adds `langgraph-api` (0.19.1) and `langgraph-runtime-inmem` (0.39.0), which make up the server itself.

## Why it was chosen
- [[ADR-001-graph-api]]: Studio shows the graph structure and lets you step through runs and answer interrupts.
- [[ADR-005-async-first]]: the M0 spike found the dev server runs nodes on `_WindowsSelectorEventLoop`, so browser nodes never run there.
- [[ADR-040-web-console]]: the Agent Server was considered for the console and rejected. Decisions must pass the driver's rules.

## Where it is used
- [[config-langgraph-json]] lists 8 graphs: jd_summary, discover, triage, application, answers, tailor, tracker and loop_probe. Each module exports `graph = build().compile(name=...)` **without** a checkpointer, because the server brings its own persistence.
- [[core-context]]: with no runtime context (a Studio run), `get_services` / `get_http` build default services.
- [[playground-loop-probe]] reports which event loop the server gives nodes.

## Gotchas
- The dev server flags blocking I/O on the event loop. Model clients are built in a thread (`achat`), and budget writes go through `atrack`.
- Studio runs are traced by the server, not anonymised. Use the fictional samples.
- Studio graphs get a fake browser and a dry-run context. A résumé PDF fails there; it is reported, not raised.

## Related
- [[Agent Server and Studio]]
- [[Runbook - Studio and debugging]]
- [[Ch02-tooling]]
- [[Ch16-serving-graphs]]
- [[lib-langgraph]]
- [[lib-langsmith]]
